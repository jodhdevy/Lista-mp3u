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


def is_alive(session: requests.Session, url: str, referer: str = "https://freeshot.live/") -> bool:
    """Verifica che l'URL risponda HTTP 200 e non sia una pagina 404/errore."""
    try:
        r = session.get(
            url,
            headers={**HEADERS, "Referer": referer},
            timeout=10,
            allow_redirects=True,
        )
        if r.status_code != 200:
            return False
        low = r.text[:1000].lower()
        if "404 not found" in low or "file not found" in low or "channel offline" in low:
            return False
        return True
    except Exception:
        return False


def pick_best_m3u8_variant(session: requests.Session, m3u8_url: str, referer: str) -> str:
    """Se è una master playlist HLS, sceglie la variante con risoluzione e bitrate massimi."""
    try:
        r = session.get(m3u8_url, headers={**HEADERS, "Referer": referer}, timeout=10)
        if r.status_code != 200 or "#EXT-X-STREAM-INF" not in r.text:
            return m3u8_url

        lines = [line.strip() for line in r.text.splitlines() if line.strip()]
        best_url = m3u8_url
        best_score = (-1, -1)  # (altezza_video, bandwidth)

        for i, line in enumerate(lines):
            if line.startswith("#EXT-X-STREAM-INF") and i + 1 < len(lines):
                variant_url = lines[i + 1]
                if variant_url.startswith("#"):
                    continue
                variant_url = urljoin(m3u8_url, variant_url)

                m_bw = re.search(r"BANDWIDTH=(\d+)", line)
                m_res = re.search(r"RESOLUTION=(\d+)x(\d+)", line)
                bw = int(m_bw.group(1)) if m_bw else 0
                height = int(m_res.group(2)) if m_res else 0

                score = (height, bw)
                if score > best_score:
                    best_score = score
                    best_url = variant_url

        return best_url
    except Exception:
        return m3u8_url


def extract_embed_from_page(session: requests.Session, page_url: str) -> tuple[str, str]:
    """Ritorna (freeshot_embed_url, final_iframe_or_m3u8_url)."""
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

    try:
        r2 = session.get(
            freeshot_embed,
            headers={**HEADERS, "Referer": page_url},
            timeout=15,
        )
        if r2.status_code == 200:
            # Se c'è un .m3u8 diretto, prende quello e seleziona la qualità massima
            m_m3u8 = re.search(r'https?://[^\s"\'<>]+\.m3u8[^\s"\'<>]*', r2.text, re.I)
            if m_m3u8:
                best_m3u8 = pick_best_m3u8_variant(session, m_m3u8.group(0), freeshot_embed)
                return freeshot_embed, best_m3u8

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
                "status": "NO EMBED",
            })
            added += 1

        if added == 0:
            break

    # 2. Estrae embed e verifica che siano attivi
    m3u_lines = ["#EXTM3U"]
    written = 0

    for idx, ch in enumerate(channels, start=1):
        fs_embed, final_embed = extract_embed_from_page(session, ch["page_url"])
        ch["freeshot_embed"] = fs_embed
        ch["final_embed"] = final_embed

        if not fs_embed and not final_embed:
            ch["status"] = "NO EMBED"
            continue

        if "/stream/" in final_embed:
            ch["status"] = "SALTATO (/stream/ 404)"
            continue

        # Se è un .m3u8 diretto, lo teniamo (già filtrato alla qualità massima)
        if ".m3u8" in final_embed.lower():
            stream_url = final_embed
            ch["status"] = "OK (M3U8 MAX)"
        else:
            # Controlla che il player finale risponda HTTP 200
            target_check = final_embed or fs_embed
            if not is_alive(session, target_check, referer="https://freeshot.live/"):
                ch["status"] = "OFFLINE (NON 200)"
                continue
            stream_url = fs_embed or final_embed
            ch["status"] = "OK"

        name = ch["name"]
        logo = ch["logo"]
        m3u_lines.append(
            f'#EXTINF:-1 tvg-id="freeshot-{idx}" tvg-name="{name}" tvg-logo="{logo}" group-title="Freeshot Italia",{name}'
        )
        m3u_lines.append(stream_url)
        written += 1

    with open(OUTPUT_M3U, "w", encoding="utf-8") as f:
        f.write("\n".join(m3u_lines) + "\n")

    with open(DEBUG_FILE, "w", encoding="utf-8") as f:
        f.write(f"BASE_URL: {BASE_URL}\n")
        f.write(f"PAGINE SCANSIONATE: {pages_scanned}\n")
        f.write(f"CANALI TROVATI: {len(channels)} | SCRITTI IN M3U: {written}\n\n")
        for ch in channels:
            f.write(
                f"- {ch['name']} [{ch['status']}]\n"
                f"    FINAL:    {ch['final_embed'] or 'NO'}\n"
                f"    FREESHOT: {ch['freeshot_embed'] or 'NO'}\n"
            )
        if errors:
            f.write("\n=== ERRORI ===\n" + "\n".join(errors) + "\n")


if __name__ == "__main__":
    main()
