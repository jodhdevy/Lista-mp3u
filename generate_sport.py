from datetime import date, datetime, timedelta
import re
import urllib.request
from zoneinfo import ZoneInfo
from playwright.sync_api import sync_playwright

TARGET_URL = "https://sportsonline.st/"
OUTPUT_FILE = "sport.m3u"
DEBUG_FILE = "debug_sport.txt"
GROUP_NAME = "Eventi di oggi"
ONLY_TODAY = True

DAYS_MAP = {
    "MONDAY": 0, "TUESDAY": 1, "WEDNESDAY": 2, "THURSDAY": 3,
    "FRIDAY": 4, "SATURDAY": 5, "SUNDAY": 6,
}

LANG_INITIALS = {
    "ITALIAN": "IT", "ITALY": "IT", "IT": "IT", "ITA": "IT",
    "ENGLISH": "EN", "UK": "EN", "US": "EN", "EN": "EN", "ENG": "EN",
    "SPANISH": "ES", "ES": "ES", "ESP": "ES",
    "PORTUGUESE": "PT", "PT": "PT", "POR": "PT",
    "BRAZILIAN": "BR", "BRA": "BR", "BR": "BR",
    "GERMAN": "DE", "DE": "DE", "GER": "DE",
    "FRENCH": "FR", "FR": "FR", "FRA": "FR",
    "TURKISH": "TR", "TR": "TR", "TUR": "TR",
    "DUTCH": "NL", "NL": "NL", "NED": "NL",
    "ARABIC": "AR", "AR": "AR",
    "POLISH": "PL", "PL": "PL",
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


def to_initials(lang_raw: str) -> str:
    parts = [p.strip().upper() for p in re.split(r"[&/,]+", lang_raw) if p.strip()]
    codes = []
    for p in parts:
        code = LANG_INITIALS.get(p, p[:2])
        if code and code not in codes:
            codes.append(code)
    return "/".join(codes) if codes else "INT"


def sort_key(ch: dict) -> tuple:
    init = ch["initials"]
    lang_rank = 0 if init == "IT" else (1 if "IT" in init.split("/") else 2)
    return (lang_rank, ch["time"], init)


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
            folder = mp.group(1).upper() if mp else ""
            code = mp.group(2).upper() if mp else ""

            raw_lang = lang_map.get(code) or folder or "INT"
            initials = to_initials(raw_lang)
            date_str = current_date.strftime("%d/%m/%Y")

            title = f"[{initials}] {event} - {date_str} {time_str}"
            if code:
                title += f" ({code})"

            channels.append({
                "name": title,
                "url": url,
                "initials": initials,
                "time": time_str,
            })

    channels.sort(key=sort_key)

    date_header = base_date.strftime("%d/%m/%Y")
    out = [
        "#EXTM3U",
        f'#EXTINF:-1 tvg-name="══════ EVENTI DI OGGI ({date_header}) ══════" group-title="{GROUP_NAME}",══════ EVENTI DI OGGI ({date_header}) ══════',
        "http://127.0.0.1/intestazione_eventi.m3u8",
    ]
    for ch in channels:
        out.append(f'#EXTINF:-1 tvg-name="{ch["name"]}" group-title="{GROUP_NAME}",{ch["name"]}')
        out.append(ch["url"])

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        f.write("\n".join(out) + "\n")

    with open(DEBUG_FILE, "w", encoding="utf-8") as f:
        f.write(f"DATA: {date_header} | EVENTI: {len(channels)}\n")


if __name__ == "__main__":
    main()
