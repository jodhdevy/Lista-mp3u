from datetime import date, datetime, timedelta
import io
import os
import re
import unicodedata
import urllib.request
from urllib.parse import quote
import xml.etree.ElementTree as ET
from zoneinfo import ZoneInfo
from bs4 import BeautifulSoup
from PIL import Image, ImageDraw, ImageFont
from playwright.sync_api import sync_playwright
import requests

TARGET_URL = "https://sportsonline.st/"
OUTPUT_FILE = "sport.m3u"
DEBUG_FILE = "debug_sport.txt"
GROUP_NAME = "Sport Live IT"
ONLY_TODAY = True
ONLY_ITALIAN = True

OASPORT_RSS_URL = "https://www.oasport.it/tag/sport-in-tv-oggi/feed/"
GOAL_IT_URL = "https://www.goal.com/it/notizie/guida-tv-dove-vedere-tutto-il-calcio-in-diretta-e-streaming/1674frahvw8qt1nojf0cwjwlzr"

OPEN_EPG_URLS = [
    "https://www.open-epg.com/files/italy1.xml",
    "https://www.open-epg.com/files/italy2.xml",
    "https://www.open-epg.com/files/italy3.xml",
    "https://www.open-epg.com/files/italy4.xml",
]

LOGOS_DIR = "logos_eventi"
REPO_RAW_BASE = "https://raw.githubusercontent.com/jodhdevy/Lista-mp3u/main/logos_eventi"

ROME_TZ = ZoneInfo("Europe/Rome")
SOURCE_TZ = ZoneInfo("Europe/London")

HTTP_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
        " (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "it-IT,it;q=0.9,en;q=0.8",
}

DAYS_MAP = {
    "MONDAY": 0, "TUESDAY": 1, "WEDNESDAY": 2, "THURSDAY": 3,
    "FRIDAY": 4, "SATURDAY": 5, "SUNDAY": 6,
}

LANG_INITIALS = {
    "ITALIAN": "IT", "ITALY": "IT", "IT": "IT", "ITA": "IT",
    "ENGLISH": "EN", "UK": "EN", "US": "EN", "EN": "EN", "ENG": "EN",
    "SPANISH": "ES", "ES": "ES", "ESP": "ES",
    "PORTUGUESE": "PT", "PT": "PT", "POR": "PT",
    "BRAZILIAN": "BR", "BRA": "BR",
    "GERMAN": "DE", "DE": "DE", "GER": "DE",
    "FRENCH": "FR", "FR": "FR", "FRA": "FR",
    "TURKISH": "TR", "TR": "TR", "TUR": "TR",
    "DUTCH": "NL", "NL": "NL", "NED": "NL",
    "ARABIC": "AR", "AR": "AR",
    "POLISH": "PL", "PL": "PL",
}

DEFAULT_LOGOS = {
    "sky sport uno": "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/sky-sport-uno-it.png",
    "sky sport calcio": "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/sky-sport-calcio-it.png",
    "sky sport max": "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/sky-sport-max-it.png",
    "sky sport arena": "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/sky-sport-arena-it.png",
    "sky sport f1": "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/sky-sport-f1-it.png",
    "sky sport motogp": "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/sky-sport-motogp-it.png",
    "sky sport tennis": "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/sky-sport-tennis-it.png",
    "sky sport nba": "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/sky-sport-nba-it.png",
    "sky sport basket": "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/sky-sport-nba-it.png",
    "sky sport golf": "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/sky-sport-golf-it.png",
    "sky sport 24": "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/sky-sport-24-it.png",
    "sky sport": "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/sky-sport-uno-it.png",
    "dazn 1": "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/dazn-1-it.png",
    "dazn": "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/dazn-1-it.png",
    "eurosport 1": "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/eurosport-1-it.png",
    "eurosport 2": "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/eurosport-2-it.png",
    "rai 1": "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/rai-1-it.png",
    "rai 2": "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/rai-2-it.png",
    "rai 3": "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/rai-3-it.png",
    "rai sport": "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/rai-sport-it.png",
    "canale 5": "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/canale-5-it.png",
    "italia 1": "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/italia-1-it.png",
    "italia 2": "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/italia-2-it.png",
    "rete 4": "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/rete-4-it.png",
    "la7": "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/la7-it.png",
    "tv8": "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/tv8-it.png",
    "nove": "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/nove-it.png",
    "20 mediaset": "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/20-mediaset-it.png",
    "cielo": "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/cielo-it.png",
    "supertennis": "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/super-tennis-it.png",
    "sportitalia": "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/sport-italia-it.png",
    "solocalcio": "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/sport-italia-it.png",
}

ITALIAN_CHANNEL_TOKENS = (
    "sky sport uno", "sky sport calcio", "sky sport max", "sky sport arena",
    "sky sport f1", "sky sport motogp", "sky sport tennis", "sky sport nba",
    "sky sport basket", "sky sport golf", "sky sport 24", "sky sport mix",
    "sky sport collection", "sky sport action", "sky sport football",
    "sky sport serie a", "sky sport 251", "sky sport 252", "sky sport 253",
    "sky sport 254", "sky sport 255", "sky sport 256", "sky sport 257",
    "sky sport 258", "sky sport 259", "sky sport",
    "zona dazn", "dazn 1", "dazn 2", "dazn",
    "eurosport1", "eurosport2", "eurosport 1", "eurosport 2",
    "rai sport", "rai 1", "rai 2", "rai 3", "rai1", "rai2", "rai3",
    "canale 5", "italia 1", "italia 2", "rete 4", "20 mediaset",
    "la7", "la 7", "tv8", "nove", "cielo",
    "sportitalia", "solo calcio", "solocalcio", "supertennis",
)

CHANNEL_EXTRACT_REGEX = re.compile(
    r"\b(?:" + "|".join(re.escape(c) for c in ITALIAN_CHANNEL_TOKENS) + r")\b",
    re.I,
)

ITALIAN_MONTHS = {
    "gennaio": 1, "febbraio": 2, "marzo": 3, "aprile": 4,
    "maggio": 5, "giugno": 6, "luglio": 7, "agosto": 8,
    "settembre": 9, "ottobre": 10, "novembre": 11, "dicembre": 12,
}

WEEKDAY_NAMES = (
    "lunedì", "lunedi", "martedì", "martedi", "mercoledì", "mercoledi",
    "giovedì", "giovedi", "venerdì", "venerdi", "sabato", "domenica",
)

STOPWORDS = {
    "vs", "v", "fc", "cf", "ac", "as", "ss", "us", "ssd", "calcio",
    "basket", "volley", "diretta", "streaming", "sport", "serie", "coppa",
    "lega", "femminile", "maschile", "round", "turno", "finale", "ottavi",
}

_BADGE_CACHE: dict[str, str] = {}


def _strip_emoji_and_accents(text: str) -> str:
    txt = str(text or "")
    txt = re.sub(r"[\U0001F1E6-\U0001F1FF\U0001F300-\U0001FAFF\u2600-\u27BF]+", " ", txt)
    txt = unicodedata.normalize("NFKD", txt).encode("ascii", "ignore").decode("ascii")
    return txt


def clean_team_name(raw_team: str) -> str:
    t = _strip_emoji_and_accents(raw_team)
    t = re.sub(r"^\d{1,2}[:.]\d{2}\s+", "", t)
    if ":" in t:
        t = t.split(":")[-1]
    t = re.sub(r"\([^)]*\)", " ", t)
    t = re.sub(
        r"\b(?:fc|cf|ac|as|ss|us|ssd|bc|kk|hc|sc|u19|u21|u23|w|women|femminile|calcio|basket|volley)\b",
        " ",
        t,
        flags=re.I,
    )
    t = re.sub(r"\s+", " ", t).strip(" -–|/.,:")
    return t


def extract_teams(event_title: str) -> tuple[str, str] | None:
    txt = _strip_emoji_and_accents(event_title)
    txt = re.sub(r"^\d{1,2}[:.]\d{2}\s+", "", txt)
    if ":" in txt:
        after_colon = txt.split(":")[-1].strip()
        if re.search(r"\b(?:vs\.?|v|x|@)\b|\s+[-–]\s+", after_colon, re.I):
            txt = after_colon
    txt = re.sub(r"\([^)]*\)", " ", txt)
    txt = re.sub(r"\s*–\s*diretta\b.*$", "", txt, flags=re.I).strip()

    parts = re.split(r"\s+(?:vs\.?|v|x|@)\s+|\s+[-–]\s+", txt, maxsplit=1, flags=re.I)
    if len(parts) != 2:
        return None

    team_a = clean_team_name(parts[0])
    team_b = clean_team_name(parts[1])
    if len(team_a) < 2 or len(team_b) < 2:
        return None
    return team_a, team_b


def fetch_team_badge_url(team_name: str, timeout: int = 8) -> str:
    key = team_name.lower().strip()
    if not key:
        return ""
    if key in _BADGE_CACHE:
        return _BADGE_CACHE[key]

    url = f"https://www.thesportsdb.com/api/v1/json/3/searchteams.php?t={quote(team_name)}"
    try:
        r = requests.get(url, headers=HTTP_HEADERS, timeout=timeout)
        if r.status_code == 200:
            data = r.json() or {}
            teams = data.get("teams") or []
            for item in teams:
                badge = (item.get("strBadge") or item.get("strTeamBadge") or "").strip()
                if badge.startswith("http"):
                    _BADGE_CACHE[key] = badge
                    return badge
    except Exception:
        pass

    _BADGE_CACHE[key] = ""
    return ""


def _slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")


def _download_badge_image(url: str, size: int = 220) -> Image.Image | None:
    try:
        r = requests.get(url, headers=HTTP_HEADERS, timeout=10)
        if r.status_code != 200 or not r.content:
            return None
        img = Image.open(io.BytesIO(r.content)).convert("RGBA")
        img.thumbnail((size, size), Image.Resampling.LANCZOS)
        return img
    except Exception:
        return None


def _build_vs_image(img_a: Image.Image, img_b: Image.Image, out_path: str) -> bool:
    try:
        w, h = 640, 360
        canvas = Image.new("RGBA", (w, h), (18, 22, 32, 255))
        draw = ImageDraw.Draw(canvas)

        xa = (250 - img_a.width) // 2 + 20
        ya = (h - img_a.height) // 2
        canvas.paste(img_a, (xa, ya), img_a)

        xb = w - 270 + (250 - img_b.width) // 2
        yb = (h - img_b.height) // 2
        canvas.paste(img_b, (xb, yb), img_b)

        try:
            font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 52)
        except Exception:
            font = ImageFont.load_default()

        bbox = draw.textbbox((0, 0), "VS", font=font)
        tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
        draw.text(((w - tw) // 2, (h - th) // 2 - 4), "VS", fill=(255, 255, 255, 255), font=font)

        os.makedirs(LOGOS_DIR, exist_ok=True)
        canvas.save(out_path, "PNG")
        return True
    except Exception:
        return False


def get_event_logo(event_title: str, fallback_logo: str = "") -> str:
    teams = extract_teams(event_title)
    if not teams:
        return fallback_logo

    team_a, team_b = teams
    filename = f"{_slug(team_a)}_vs_{_slug(team_b)}.png"
    local_path = os.path.join(LOGOS_DIR, filename)
    public_url = f"{REPO_RAW_BASE}/{filename}"

    if os.path.exists(local_path):
        return public_url

    badge_a = fetch_team_badge_url(team_a)
    badge_b = fetch_team_badge_url(team_b)

    if badge_a and badge_b:
        img_a = _download_badge_image(badge_a)
        img_b = _download_badge_image(badge_b)
        if img_a and img_b and _build_vs_image(img_a, img_b, local_path):
            return public_url

    return badge_a or badge_b or fallback_logo


def http_get_bytes(url: str, headers: dict | None = None, timeout: int = 18) -> bytes:
    req = urllib.request.Request(url, headers=headers or HTTP_HEADERS)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def fetch_text(url: str) -> str:
    hdrs = dict(HTTP_HEADERS)
    hdrs["Referer"] = TARGET_URL
    try:
        raw = http_get_bytes(url, headers=hdrs, timeout=20).decode("utf-8", errors="ignore")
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


def normalize_channel_key(name: str) -> str:
    txt = str(name or "").lower()
    txt = re.sub(r"\[[^\]]*\]|\([^\)]*\)", " ", txt)
    txt = re.sub(r"[^a-z0-9]+", " ", txt).strip()
    if not txt:
        return ""

    txt = re.sub(r"\brai\s*uno\b|\brai\s*1\b", "rai 1", txt)
    txt = re.sub(r"\brai\s*due\b|\brai\s*2\b", "rai 2", txt)
    txt = re.sub(r"\brai\s*tre\b|\brai\s*3\b", "rai 3", txt)
    txt = re.sub(r"\bla\s*7\b", "la7", txt)
    txt = re.sub(r"\bcanale\s*5\b", "canale 5", txt)
    txt = re.sub(r"\b(?:italia|mediaset)\s*1\b", "italia 1", txt)
    txt = re.sub(r"\bitalia\s*2\b", "italia 2", txt)
    txt = re.sub(r"\brete\s*4\b", "rete 4", txt)
    txt = re.sub(r"\btv\s*8\b", "tv8", txt)
    txt = re.sub(r"\bsolo\s+calcio\b", "solocalcio", txt)
    txt = re.sub(r"\bsuper\s+tennis\b", "supertennis", txt)
    txt = re.sub(r"\bsport\s+italia\b", "sportitalia", txt)
    txt = re.sub(r"\bzona\s+dazn\b", "dazn 1", txt)
    txt = re.sub(r"\bsky\s+sports?\b", "sky sport", txt)
    txt = re.sub(r"\bsky\s+(?:sport\s+)?calcio\s*1?\b", "sky sport calcio", txt)
    txt = re.sub(r"\bsky\s+sport\s+1\b", "sky sport uno", txt)
    txt = re.sub(r"\beurosport\s*1\b", "eurosport 1", txt)
    txt = re.sub(r"\beurosport\s*2\b", "eurosport 2", txt)

    drop_tokens = {
        "it", "ita", "italy", "italia", "italian", "italiano",
        "hd", "fhd", "uhd", "4k", "sd", "hevc", "h265", "h264",
        "tv", "channel", "backup", "bk", "raw",
    }
    return " ".join(t for t in txt.split() if t not in drop_tokens)


def load_epg_and_logos() -> tuple[dict, dict]:
    logos = dict(DEFAULT_LOGOS)
    epg_ids = {}

    for xml_url in OPEN_EPG_URLS:
        try:
            raw_xml = http_get_bytes(xml_url, timeout=15)
            if not raw_xml:
                continue
            root = ET.fromstring(raw_xml)
            for ch_el in root.findall(".//channel"):
                ch_id = (ch_el.get("id") or "").strip()
                icon_el = ch_el.find("icon")
                src = (icon_el.get("src") or "").strip() if icon_el is not None else ""
                for disp_el in ch_el.findall("display-name"):
                    key = normalize_channel_key(disp_el.text or "")
                    if not key:
                        continue
                    if src.startswith("http"):
                        logos[key] = src
                    if ch_id and key not in epg_ids:
                        epg_ids[key] = ch_id
        except Exception:
            pass

    return logos, epg_ids


def resolve_channel_meta(channel_name: str, logos_map: dict, epg_map: dict) -> tuple[str, str]:
    key = normalize_channel_key(channel_name)
    if not key:
        return "", ""

    logo = logos_map.get(key, "")
    tvg_id = epg_map.get(key, "")

    if not logo:
        key_no_num = re.sub(r"\s+\d+$", "", key).strip()
        logo = logos_map.get(key_no_num, "")
    if not logo and key.startswith("sky sport 25"):
        logo = logos_map.get("sky sport calcio", "")
    if not logo and key.startswith("dazn"):
        logo = logos_map.get("dazn 1", "")

    if not tvg_id:
        key_no_num = re.sub(r"\s+\d+$", "", key).strip()
        tvg_id = epg_map.get(key_no_num, "")
    if not tvg_id and key.startswith("sky sport 25"):
        tvg_id = epg_map.get("sky sport calcio", "")
    if not tvg_id and key.startswith("dazn"):
        tvg_id = epg_map.get("dazn 1", "")

    return logo, tvg_id


def detect_day_status(text: str, today_rome: date) -> str:
    low = re.sub(r"\s+", " ", str(text or "")).strip().lower()
    if not low:
        return "neutral"

    wd_a = WEEKDAY_NAMES[today_rome.weekday() * 2]
    wd_b = WEEKDAY_NAMES[today_rome.weekday() * 2 + 1]

    m_date = re.search(r"\b(\d{1,2})\s+(" + "|".join(ITALIAN_MONTHS.keys()) + r")\b", low)
    if m_date:
        d_num = int(m_date.group(1))
        m_num = ITALIAN_MONTHS[m_date.group(2)]
        return "today" if (d_num == today_rome.day and m_num == today_rome.month) else "other"

    if re.search(r"\b(?:domani|dopodomani|ieri)\b", low):
        return "other"

    has_today = bool(re.search(rf"\b(?:{re.escape(wd_a)}|{re.escape(wd_b)})\b", low))
    other_wds = [w for w in WEEKDAY_NAMES if w not in (wd_a, wd_b)]
    has_other = bool(re.search(r"\b(?:" + "|".join(re.escape(w) for w in other_wds) + r")\b", low))

    if has_other and not has_today:
        return "other"
    if "oggi" in low or "stasera" in low or has_today:
        return "today"
    return "neutral"


def extract_tv_channels(raw_text: str) -> list[str]:
    found, seen = [], set()
    for m in CHANNEL_EXTRACT_REGEX.finditer(raw_text or ""):
        ch = re.sub(r"\s+", " ", m.group(0)).strip()
        k = normalize_channel_key(ch)
        if k and k not in seen:
            seen.add(k)
            found.append(ch)
    return found


def tokenize_title(text: str) -> set[str]:
    clean_t = re.sub(r"[^a-z0-9]+", " ", str(text or "").lower())
    return {t for t in clean_t.split() if len(t) >= 3 and t not in STOPWORDS}


def fetch_italian_guide_events(today_rome: date) -> list[dict]:
    guide = []

    try:
        xml_raw = http_get_bytes(OASPORT_RSS_URL, timeout=15).decode("utf-8", errors="ignore")
        root = ET.fromstring(xml_raw.encode("utf-8", errors="ignore"))
        for item in root.findall(".//item")[:5]:
            t = (item.findtext("title") or "").lower()
            if "sport in tv oggi" in t or "programmi" in t:
                enc = item.find("{http://purl.org/rss/1.0/modules/content/}encoded")
                html = enc.text if (enc is not None and enc.text) else (item.findtext("description") or "")
                soup = BeautifulSoup(html, "html.parser")
                for line in soup.get_text("\n").splitlines():
                    line = line.strip()
                    if not line or detect_day_status(line, today_rome) == "other":
                        continue
                    m = re.match(r"^(\d{1,2})[:.](\d{2})\s+(.+)$", line)
                    if not m:
                        continue
                    hhmm = f"{int(m.group(1)):02d}:{int(m.group(2)):02d}"
                    chs = extract_tv_channels(m.group(3))
                    if chs:
                        guide.append({
                            "time": hhmm,
                            "tokens": tokenize_title(m.group(3)),
                            "channel": chs[0],
                        })
                break
    except Exception:
        pass

    try:
        html_goal = http_get_bytes(GOAL_IT_URL, timeout=15).decode("utf-8", errors="ignore")
        soup = BeautifulSoup(html_goal, "html.parser")
        day_status = "today"
        for tag in soup.find_all(["h2", "h3", "h4", "li", "p", "tr"]):
            txt = re.sub(r"\s+", " ", tag.get_text(" ", strip=True)).strip()
            if not txt:
                continue
            if tag.name in ("h2", "h3", "h4"):
                st = detect_day_status(txt, today_rome)
                if st in ("today", "other"):
                    day_status = st
                continue
            m = re.match(r"^(\d{1,2})[:.](\d{2})\s*[-–:]?\s*(.+)$", txt)
            if not m:
                st = detect_day_status(txt, today_rome)
                if st in ("today", "other") and len(txt) <= 80:
                    day_status = st
                continue
            if day_status == "other":
                continue
            hhmm = f"{int(m.group(1)):02d}:{int(m.group(2)):02d}"
            chs = extract_tv_channels(m.group(3))
            if chs:
                guide.append({
                    "time": hhmm,
                    "tokens": tokenize_title(m.group(3)),
                    "channel": chs[0],
                })
    except Exception:
        pass

    return guide


def match_italian_broadcaster(event_title: str, time_rome_str: str, guide_events: list[dict]) -> str:
    ev_tokens = tokenize_title(event_title)
    if not ev_tokens:
        return ""

    best_channel = ""
    best_score = 0

    for g in guide_events:
        overlap = len(ev_tokens & g["tokens"])
        if overlap == 0:
            continue
        score = overlap * 10
        if g["time"] == time_rome_str:
            score += 5
        if score > best_score:
            best_score = score
            best_channel = g["channel"]

    return best_channel if best_score >= 10 else ""


def detect_base_date_rome(text: str, fallback_rome: date) -> date:
    m = re.search(r"LAST\s+UPDATE:\s*(\d{1,2})[-/](\d{1,2})[-/](\d{2,4})", text, re.I)
    if m:
        d, mo, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
        if y < 100:
            y += 2000
        try:
            dt_src = datetime(y, mo, d, 12, 0, tzinfo=SOURCE_TZ)
            return dt_src.astimezone(ROME_TZ).date()
        except ValueError:
            pass
    return fallback_rome


def convert_src_time_to_rome(day_ref: date, time_str: str) -> tuple[date, str]:
    hh, mm = map(int, time_str.split(":"))
    dt_src = datetime(day_ref.year, day_ref.month, day_ref.day, hh, mm, tzinfo=SOURCE_TZ)
    dt_rome = dt_src.astimezone(ROME_TZ)
    return dt_rome.date(), dt_rome.strftime("%H:%M")


def to_initials(lang_raw: str) -> str:
    parts = [p.strip().upper() for p in re.split(r"[&/,]+", lang_raw) if p.strip()]
    codes = []
    for p in parts:
        code = LANG_INITIALS.get(p, p[:2])
        if code and code not in codes:
            codes.append(code)
    return "/".join(codes) if codes else "INT"


def parse_link_end_code(url: str) -> tuple[str, str]:
    mp = re.search(r"/channels/([a-zA-Z0-9_-]+)/([a-zA-Z0-9_-]+)\.php(?:\?.*)?$", url, re.I)
    if mp:
        return mp.group(1).upper(), mp.group(2).upper()

    tail = url.rstrip("/").split("/")[-1]
    tail = re.sub(r"\.(?:php|m3u8|html?)(?:\?.*)?$", "", tail, flags=re.I)
    return "", tail.upper()


def main():
    now_rome = datetime.now(ROME_TZ)
    today_rome = now_rome.date()

    logos_map, epg_map = load_epg_and_logos()
    guide_events = fetch_italian_guide_events(today_rome)

    raw = fetch_text(TARGET_URL)
    if "<html" in raw.lower() or "<pre" in raw.lower():
        raw = re.sub(r"<[^>]+>", "\n", raw)

    lines = [re.sub(r"\s+", " ", l).strip() for l in raw.splitlines() if l.strip()]
    base_date_rome = detect_base_date_rome(raw, today_rome)
    current_date_rome = base_date_rome
    day_lang_map = {}
    channels = []
    total_parsed = 0
    total_it_found = 0

    for line in lines:
        up = line.upper()

        if up in DAYS_MAP:
            target_wd = DAYS_MAP[up]
            diff = (target_wd - base_date_rome.weekday()) % 7
            if diff == 6 and (today_rome - base_date_rome).days <= 1:
                current_date_rome = base_date_rome - timedelta(days=1)
            else:
                current_date_rome = base_date_rome + timedelta(days=diff)
            day_lang_map = {}
            continue

        m_leg = re.match(r"^([A-Z]{2,5}\d{1,2})\s+([A-Z &/]+)$", up)
        if m_leg:
            code_k = m_leg.group(1).strip()
            lang_v = re.sub(r"\s+", " ", m_leg.group(2)).strip()
            day_lang_map[code_k] = f"{day_lang_map[code_k]} & {lang_v}" if code_k in day_lang_map else lang_v
            continue

        m = re.match(r"^(\d{1,2}:\d{2})\s+(.+?)\s*\|\s*(https?://\S+)$", line)
        if m:
            total_parsed += 1
            raw_hm = f"{int(m.group(1).split(':')[0]):02d}:{int(m.group(1).split(':')[1]):02d}"
            ev_date_rome, time_rome_str = convert_src_time_to_rome(current_date_rome, raw_hm)

            event = re.sub(r"\s+", " ", m.group(2)).strip().replace(",", " ")
            url = m.group(3).strip()

            folder, link_end = parse_link_end_code(url)
            raw_lang = day_lang_map.get(link_end) or folder or "INT"
            initials = to_initials(raw_lang)
            is_italian = "IT" in initials.split("/") or "/it/" in url.lower()

            if is_italian:
                total_it_found += 1

            if ONLY_TODAY and ev_date_rome != today_rome:
                continue

            if ONLY_ITALIAN and not is_italian:
                continue

            broadcaster = match_italian_broadcaster(event, time_rome_str, guide_events)
            if not broadcaster:
                broadcaster = "Sky Sport Uno" if ("volley" in event.lower() or "basket" in event.lower()) else "DAZN 1"

            channel_logo, tvg_id = resolve_channel_meta(broadcaster, logos_map, epg_map)
            logo_url = get_event_logo(event, fallback_logo=channel_logo)
            broadcaster_label = broadcaster.upper()
            date_str = ev_date_rome.strftime("%d/%m/%Y")

            title = f"{time_rome_str} {event} ({broadcaster_label})"
            if link_end:
                title += f" [{link_end}]"

            channels.append({
                "name": title,
                "url": url,
                "logo": logo_url,
                "tvg_id": tvg_id,
                "broadcaster": broadcaster_label,
                "date_str": date_str,
                "time": time_rome_str,
            })

    channels.sort(key=lambda c: (c["time"], c["name"].lower()))

    date_header = today_rome.strftime("%d/%m/%Y")
    out = [
        "#EXTM3U",
        f'#EXTINF:-1 tvg-name="══════ SPORT LIVE IT ({date_header}) ══════" group-title="{GROUP_NAME}",══════ SPORT LIVE IT ({date_header}) ══════',
        "http://127.0.0.1/intestazione_eventi.m3u8",
    ]
    for ch in channels:
        out.append(
            f'#EXTINF:-1 tvg-id="{ch["tvg_id"]}" tvg-name="{ch["name"]}" tvg-logo="{ch["logo"]}" group-title="{GROUP_NAME}",{ch["name"]}'
        )
        out.append(ch["url"])

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        f.write("\n".join(out) + "\n")

    with_logo = sum(1 for c in channels if c["logo"])
    with_epg = sum(1 for c in channels if c["tvg_id"])
    dbg_lines = [
        f"DATA ITALIA: {now_rome.strftime('%Y-%m-%d %H:%M')} | EVENTI LETTI: {total_parsed} | IT RILEVATI: {total_it_found} | EVENTI FINALI: {len(channels)} | CON LOGO: {with_logo} | CON EPG: {with_epg}",
        "--- DETTAGLIO EVENTI IT ---",
    ] + [
        f"  - {c['name']} | Data IT: {c['date_str']} | Canale: {c['broadcaster']} | EPG: {c['tvg_id'] or 'NO'} | Logo: {c['logo'] or 'NO'}"
        for c in channels
    ]
    with open(DEBUG_FILE, "w", encoding="utf-8") as f:
        f.write("\n".join(dbg_lines) + "\n")


if __name__ == "__main__":
    main()
