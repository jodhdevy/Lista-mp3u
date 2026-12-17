import re
from datetime import datetime
from urllib.parse import urljoin
from zoneinfo import ZoneInfo
import requests
from bs4 import BeautifulSoup

OUTPUT_FILE = "italia_pagine.m3u"
DEBUG_FILE = "debug_pagine.txt"
ROME_TZ = ZoneInfo("Europe/Rome")

HTTP_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "it-IT,it;q=0.9,en;q=0.8",
}

DEFAULT_LOGOS = {
    "sky sport uno": "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/sky-sport-uno-it.png",
    "sky sport calcio": "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/sky-sport-calcio-it.png",
    "sky sport arena": "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/sky-sport-arena-it.png",
    "sky sport f1": "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/sky-sport-f1-it.png",
    "sky sport motogp": "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/sky-sport-motogp-it.png",
    "sky sport tennis": "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/sky-sport-tennis-it.png",
    "sky sport nba": "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/sky-sport-nba-it.png",
    "sky sport 24": "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/sky-sport-24-it.png",
    "sky sport": "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/sky-sport-uno-it.png",
    "dazn": "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/dazn-1-it.png",
    "eurosport 1": "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/eurosport-1-it.png",
    "eurosport 2": "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/eurosport-2-it.png",
    "rai sport": "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/rai-sport-it.png",
    "supertennis": "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/super-tennis-it.png",
    "sportitalia": "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/sport-italia-it.png",
    "solocalcio": "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/sport-italia-it.png",
}

SPORT_KEYWORDS = (
    "dazn",
    "zona dazn",
    "sky sport",
    "eurosport",
    "rai sport",
    "supertennis",
    "sportitalia",
    "solocalcio",
    "solo calcio",
    "now tv",
)

# --- CONFIGURAZIONE SITI & PAGINE ---
# Sostituisci i selettori CSS con quelli effettivi dell'HTML della pagina.
SITES_CONFIG = [
    {
        "name": "Italia Live TV",
        "group": "Italia Pagine",
        "only_sport": True,
        "pages": [
            "https://freeshot.live/live-tv/italia",
        ] + [f"https://freeshot.live/live-tv/italia?page={p}" for p in range(2, 10)],
        "card_selector": "div.channel-card",
        "title_selector": "h3, .title, a",
        "link_selector": "a[href]",
        "logo_selector": "img[src]",
    }
]


def sanitize_m3u_text(val: str) -> str:
    return re.sub(r"\s+", " ", str(val or "")).replace('"', "").replace(",", " ").strip()


def normalize_channel_key(name: str) -> str:
    txt = sanitize_m3u_text(name).lower()
    txt = re.sub(r"\[(?:it|ita|live(?:\s*#?\d+)?|v\d+)\]", " ", txt, flags=re.I)
    txt = re.sub(r"[^a-z0-9]+", " ", txt).strip()
    if not txt:
        return ""
    txt = re.sub(r"\bzona\s+dazn\b", "dazn", txt)
    txt = re.sub(r"\bsky\s+sport\s+1\b", "sky sport uno", txt)
    drop_tokens = {"it", "ita", "italy", "italia", "italian", "italiano", "hd", "fhd", "uhd", "4k", "sd", "tv"}
    return " ".join(t for t in txt.split() if t not in drop_tokens)


def find_channel_logo(channel_name: str, fallback_logo: str = "") -> str:
    key = normalize_channel_key(channel_name)
    if key:
        if key in DEFAULT_LOGOS:
            return DEFAULT_LOGOS[key]
        key_no_num = re.sub(r"\s+\d+$", "", key).strip()
        if key_no_num in DEFAULT_LOGOS:
            return DEFAULT_LOGOS[key_no_num]
        if key.startswith("dazn"):
            return DEFAULT_LOGOS["dazn"]
        if key.startswith("sky sport"):
            return DEFAULT_LOGOS["sky sport"]
    return fallback_logo


def is_sport_channel(name: str) -> bool:
    low = normalize_channel_key(name)
    return any(kw in low for kw in SPORT_KEYWORDS)


def scrape_site_pages(site_cfg: dict, errors: list[str]) -> list[dict]:
    items = []
    seen_urls = set()

    site_name = site_cfg.get("name", "Sito")
    group_name = sanitize_m3u_text(site_cfg.get("group", "Italia Pagine"))
    only_sport = bool(site_cfg.get("only_sport", True))
    pages = site_cfg.get("pages", [])
    card_sel = site_cfg.get("card_selector", "a[href]")
    title_sel = site_cfg.get("title_selector", "")
    link_sel = site_cfg.get("link_selector", "a[href]")
    logo_sel = site_cfg.get("logo_selector", "img[src]")

    for page_url in pages:
        try:
            r = requests.get(page_url, headers=HTTP_HEADERS, timeout=12)
            if r.status_code == 404:
                print(f"[{site_name}] 404 su {page_url} -> stop paginazione")
                break
            if r.status_code != 200 or not r.text:
                msg = f"[{site_name}] HTTP {r.status_code} su {page_url}"
                print(msg)
                errors.append(msg)
                continue

            soup = BeautifulSoup(r.text, "html.parser")
            cards = soup.select(card_sel)
            if not cards:
                print(f"[{site_name}] Nessun elemento su {page_url} -> stop paginazione")
                break

            added_in_page = 0
            for card in cards:
                if card.name == "a" and card.get("href"):
                    link_el = card
                else:
                    link_el = card.select_one(link_sel) if link_sel else None

                if not link_el or not link_el.get("href"):
                    continue

                page_link = urljoin(page_url, link_el["href"].strip())
                if not page_link.startswith("http"):
                    continue

                title_el = card.select_one(title_sel) if title_sel else card
                raw_title = title_el.get_text(" ", strip=True) if title_el else ""
                if not raw_title:
                    raw_title = link_el.get("title") or link_el.get("aria-label") or ""

                clean_title = sanitize_m3u_text(raw_title)
                if not clean_title:
                    continue

                if only_sport and not is_sport_channel(clean_title):
                    continue

                if page_link.lower() in seen_urls:
                    continue
                seen_urls.add(page_link.lower())

                raw_logo = ""
                if logo_sel:
                    img_el = card.select_one(logo_sel)
                    if img_el:
                        src = (img_el.get("src") or img_el.get("data-src") or "").strip()
                        if src:
                            raw_logo = urljoin(page_url, src)

                logo = find_channel_logo(clean_title, fallback_logo=raw_logo)
                display_name = clean_title if clean_title.upper().startswith("[IT]") else f"[IT] {clean_title}"

                items.append({
                    "name": display_name,
                    "url": page_link,
                    "logo": logo,
                    "group": group_name,
                    "source": site_name,
                })
                added_in_page += 1

            print(f"[{site_name}] {page_url} -> +{added_in_page} (totale: {len(items)})")
        except Exception as e:
            msg = f"[{site_name}] Errore su {page_url}: {e}"
            print(msg)
            errors.append(msg)

    return items


def main():
    now_rome = datetime.now(ROME_TZ)
    errors = []
    all_items = []
    seen_global_urls = set()

    for site_cfg in SITES_CONFIG:
        for item in scrape_site_pages(site_cfg, errors):
            u_low = item["url"].lower()
            if u_low in seen_global_urls:
                continue
            seen_global_urls.add(u_low)
            all_items.append(item)

    lines = ["#EXTM3U"]
    for idx, item in enumerate(sorted(all_items, key=lambda x: x["name"].lower()), start=1):
        name = item["name"]
        logo = item["logo"]
        group = item["group"]
        lines.append(
            f'#EXTINF:-1 tvg-id="it-page-{idx}" tvg-name="{name}" tvg-logo="{logo}" group-title="{group}",{name}'
        )
        lines.append(item["url"])

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")

    with open(DEBUG_FILE, "w", encoding="utf-8") as f:
        f.write(f"ORA SCANSIONE (IT): {now_rome.strftime('%Y-%m-%d %H:%M')}\n")
        f.write(f"VOCI ESTRATTE: {len(all_items)}\n")
        for item in all_items:
            f.write(f"  - [{item['source']}] {item['name']} [LOGO: {item['logo'] or 'NO'}] -> {item['url']}\n")
        if errors:
            f.write("\n--- ERRORI ---\n" + "\n".join(errors) + "\n")

    print(f"Completato: {len(all_items)} voci salvate in {OUTPUT_FILE}")


if __name__ == "__main__":
    main()
