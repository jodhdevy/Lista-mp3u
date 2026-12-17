import io
import json
import os
import re
import traceback
import unicodedata
from urllib.parse import quote, urljoin
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
import requests
from PIL import Image, ImageDraw, ImageFont
from playwright.sync_api import sync_playwright

EMBED_DOMAIN = "https://thedaddy.li"
SCRAPE_MIRRORS = [
    "https://thedaddy.li",
    "https://dlhd.pk",
    "https://dlhd.st",
    "https://thedaddy.pk",
]
PLAYER_VARIANTS = [
    ("V1", "stream"),
    ("V2", "cast"),
    ("V3", "watch"),
    ("V4", "plus"),
]

OUTPUT_FILE = "dlhd.m3u"
DEBUG_FILE = "debug_dlhd.txt"

LOGOS_DIR = "logos_eventi"
REPO_RAW_BASE = "https://raw.githubusercontent.com/jodhdevy/Lista-mp3u/main/logos_eventi"

ROME_TZ = ZoneInfo("Europe/Rome")
UK_TZ = ZoneInfo("Europe/London")

HTTP_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
        " (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "it-IT,it;q=0.9,en;q=0.8",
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

ITALIAN_DOMESTIC = (
    "rai 1", "rai 2", "rai 3", "rai 4", "rai 5", "rai1", "rai2", "rai3",
    "rai sport", "rai news", "rai movie", "rai premium", "rai gulp", "rai yoyo",
    "canale 5", "italia 1", "italia 2", "rete 4", "la7", "la 7", "tv8", "nove",
    "mediaset", "20 mediaset", "twentyseven", "cine34", "la5", "iris",
    "boing", "cartoonito", "focus", "real time", "dmax", "giallo",
    "top crime", "cielo", "tgcom24", "sportitalia", "solo calcio", "supertennis",
    "sky sport uno", "sky sport calcio", "sky sport 24", "sky sport f1",
    "sky sport motogp", "sky sport arena", "sky sport max", "sky sport tennis",
    "sky sport basket", "sky sport nba", "sky sport golf", "sky sport mix",
    "sky sport collection", "sky sport action", "sky sport football",
    "sky sport serie a", "sky sport 25", "sky sports 25",
    "sky cinema", "sky uno", "sky atlantic", "sky tg24",
    "dazn it", "dazn 1 it", "dazn 2 it", "dazn italia", "zona dazn",
    "prime video it", "amazon prime it", "now sport it", "now tv it",
    "eurosport 1 it", "eurosport 2 it", "rsi la 1", "rsi la 2", "rsi la1", "rsi la2",
)

ITALIAN_EVENTS_KEYWORDS = (
    "serie a", "serie b", "serie c", "coppa italia", "supercoppa italiana",
    "lega basket", "superlega",
    "juventus", "inter", "internazionale", "ac milan", "milan", "napoli", "roma", "lazio",
    "atalanta", "fiorentina", "bologna", "torino", "udinese", "genoa",
    "cagliari", "venezia", "lecce", "empoli", "parma", "como", "verona",
    "hellas", "monza", "sassuolo", "palermo", "sampdoria", "bari",
    "cremonese", "spezia", "pisa", "brescia", "salernitana", "frosinone",
    "catanzaro", "cesena", "modena", "mantova", "reggiana", "cosenza",
    "sudtirol", "juve stabia", "carrarese", "cittadella", "arezzo", "avellino",
    "perugia", "pergolettese", "novara", "gubbio", "potenza", "giugliano",
)

ITALIAN_EVENTS_REGEX = re.compile(
    r"\b(?:" + "|".join(re.escape(k) for k in ITALIAN_EVENTS_KEYWORDS) + r")\b",
    re.I,
)

NON_ITALIAN_LEAGUES_REGEX = re.compile(
    r"\b(?:nfl|nba|nhl|mlb|mls|ncaa|afl|nrl|premier league|la liga|bundesliga|ligue 1|romania superliga|superliga)\b",
    re.I,
)

FOREIGN_MARKERS = {
    "uk", "spain", "es", "de", "germany", "bundesliga", "france", "fr",
    "portugal", "pt", "usa", "us", "canada", "ca", "nl", "dutch",
    "poland", "pl", "turkey", "tr", "brazil", "br", "arabic", "ar",
    "latam", "mx", "argentina", "be", "belgium", "ch", "austria", "at",
    "greece", "gr", "romania", "ro", "bulgaria", "bg", "serbia",
    "croatia", "hungary", "czech", "sweden", "norway", "denmark", "nz",
    "cyprus", "russia",
}

IGNORED_PATHS = (
    "webmasters.php", "contact.php", "api.php", "index.php", "24-7-channels.php",
    "schedule.php", "discord.gg", "t.me", "nakopay.com", "chatango.com",
)

MONTH_MAP = {
    "jan": 1, "january": 1, "feb": 2, "february": 2, "mar": 3, "march": 3,
    "apr": 4, "april": 4, "may": 5, "jun": 6, "june": 6, "jul": 7, "july": 7,
    "aug": 8, "august": 8, "sep": 9, "sept": 9, "september": 9,
    "oct": 10, "october": 10, "nov": 11, "november": 11, "dec": 12, "december": 12,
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


def strip_raw_id(val: str) -> str:
    txt = re.sub(r"\(?\bID\s*:?\s*\d+\)?", "", str(val or ""), flags=re.I)
    txt = re.sub(r"^(?:LIVE\s*[•|\-:]?\s*|[▼▶►▾▸>v]\s+)+", "", txt, flags=re.I)
    txt = re.sub(r"\s*[▼▶►▾▸>v]$", "", txt)
    return re.sub(r"\s+", " ", txt).replace('"', "").replace(",", " ").strip()


def sanitize_m3u_text(val: str) -> str:
    return re.sub(r"\s+", " ", str(val or "")).replace('"', "").replace(",", " ").strip()


def normalize_channel_key(name: str) -> str:
    txt = strip_raw_id(name).lower()
    txt = re.sub(r"\[(?:it|ita|live(?:\s*#?\d+)?|v\d+)\]", " ", txt, flags=re.I)
    txt = re.sub(r"[^a-z0-9]+", " ", txt).strip()
    if not txt:
        return ""
    txt = re.sub(r"\brai\s*([1-5])\b", r"rai \1", txt)
    txt = re.sub(r"\bla\s*7\b", "la7", txt)
    txt = re.sub(r"\bzona\s+dazn\b", "dazn", txt)
    txt = re.sub(r"\bsky\s+(?:sport|calcio)\s*(?:\d+\s*)?(25[1-9])\b", r"sky sport calcio", txt)
    txt = re.sub(r"\bsky\s+sport\s+1\b", "sky sport uno", txt)
    drop_tokens = {"it", "ita", "italy", "italia", "italian", "italiano", "hd", "fhd", "uhd", "4k", "sd", "tv", "channel"}
    return " ".join(t for t in txt.split() if t not in drop_tokens)


def find_channel_logo(channel_name: str) -> str:
    key = normalize_channel_key(channel_name)
    if not key:
        return ""
    if key in DEFAULT_LOGOS:
        return DEFAULT_LOGOS[key]
    key_no_num = re.sub(r"\s+\d+$", "", key).strip()
    if key_no_num in DEFAULT_LOGOS:
        return DEFAULT_LOGOS[key_no_num]
    if key.startswith("dazn"):
        return DEFAULT_LOGOS["dazn"]
    if key.startswith("sky sport"):
        return DEFAULT_LOGOS["sky sport"]
    return ""


def parse_schedule_date(date_header: str):
    if not date_header:
        return None
    m_iso = re.search(r"\b(20\d{2})-(\d{1,2})-(\d{1,2})\b", date_header)
    if m_iso:
        try:
            return datetime(int(m_iso.group(1)), int(m_iso.group(2)), int(m_iso.group(3))).date()
        except ValueError:
            return None
    m_txt = re.search(r"\b(\d{1,2})(?:st|nd|rd|th)?\s+([A-Za-z]{3,9})\s+(20\d{2})\b", date_header, re.I)
    if m_txt:
        mon = MONTH_MAP.get(m_txt.group(2).lower())
        if mon:
            try:
                return datetime(int(m_txt.group(3)), mon, int(m_txt.group(1))).date()
            except ValueError:
                return None
    m_mdy = re.search(r"\b([A-Za-z]{3,9})\s+(\d{1,2})(?:st|nd|rd|th)?,?\s+(20\d{2})\b", date_header, re.I)
    if m_mdy:
        mon = MONTH_MAP.get(m_mdy.group(1).lower())
        if mon:
            try:
                return datetime(int(m_mdy.group(3)), mon, int(m_mdy.group(2))).date()
            except ValueError:
                return None
    return None


def parse_event_datetime(time_str: str, date_header: str, now_rome: datetime):
    m = re.search(r"\b(\d{1,2}):(\d{2})\b", f"{time_str or ''}".strip())
    if not m:
        return None
    hour, minute = int(m.group(1)), int(m.group(2))
    if not (0 <= hour <= 23 and 0 <= minute <= 59):
        return None
    is_uk = bool(re.search(r"\b(?:uk|gmt|bst)\b", f"{time_str} {date_header}", re.I))
    tz = UK_TZ if is_uk else ROME_TZ
    parsed_date = parse_schedule_date(date_header)
    if parsed_date is not None:
        return datetime(parsed_date.year, parsed_date.month, parsed_date.day, hour, minute, tzinfo=tz).astimezone(ROME_TZ)
    return now_rome.astimezone(tz).replace(hour=hour, minute=minute, second=0, microsecond=0).astimezone(ROME_TZ)


def format_rome_time(dt_rome: datetime, fallback_time: str) -> str:
    if dt_rome is not None:
        return dt_rome.strftime("%H:%M")
    m = re.search(r"\b(\d{1,2}:\d{2})\b", fallback_time or "")
    return m.group(1) if m else ""


def is_today_event(time_str: str, date_header: str, now_rome: datetime) -> bool:
    dt_rome = parse_event_datetime(time_str, date_header, now_rome)
    if dt_rome is None:
        return True
    today_rome = now_rome.date()
    if dt_rome.date() == today_rome:
        return True
    if dt_rome.date() == (today_rome + timedelta(days=1)) and dt_rome.hour < 3:
        return True
    if now_rome.hour < 3 and dt_rome.date() == (today_rome - timedelta(days=1)) and dt_rome.hour >= 21:
        return True
    return False


def is_italian_channel(name: str) -> bool:
    low = name.lower()
    tokens = set(re.split(r"[\s\-_\[\]\(\)|:,/]+", low))
    has_it = bool({"italy", "italia", "italian", "italiano", "it", "ita"} & tokens) or "🇮🇹" in low
    if tokens & FOREIGN_MARKERS and not has_it:
        return False
    if has_it:
        return True
    return any(re.search(r"\b" + re.escape(brand) + r"\b", low) for brand in ITALIAN_DOMESTIC)


def is_italian_event(event_title: str) -> bool:
    low = f" {event_title.lower()} "
    if re.search(r"\b(italy|italia|italian|italiano|ita)\b", low) or "🇮🇹" in event_title:
        return True
    if re.search(r"[\[\(\|\-:]\s*it\s*[\]\)\|\-:]?|\bit\s*$", event_title.strip(), re.I):
        return True
    if NON_ITALIAN_LEAGUES_REGEX.search(low):
        return False
    return bool(ITALIAN_EVENTS_REGEX.search(low))


def is_generic_stream_label(ch_name: str) -> bool:
    return bool(
        re.match(
            r"^(?:(?:channel|ch|stream|link|hd|sd)\s*#?\d+(?:\s*-\s*channel)?|backup\s*stream(?:\s*\d+)?|event\s*(?:sd|hd)\s*stream(?:\s*\d+)?)$",
            ch_name.strip(),
            re.I,
        )
    )


def extract_id_from_url(href: str) -> str:
    if not href or any(bad in href.lower() for bad in IGNORED_PATHS):
        return ""
    for pat in (
        r"stream-(\d+)\.php",
        r"watch\.php\?[^\"'\s]*\bid=(\d+)",
        r"[?&](?:id|ch|channel|stream)=(\d+)(?:&|$)",
        r"/(?:stream|watch|cast|plus|player)/(\d+)(?:[/?#]|$)",
        r"/channel/[^/]+/(\d+)(?:[/?#]|$)",
    ):
        m = re.search(pat, href, re.I)
        if m:
            return m.group(1)
    return ""


def parse_schedule_json(obj, live_found: dict, date_ctx: str = ""):
    if isinstance(obj, list):
        for item in obj:
            parse_schedule_json(item, live_found, date_ctx)
    elif isinstance(obj, dict):
        ch_lists = []
        for key in ("channels", "channels2", "streams", "links", "servers", "sources", "items"):
            val = obj.get(key)
            if isinstance(val, list):
                ch_lists.extend(val)
            elif isinstance(val, dict):
                ch_lists.extend(val.values())

        event_title = (
            obj.get("event") or obj.get("match") or obj.get("title") or obj.get("name")
            or obj.get("game") or obj.get("fixture") or obj.get("event_name") or obj.get("match_name")
        )
        event_time = str(obj.get("time") or obj.get("start_time") or obj.get("kickoff") or "").strip()
        local_date = str(obj.get("date") or obj.get("day") or date_ctx or "").strip()

        if isinstance(event_title, str) and ch_lists:
            ev_clean = strip_raw_id(event_title)
            for ch in ch_lists:
                if not isinstance(ch, dict):
                    continue
                c_name = strip_raw_id(ch.get("channel_name") or ch.get("name") or ch.get("title") or "")
                c_id = str(ch.get("channel_id") or ch.get("id") or ch.get("stream_id") or "").strip()
                if not c_id.isdigit():
                    c_id = extract_id_from_url(str(ch.get("url") or ch.get("link") or ""))
                if c_id.isdigit():
                    live_found.setdefault(c_id, []).append({
                        "channel": c_name or f"Channel {c_id}",
                        "event": ev_clean, "time": event_time, "date": local_date,
                    })

        for k, v in obj.items():
            if isinstance(v, (dict, list)):
                next_date = k if (isinstance(k, str) and ("schedule" in k.lower() or re.search(r"20\d{2}", k))) else local_date
                parse_schedule_json(v, live_found, next_date)


def extract_247_json(obj, found: dict):
    if isinstance(obj, list):
        for item in obj:
            extract_247_json(item, found)
    elif isinstance(obj, dict):
        if "event" in obj or "channels" in obj or "channels2" in obj:
            return
        name = obj.get("name") or obj.get("title") or obj.get("channel_name")
        ch_id = str(obj.get("id") or obj.get("channel_id") or obj.get("stream_id") or "").strip()
        if not ch_id.isdigit():
            ch_id = extract_id_from_url(str(obj.get("url") or obj.get("link") or obj.get("stream") or ""))
        if isinstance(name, str) and name.strip() and ch_id.isdigit():
            found[ch_id] = strip_raw_id(name)
        for v in obj.values():
            if isinstance(v, (dict, list)):
                extract_247_json(v, found)


def main():
    now_rome = datetime.now(ROME_TZ)
    channels_247, live_events_raw, dom_live_italian, errors = {}, {}, {}, []
    used_mirror = "Nessuno"
    current_mode = "schedule"

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(
                headless=True,
                args=["--no-sandbox", "--disable-dev-shm-usage", "--disable-blink-features=AutomationControlled"],
            )
            context = browser.new_context(
                user_agent=HTTP_HEADERS["User-Agent"],
                viewport={"width": 1280, "height": 900},
                timezone_id="Europe/Rome",
                locale="it-IT",
            )
            page = context.new_page()

            def on_response(resp):
                u = resp.url
                if not any(d in u for d in ("thedaddy", "dlhd", "dlstreams", "dlive")):
                    return
                if any(u.lower().endswith(e) for e in (".css", ".png", ".jpg", ".svg", ".woff2", ".ico")):
                    return
                try:
                    raw_txt = resp.text().strip()
                    if raw_txt.startswith(("{", "[")):
                        data = json.loads(raw_txt)
                        if current_mode == "schedule" or "schedule" in u.lower():
                            parse_schedule_json(data, live_events_raw)
                        else:
                            extract_247_json(data, channels_247)
                except Exception:
                    pass

            page.on("response", on_response)

            def collect_dom_schedule_italian():
                items = page.evaluate("""() => {
                    const out = [];
                    const timeRe = /\b\d{1,2}:\d{2}\b/;
                    const pureTimeRe = /^\d{1,2}:\d{2}$/;
                    const catRe = /^(?:all\s+.*events|soccer|football|basketball|tennis|cricket|motorsport|baseball|hockey|boxing|mma|rugby|golf|schedule|24\/7)$/i;

                    function hasStreamUrl(el) {
                        if (!el) return false;
                        const selfHref = (el.getAttribute && el.getAttribute('href')) || '';
                        if (/stream-\d+\.php|watch\.php|\/(?:stream|watch|cast|plus|player)\/\d+/i.test(selfHref)) return true;
                        return Boolean(el.querySelector && el.querySelector('a[href*="stream-"], a[href*="watch.php"], a[href*="/stream/"], a[href*="/watch/"], a[href*="/cast/"], a[href*="/plus/"]'));
                    }

                    function extractHeader(el, targetEl, requireTime) {
                        if (!el || el === targetEl || el.contains(targetEl) || hasStreamUrl(el)) return '';
                        const txt = (el.textContent || '').trim().replace(/\s+/g, ' ');
                        if (!txt || txt.length > 220 || catRe.test(txt)) return '';
                        if (txt.length >= 8 && timeRe.test(txt)) return txt;
                        if (txt.length >= 6 && !pureTimeRe.test(txt)) {
                            const prevSib = el.previousElementSibling;
                            if (prevSib && !hasStreamUrl(prevSib)) {
                                const prevTxt = (prevSib.textContent || '').trim().replace(/\s+/g, ' ');
                                if (pureTimeRe.test(prevTxt)) return `${prevTxt} ${txt}`;
                            }
                            const nextSib = el.nextElementSibling;
                            if (nextSib && !hasStreamUrl(nextSib)) {
                                const nextTxt = (nextSib.textContent || '').trim().replace(/\s+/g, ' ');
                                if (pureTimeRe.test(nextTxt)) return `${nextTxt} ${txt}`;
                            }
                        }
                        if (!requireTime && txt.length >= 10 && /(?:\bvs\.?\b|\bv\.?\b|:)/i.test(txt)) return txt;
                        return '';
                    }

                    function findEventTitle(el) {
                        const directAttr = el.getAttribute('data-event') || el.getAttribute('data-match') || el.getAttribute('data-title');
                        if (directAttr && directAttr.trim().length >= 6) return directAttr.trim();
                        const wrapWithAttr = el.closest('[data-event], [data-match], [data-title]');
                        if (wrapWithAttr && wrapWithAttr !== el) {
                            const wAttr = wrapWithAttr.getAttribute('data-event') || wrapWithAttr.getAttribute('data-match') || wrapWithAttr.getAttribute('data-title');
                            if (wAttr && wAttr.trim().length >= 6) return wAttr.trim();
                        }
                        let node = el;
                        for (let i = 0; i < 8 && node; i++) {
                            let prev = node.previousElementSibling, steps = 0;
                            while (prev && steps < 5) {
                                const h = extractHeader(prev, el, true);
                                if (h) return h;
                                prev = prev.previousElementSibling;
                                steps++;
                            }
                            const hFirst = extractHeader(node.firstElementChild, el, true);
                            if (hFirst) return hFirst;
                            node = node.parentElement;
                        }
                        node = el;
                        for (let i = 0; i < 6 && node; i++) {
                            if (node.previousElementSibling) {
                                const h = extractHeader(node.previousElementSibling, el, false);
                                if (h) return h;
                            }
                            node = node.parentElement;
                        }
                        return '';
                    }

                    document.querySelectorAll('a[href], [onclick], [data-id], [data-channel], [data-stream]').forEach(el => {
                        if (el.closest('nav, header, footer')) return;
                        const href = el.getAttribute('href') || '';
                        const onclick = el.getAttribute('onclick') || '';
                        const dataId = el.getAttribute('data-id') || el.getAttribute('data-channel') || el.getAttribute('data-stream') || '';
                        const text = (el.textContent || el.getAttribute('title') || '').trim().replace(/\s+/g, ' ');
                        if (!href && !onclick && !dataId) return;
                        out.push({ href, onclick, dataId, text, eventTitle: findEventTitle(el) });
                    });
                    return out;
                }""")

                for item in items:
                    ch_id = item["dataId"].strip() if str(item["dataId"]).strip().isdigit() else extract_id_from_url(f"{item['href']} {item['onclick']}")
                    name = strip_raw_id(item["text"])
                    ev_title = strip_raw_id(item.get("eventTitle") or "")
                    if not ch_id.isdigit() or not name or len(name) < 2:
                        continue
                    is_it_ch = is_italian_channel(name) and not is_generic_stream_label(name)
                    is_it_ev = is_generic_stream_label(name) and bool(ev_title) and is_italian_event(ev_title)
                    if is_it_ch or is_it_ev:
                        dom_live_italian.setdefault(ch_id, []).append({
                            "channel": name, "event": ev_title, "is_named_channel": is_it_ch,
                        })

            def collect_dom_247():
                items = page.evaluate("""() => {
                    const out = [];
                    document.querySelectorAll('a[href], [data-id], [data-channel], [data-stream]').forEach(el => {
                        if (el.closest('nav, header, footer')) return;
                        const href = el.getAttribute('href') || '';
                        const dataId = el.getAttribute('data-id') || el.getAttribute('data-channel') || el.getAttribute('data-stream') || '';
                        const text = (el.textContent || el.getAttribute('title') || '').trim().replace(/\s+/g, ' ');
                        if (!href && !dataId) return;
                        out.push({ href, dataId, text });
                    });
                    return out;
                }""")
                for item in items:
                    ch_id = item["dataId"].strip() if str(item["dataId"]).strip().isdigit() else extract_id_from_url(item["href"])
                    name = strip_raw_id(item["text"])
                    if ch_id.isdigit() and name and len(name) >= 2 and not is_generic_stream_label(name):
                        channels_247[ch_id] = name

            for mirror in SCRAPE_MIRRORS:
                try:
                    current_mode = "schedule"
                    resp = page.goto(mirror + "/", wait_until="domcontentloaded", timeout=30000)
                    if not resp or resp.status >= 400:
                        continue
                    page.wait_for_timeout(4500)

                    sched_txt = page.evaluate(
                        f"async () => {{ try {{ const r = await fetch('{mirror}/schedule/schedule-generated.json'); return r.ok ? await r.text() : ''; }} catch (e) {{ return ''; }} }}"
                    )
                    if sched_txt.strip().startswith(("{", "[")):
                        parse_schedule_json(json.loads(sched_txt), live_events_raw)

                    collect_dom_schedule_italian()

                    current_mode = "247"
                    page.goto(urljoin(mirror + "/", "24-7-channels.php"), wait_until="domcontentloaded", timeout=30000)
                    page.wait_for_timeout(3500)
                    collect_dom_247()

                    if len(channels_247) > 15 or len(live_events_raw) > 15 or len(dom_live_italian) > 5:
                        used_mirror = mirror
                        break
                    elif used_mirror == "Nessuno":
                        used_mirror = mirror
                except Exception as e:
                    errors.append(f"Mirror {mirror}: {e}")

            browser.close()
    except Exception:
        errors.append(traceback.format_exc())

    italian_247_only = {cid: name for cid, name in channels_247.items() if is_italian_channel(name) and not is_generic_stream_label(name)}
    italian_247_by_norm_name = {}
    for ch_id_247, name_247 in italian_247_only.items():
        norm_k = normalize_channel_key(name_247)
        if norm_k:
            italian_247_by_norm_name.setdefault(norm_k, []).append((ch_id_247, name_247))

    italian_live_with_event, italian_live_without_event, italian_live_channels = [], [], {}
    seen_live_keys, matched_247_debug_ids = set(), set()

    def register_live_channel(cid: str, cname: str, full_ev: str):
        entry = italian_live_channels.setdefault(cid, {"name": cname, "events": []})
        entry["name"] = cname
        if full_ev and full_ev.lower() != cname.lower() and full_ev not in entry["events"]:
            entry["events"].append(full_ev)

    def add_live_with_event(cid: str, cname: str, event_title: str):
        ch_logo = find_channel_logo(cname)
        ev_logo = get_event_logo(event_title, fallback_logo=ch_logo)
        label = sanitize_m3u_text(f"{event_title} ({cname} - ID {cid})")
        dedup_key = (cid, label.lower())
        if dedup_key not in seen_live_keys:
            seen_live_keys.add(dedup_key)
            italian_live_with_event.append((cid, label, ev_logo))

        norm_k = normalize_channel_key(cname)
        if norm_k:
            for id_247, name_247 in italian_247_by_norm_name.get(norm_k, []):
                if id_247 == cid:
                    continue
                label_247 = sanitize_m3u_text(f"{event_title} ({name_247} - ID {id_247})")
                dedup_247 = (id_247, label_247.lower())
                if dedup_247 not in seen_live_keys:
                    seen_live_keys.add(dedup_247)
                    italian_live_with_event.append((id_247, label_247, ev_logo))
                    matched_247_debug_ids.add((id_247, label_247))

    for ch_id, entries in live_events_raw.items():
        for info in entries:
            ch_name, ev_name = strip_raw_id(info["channel"]), strip_raw_id(info["event"])
            t_str, d_str = str(info.get("time") or "").strip(), str(info.get("date") or "").strip()
            is_it_ch = is_italian_channel(ch_name)
            is_it_ev = is_generic_stream_label(ch_name) and is_italian_event(ev_name)
            if not (is_it_ch or is_it_ev):
                continue
            if ev_name and not is_today_event(t_str or ev_name, d_str, now_rome):
                continue
            dt_rome = parse_event_datetime(t_str or ev_name, d_str, now_rome)
            rome_hhmm = format_rome_time(dt_rome, t_str)
            ev_no_leading_time = re.sub(r"^\d{1,2}:\d{2}\s*", "", ev_name).strip()
            full_ev = f"{rome_hhmm} {ev_no_leading_time}".strip() if (ev_no_leading_time and rome_hhmm) else ev_no_leading_time
            if is_it_ch and not is_generic_stream_label(ch_name):
                register_live_channel(ch_id, ch_name, full_ev)
            if full_ev and full_ev.lower() != ch_name.lower():
                add_live_with_event(ch_id, ch_name, full_ev)
            else:
                label = sanitize_m3u_text(f"{ch_name} (ID {ch_id})")
                dedup_key = (ch_id, label.lower())
                if dedup_key not in seen_live_keys:
                    seen_live_keys.add(dedup_key)
                    italian_live_without_event.append((ch_id, label, find_channel_logo(ch_name)))

    for ch_id, dom_entries in dom_live_italian.items():
        for info in dom_entries:
            ch_name, ev_name = strip_raw_id(info["channel"]), strip_raw_id(info["event"])
            if ev_name and not is_today_event(ev_name, "", now_rome):
                continue
            if info.get("is_named_channel", True):
                register_live_channel(ch_id, ch_name, ev_name)
            if ev_name and ev_name.lower() != ch_name.lower():
                add_live_with_event(ch_id, ch_name, ev_name)
            else:
                label = sanitize_m3u_text(f"{ch_name} (ID {ch_id})")
                dedup_key = (ch_id, label.lower())
                if dedup_key not in seen_live_keys:
                    seen_live_keys.add(dedup_key)
                    italian_live_without_event.append((ch_id, label, find_channel_logo(ch_name)))

    italian_live_entries = italian_live_with_event if italian_live_with_event else italian_live_without_event
    italian_static = {cid: {"base_name": name, "suffix": "", "is_temp": False} for cid, name in italian_247_only.items()}
    temp_no_event_counter = {}

    for ch_id in sorted(italian_live_channels.keys(), key=lambda x: int(x) if x.isdigit() else 999999):
        if ch_id in italian_static:
            continue
        info = italian_live_channels[ch_id]
        own_name, evs = info["name"], info["events"]
        if evs:
            ev_summary = " / ".join(evs[:2]) + (f" (+{len(evs) - 2})" if len(evs) > 2 else "")
            italian_static[ch_id] = {"base_name": own_name, "suffix": f"[LIVE: {ev_summary}]", "is_temp": True}
        else:
            key_low = own_name.lower()
            temp_no_event_counter[key_low] = temp_no_event_counter.get(key_low, 0) + 1
            italian_static[ch_id] = {"base_name": own_name, "suffix": f"[LIVE #{temp_no_event_counter[key_low]}]", "is_temp": True}

    lines = ["#EXTM3U"]
    base = EMBED_DOMAIN.rstrip("/")
    main_variant_label, main_variant_folder = PLAYER_VARIANTS[0]

    for ch_id, label, ev_logo in sorted(italian_live_entries, key=lambda x: x[1].lower()):
        base_label = label if label.upper().startswith("[IT]") else f"[IT] {label}"
        full_name = sanitize_m3u_text(f"{base_label} [{main_variant_label}]")
        lines.append(f'#EXTINF:-1 tvg-id="dlhd-live-{ch_id}" tvg-name="{full_name}" tvg-logo="{ev_logo}" group-title="Eventi Live IT",{full_name}')
        lines.append(f"{base}/{main_variant_folder}/stream-{ch_id}.php")

    for ch_id, item in sorted(italian_static.items(), key=lambda x: (x[1]["base_name"].lower(), int(x[0]) if x[0].isdigit() else 999999)):
        raw_bname, suffix = item["base_name"], item["suffix"]
        base_name = raw_bname if raw_bname.upper().startswith("[IT]") else f"[IT] {raw_bname}"
        ch_logo = find_channel_logo(raw_bname)
        for p_label, folder in PLAYER_VARIANTS:
            full_name = sanitize_m3u_text(f"{base_name} (ID {ch_id}) - {p_label} {suffix}" if suffix else f"{base_name} (ID {ch_id}) - {p_label}")
            lines.append(f'#EXTINF:-1 tvg-id="dlhd-{ch_id}-{p_label.lower()}" tvg-name="{full_name}" tvg-logo="{ch_logo}" group-title="Italia",{full_name}')
            lines.append(f"{base}/{folder}/stream-{ch_id}.php")

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")

    with open(DEBUG_FILE, "w", encoding="utf-8") as f:
        f.write(f"ORA SCANSIONE (IT): {now_rome.strftime('%Y-%m-%d %H:%M')} (Filtro: tutta la giornata)\n")
        f.write(f"MIRROR USATO: {used_mirror}\n")
        f.write(f"CANALI LIVE RILEVATI: {len(live_events_raw)}\n")
        f.write(
            f"EVENTI LIVE ITALIANI: {len(italian_live_entries)}"
            f" (con titolo: {len(italian_live_with_event)}, di cui extra da 24/7: {len(matched_247_debug_ids)},"
            f" solo canale: {len(italian_live_without_event)})\n"
        )
        for cid, lbl, ev_logo in italian_live_entries:
            extra_tag = " [EXTRA 24/7]" if (cid, lbl) in matched_247_debug_ids else ""
            f.write(f"  - [ID {cid}] {lbl}{extra_tag} [LOGO: {ev_logo or 'NO'}]\n")
        f.write(f"CANALI 24/7 RILEVATI: {len(channels_247)} (Lista Italia: {len(italian_static)})\n")
        for cid, item in sorted(italian_static.items(), key=lambda x: (x[1]["base_name"].lower(), int(x[0]) if x[0].isdigit() else 999999)):
            tag = " [TEMP]" if item["is_temp"] else ""
            f.write(f"  * [ID {cid}] {item['base_name']} {item['suffix']}".strip() + f"{tag}\n")
        if errors:
            f.write("\n--- ERRORI ---\n" + "\n".join(errors[:15]) + "\n")


if __name__ == "__main__":
    main()
