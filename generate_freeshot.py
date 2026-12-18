import re
from urllib.parse import urljoin
import requests

BASE_URL = "https://freeshot.live/live-tv/italia"
MAX_PAGES = 10
OUTPUT_M3U = "freeshot.m3u"
DEBUG_FILE = "debug_freeshot.txt"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
        " (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "it-IT,it;q=0.9,en;q=0.8",
    "Referer": "https://freeshot.live/",
}


def sanitize(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "").replace('"', "").replace(",", " ")).strip()


def extract_embed_from_page(session: requests.Session, page_url: str) -> tuple[str, str]:
    """Ritorna (freeshot_embed_url, final_iframe_url)."""
    freeshot_embed = ""
    final_iframe = ""

    try:
        r = session.get(page_url, headers=HEADERS, timeout=15)
        if r.status_code != 200:
            return "", ""
        m = re.search(
            r"https?://freeshot\.live/embed/[A-Za-z0-9_.\-]+\.php",
            r.text,
            re.I,
        )
        if m:
            freeshot_embed = m.group(0)
    except Exception:
        return "", ""

    if not freeshot_embed:
        return "", ""

    # Entra dentro freeshot.live/embed/...php per controllare il vero iframe (es. wideiptv.top)
    try:
        r2 = session.get(
            freeshot_embed,
            headers={**HEADERS, "Referer": page_url},
            timeout=15,
        )
        if r2.status_code == 200:
            # Se c'è già un .m3u8 diretto nell'HTML, lo prende subito
            m_m3u8 = re.search(r'https?://[^\s"\'<>]+\.m3u8[^\s"\'<>]*', r2.text, re.I)
            if m_m3u8:
                return freeshot_embed, m_m3u8.group(0)

            iframes = re.findall(r'<iframe[^>]+src=["\']([^"\']+)["\']', r2.text, re.I)
            for src in iframes:
                low = src.lower()
                if any(
                    bad in low
                    for bad in ("/ads/", "300x250", "300v250", "chatango", "aiscore", "lijit", "sharethis")
                ):
                    continue
                if src.startswith("//"):
                    src = "https:" + src
                elif not src.startswith("http"):
                    src = urljoin(freeshot_embed, src)
                final_iframe = src
                break
    except Exception:
        pass

    return freeshot_embed, final_iframe


def main():
    session = requests.Session()
    channels = []
    seen_urls = set()
    pages_scanned = 0
    errors = []

    # 1. Scansiona tutte le pagine (?page=1, ?page=2, ...)
    for page_num in range(1, MAX_PAGES + 1):
        url = BASE_URL if page_num == 1 else f"{BASE_URL}?page={page_num}"
        try:
            r = session.get(url, headers=HEADERS, timeout=20)
            if r.status_code != 200:
                break
            pages_scanned += 1
        except Exception as e:
            errors.append(f"Errore pagina {page_num}: {e}")
            break

        pattern = re.compile(
            r'<a[^>]+href=["\']([^"\']*?/live-tv/[^"\']+/\d+)["\'][^>]*>(.*?)</a>',
            re.I | re.S,
        )
        added = 0
        for href, inner in pattern.findall(r.text):
            full_url = urljoin(BASE_URL, href.strip())
            if full_url.lower() in seen_urls:
                continue
            seen_urls.add(full_url.lower())

            m_img = re.search(r'<img[^>]+src=["\']([^"\']+)["\']', inner, re.I)
            m_alt = re.search(r'alt=["\']([^"\']+)["\']', inner, re.I)
            logo = urljoin(BASE_URL, m_img.group(1)) if m_img else ""

            text_clean = re.sub(r"<[^>]+>", " ", inner)
            name = sanitize(text_clean or (m_alt.group(1) if m_alt else ""))
            if not name or len(name) < 2:
                continue

            channels.append({
                "name": name,
                "page_url": full_url,
                "freeshot_embed": "",
                "final_embed": "",
                "logo": logo,
            })
            added += 1

        if added == 0:
            break

    # 2. Per ogni canale estrae l'embed reale
    for ch in channels:
        fs_embed, final_embed = extract_embed_from_page(session, ch["page_url"])
        ch["freeshot_embed"] = fs_embed
        ch["final_embed"] = final_embed

    # 3. Scrittura M3U senza EasyProxy (salta i vecchi /stream/ che danno 404)
    m3u_lines = ["#EXTM3U"]
    written = 0
    for idx, ch in enumerate(channels, start=1):
        raw_final = ch["final_embed"] or ""
        fs_embed = ch["freeshot_embed"] or ""

        # Salta i canali morti con il vecchio percorso /stream/...php
        if "/stream/" in raw_final:
            continue

        # Se trova un .m3u8 diretto usa quello, altrimenti l'embed freeshot.live
        if ".m3u8" in raw_final.lower():
            stream_url = raw_final
        else:
            stream_url = fs_embed or raw_final

        if not stream_url:
            continue

        name = ch["name"]
        logo = ch["logo"]
        m3u_lines.append(
            f'#EXTINF:-1 tvg-id="freeshot-{idx}" tvg-name="{name}" tvg-logo="{logo}" group-title="Freeshot Italia",{name}'
        )
        m3u_lines.append(stream_url)
        written += 1

    with open(OUTPUT_M3U, "w", encoding="utf-8") as f:
        f.write("\n".join(m3u_lines) + "\n")

    # 4. Scrittura debug
    with open(DEBUG_FILE, "w", encoding="utf-8") as f:
        f.write(f"BASE_URL: {BASE_URL}\n")
        f.write(f"PAGINE SCANSIONATE: {pages_scanned}\n")
        f.write(f"CANALI TROVATI: {len(channels)} | SCRITTI IN M3U: {written}\n\n")
        for ch in channels:
            status = "SALTATO (/stream/ 404)" if "/stream/" in (ch["final_embed"] or "") else "OK"
            if not ch["freeshot_embed"] and not ch["final_embed"]:
                status = "NO EMBED"
            f.write(
                f"- {ch['name']} [{status}]\n"
                f"    FINAL:    {ch['final_embed'] or 'NO'}\n"
                f"    FREESHOT: {ch['freeshot_embed'] or 'NO'}\n"
            )
        if errors:
            f.write("\n=== ERRORI ===\n" + "\n".join(errors) + "\n")


if __name__ == "__main__":
    main()
