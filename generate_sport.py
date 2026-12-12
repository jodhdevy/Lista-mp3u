from datetime import date, datetime, timedelta
import re
import urllib.request
from zoneinfo import ZoneInfo
from playwright.sync_api import sync_playwright

TARGET_URL = "https://sportsonline.st/"
OUTPUT_FILE = "sport.m3u"
DEBUG_FILE = "debug_sport.txt"
ONLY_TODAY = True
ALLOWED_LANGUAGES = []

DAYS_MAP = {
    "MONDAY": 0, "TUESDAY": 1, "WEDNESDAY": 2, "THURSDAY": 3,
    "FRIDAY": 4, "SATURDAY": 5, "SUNDAY": 6,
}

FOLDER_LANG_MAP = {
    "it": "ITALIAN", "ita": "ITALIAN", "en": "ENGLISH", "eng": "ENGLISH",
    "es": "SPANISH", "esp": "SPANISH", "pt": "PORTUGUESE", "por": "PORTUGUESE",
    "bra": "BRAZILIAN", "br": "BRAZILIAN", "de": "GERMAN", "fr": "FRENCH",
    "tr": "TURKISH", "nl": "DUTCH", "ar": "ARABIC", "pl": "POLISH",
}


def fetch_text(url: str) -> str:
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131.0.0.0 Safari/537.36",
            "Referer": TARGET_URL,
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            raw = resp.read().decode("utf-8", errors="ignore")
            if "|" in raw and "http" in raw:
                return raw
    except Exception:
        pass

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True, args=["--no-sandbox", "--disable-dev-shm-usage"])
        page = browser.new_page()
        page.goto(url, wait_until="domcontentloaded", timeout=30000)
        page.wait_for_timeout(3000)
        text = page.inner_text("body")
        browser.close()
        return text


def detect_base_date(text: str, fallback: date) -> date:
    m = re.search(r"LAST\s+UPDATE:\s*(\d{1,2})[-/](\d{1,2})[-/](\d{2,4})", text, re.I)
    if m:
        d, mo, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
        if y < 100:
            y += 2000
        try:
            return date(y, mo, d)
        except ValueError:
            pass
    return fallback


def sort_key(ch: dict) -> tuple:
    g = ch["group"].upper()
    if g == "ITALIAN":
        return (0, g)
    if "ITALIAN" in g:
        return (1, g)
    return (2, g)


def main():
    raw = fetch_text(TARGET_URL)
    if "<html" in raw.lower() or "<pre" in raw.lower():
        raw = re.sub(r"<[^>]+>", "\n", raw)

    lines = [l.strip() for l in raw.splitlines() if l.strip()]
    base_date = detect_base_date(raw, datetime.now(ZoneInfo("Europe/Rome")).date())
    current_date = base_date
    lang_map = {}
    channels = []

    for line in lines:
        m = re.match(r"^([A-Z]{2,4}\d{1,2})\s+([A-Z &/]+)$", line)
        if m:
            lang_map[m.group(1).upper()] = m.group(2).strip()

    for line in lines:
        up = line.upper()
        if up in DAYS_MAP:
            current_date = base_date + timedelta(days=(DAYS_MAP[up] - base_date.weekday()) % 7)
            continue

        m = re.match(r"^(\d{1,2}:\d{2})\s+(.+?)\s*\|\s*(https?://\S+)$", line)
        if m:
            if ONLY_TODAY and current_date != base_date:
                continue
            time_str, event, url = m.group(1), m.group(2).strip().replace(",", " "), m.group(3).strip()
            mp = re.search(r"/channels/([a-zA-Z]+)/([a-zA-Z0-9_-]+)\.php", url)
            folder = mp.group(1).lower() if mp else ""
            code = mp.group(2).upper() if mp else ""
            lang = lang_map.get(code) or FOLDER_LANG_MAP.get(folder, "ALTRE LINGUE")

            if ALLOWED_LANGUAGES and not any(a.upper() in lang.upper() for a in ALLOWED_LANGUAGES):
                continue

            tag = f"{lang} - {code}" if code else lang
            title = f"{current_date.strftime('%d/%m/%Y')} {time_str} - {event} [{tag}]"
            channels.append({"name": title, "url": url, "group": lang})

    channels.sort(key=sort_key)

    out = ["#EXTM3U"]
    for ch in channels:
        out.append(f'#EXTINF:-1 tvg-name="{ch["name"]}" group-title="{ch["group"]}",{ch["name"]}')
        out.append(ch["url"])

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        f.write("\n".join(out) + "\n")

    with open(DEBUG_FILE, "w", encoding="utf-8") as f:
        f.write(f"DATA: {base_date.strftime('%d/%m/%Y')} | EVENTI: {len(channels)}\n")


if __name__ == "__main__":
    main()
