from datetime import date, datetime, timedelta
import re
import urllib.request
from zoneinfo import ZoneInfo
from playwright.sync_api import sync_playwright

TARGET_URL = "https://sportsonline.st/"
OUTPUT_FILE = "sport.m3u"
DEBUG_FILE = "debug_sport.txt"

ONLY_TODAY = True  # True = solo gli eventi di oggi | False = tutti i giorni presenti nella pagina
INCLUDE_247 = False  # True = include anche i canali 24/7 in fondo alla lista

# Lascia [] per includere TUTTE le lingue disponibili, oppure specifica es: ["ITALIAN", "ENGLISH", "SPANISH"]
ALLOWED_LANGUAGES = []

DAYS_MAP = {
    "MONDAY": 0,
    "TUESDAY": 1,
    "WEDNESDAY": 2,
    "THURSDAY": 3,
    "FRIDAY": 4,
    "SATURDAY": 5,
    "SUNDAY": 6,
}

FOLDER_LANG_MAP = {
    "it": "ITALIAN",
    "ita": "ITALIAN",
    "en": "ENGLISH",
    "eng": "ENGLISH",
    "uk": "ENGLISH",
    "us": "ENGLISH",
    "es": "SPANISH",
    "esp": "SPANISH",
    "pt": "PORTUGUESE",
    "por": "PORTUGUESE",
    "bra": "BRAZILIAN",
    "br": "BRAZILIAN",
    "de": "GERMAN",
    "ger": "GERMAN",
    "fr": "FRENCH",
    "fra": "FRENCH",
    "tr": "TURKISH",
    "tur": "TURKISH",
    "nl": "DUTCH",
    "ned": "DUTCH",
    "ar": "ARABIC",
    "pl": "POLISH",
}


def fetch_text(url: str) -> str:
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
                " (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
            ),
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
        browser = p.chromium.launch(
            headless=True,
            args=["--no-sandbox", "--disable-dev-shm-usage"],
        )
        page = browser.new_page()
        page.goto(url, wait_until="domcontentloaded", timeout=30000)
        page.wait_for_timeout(3000)
        text = page.inner_text("body")
        browser.close()
        return text


def clean_html_if_needed(raw: str) -> str:
    if "<html" in raw.lower() or "<pre" in raw.lower():
        raw = re.sub(r"<[^>]+>", "\n", raw)
    return raw


def detect_base_date(text: str, fallback_today: date) -> date:
    m_date = re.search(r"LAST\s+UPDATE:\s*(\d{1,2})[-/](\d{1,2})[-/](\d{2,4})", text, re.I)
    if m_date:
        day = int(m_date.group(1))
        month = int(m_date.group(2))
        year = int(m_date.group(3))
        if year < 100:
            year += 2000
        try:
            return date(year, month, day)
        except ValueError:
            pass
    return fallback_today


def language_allowed(lang: str) -> bool:
    if not ALLOWED_LANGUAGES:
        return True
    lang_upper = lang.upper()
    return any(allowed.upper() in lang_upper for allowed in ALLOWED_LANGUAGES)


def parse_sportsonline(text: str) -> tuple[list, date]:
    cleaned = clean_html_if_needed(text)
    lines = [line.strip() for line in cleaned.splitlines() if line.strip()]

    today_rome = datetime.now(ZoneInfo("Europe/Rome")).date()
    base_date = detect_base_date(cleaned, today_rome)
    current_date = base_date

    lang_map = {}
    channels = []

    for line in lines:
        m_lang = re.match(r"^([A-Z]{2,4}\d{1,2})\s+([A-Z &/]+)$", line)
        if m_lang:
            lang_map[m_lang.group(1).upper()] = m_lang.group(2).strip()

    for line in lines:
        upper_line = line.upper()
        if upper_line in DAYS_MAP:
            target_wd = DAYS_MAP[upper_line]
            delta_days = (target_wd - base_date.weekday()) % 7
            current_date = base_date + timedelta(days=delta_days)
            continue

        m_event = re.match(r"^(\d{1,2}:\d{2})\s+(.+?)\s*\|\s*(https?://\S+)$", line)
        if m_event:
            if ONLY_TODAY and current_date != base_date:
                continue

            time_str = m_event.group(1).strip()
            event_name = m_event.group(2).strip().replace(",", " ")
            stream_url = m_event.group(3).strip()

            m_path = re.search(r"/channels/([a-zA-Z]+)/([a-zA-Z0-9_-]+)\.php", stream_url)
            folder = m_path.group(1).lower() if m_path else ""
            ch_code = m_path.group(2).upper() if m_path else ""

            lang = lang_map.get(ch_code) or FOLDER_LANG_MAP.get(folder, "ALTRE LINGUE")

            if not language_allowed(lang):
                continue

            date_str = current_date.strftime("%d/%m/%Y")
            tag = f"{lang} - {ch_code}" if ch_code else lang
            full_title = f"{date_str} {time_str} - {event_name} [{tag}]"

            channels.append({
                "name": full_title,
                "url": stream_url,
                "group": lang,
            })

    if INCLUDE_247:
        m_247 = re.search(r"24/7\s+CHANNELS\s+(https?://\S+)", cleaned, re.I)
        if m_247:
            url_247 = re.sub(r"(?<!:)//+", "/", m_247.group(1).strip())
            try:
                raw_247 = clean_html_if_needed(fetch_text(url_247))
                date_str = base_date.strftime("%d/%m/%Y")
                for line in raw_247.splitlines():
                    m_ch = re.match(r"^(.+?)\s*\|\s*(https?://\S+)$", line.strip())
                    if m_ch:
                        ch_name = m_ch.group(1).strip().replace(",", " ")
                        channels.append({
                            "name": f"{date_str} - {ch_name} [24/7]",
                            "url": m_ch.group(2).strip(),
                            "group": "24/7",
                        })
            except Exception:
                pass

    return channels, base_date


def main():
    raw_text = fetch_text(TARGET_URL)
    channels, detected_date = parse_sportsonline(raw_text)

    lines = ["#EXTM3U"]
    for ch in channels:
        lines.append(f'#EXTINF:-1 tvg-name="{ch["name"]}" group-title="{ch["group"]}",{ch["name"]}')
        lines.append(ch["url"])

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")

    with open(DEBUG_FILE, "w", encoding="utf-8") as f:
        f.write(f"SORGENTE: {TARGET_URL}\n")
        f.write(f"DATA RILEVATA: {detected_date.strftime('%d/%m/%Y')}\n")
        f.write(f"EVENTI ESTRATTI: {len(channels)}\n")
        f.write("PRIMI 10 EVENTI:\n")
        for ch in channels[:10]:
            f.write(f"- [{ch['group']}] {ch['name']} -> {ch['url']}\n")


if __name__ == "__main__":
    main()
