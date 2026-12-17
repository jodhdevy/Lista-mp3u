import html
import io
import json
import os
import re
import time
import traceback
import unicodedata
from urllib.parse import quote, urljoin
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo
import requests
from PIL import Image, ImageDraw, ImageFilter, ImageFont
from playwright.sync_api import sync_playwright

EMBED_DOMAIN = "https://dlstreams.pk"
SCRAPE_MIRRORS = [
    "https://dlstreams.pk",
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
SPORT_M3U_FILE = "sport.m3u"
VAVOO_LIVE_GROUP = "Vavoo Partite Live"
DEBUG_FILE = "debug_dlhd.txt"

# Se True, include anche i canali [TEMP] nella lista 24/7 Italia; se False, restano solo negli Eventi Live IT
INCLUDE_TEMP_IN_ITALIA_247 = False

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

TEAM_ALIASES = {
    "juve": "Juventus",
    "juventus": "Juventus",
    "juventus w": "Juventus Women",
    "inter": "Inter Milan",
    "inter milano": "Inter Milan",
    "inter milano w": "Inter Milan Women",
    "milan": "AC Milan",
    "ac milan": "AC Milan",
    "napoli": "Napoli",
    "ssc napoli": "Napoli",
    "roma": "AS Roma",
    "as roma": "AS Roma",
    "roma w": "AS Roma Women",
    "lazio": "Lazio",
    "atalanta": "Atalanta",
    "fiorentina": "Fiorentina",
    "bologna": "Bologna",
    "torino": "Torino",
    "genoa": "Genoa",
    "sampdoria": "Sampdoria",
    "udinese": "Udinese",
    "verona": "Hellas Verona",
    "hellas verona": "Hellas Verona",
    "cagliari": "Cagliari",
    "empoli": "Empoli",
    "monza": "AC Monza",
    "lecce": "US Lecce",
    "parma": "Parma",
    "como": "Como 1907",
    "venezia": "Venezia",
    "palermo": "Palermo",
    "bari": "Bari",
    "bayern monaco": "Bayern Munich",
    "bayern munich": "Bayern Munich",
    "borussia dortmund": "Borussia Dortmund",
    "bvb": "Borussia Dortmund",
    "stella rossa": "Crvena Zvezda",
    "crvena zvezda": "Crvena Zvezda",
    "barcellona": "Barcelona",
    "fc barcelona": "Barcelona",
    "real madrid": "Real Madrid",
    "siviglia": "Sevilla",
    "atletico madrid": "Atletico Madrid",
    "psg": "Paris Saint-Germain",
    "paris saint germain": "Paris Saint-Germain",
    "marsiglia": "Marseille",
    "lione": "Lyon",
    "nizza": "Nice",
    "monaco": "AS Monaco",
    "stoccarda": "Stuttgart",
    "francoforte": "Eintracht Frankfurt",
    "lipsia": "RB Leipzig",
    "sporting lisbona": "Sporting CP",
    "sporting cp": "Sporting CP",
    "benfica": "Benfica",
    "porto": "FC Porto",
    "ajax": "Ajax",
    "psv": "PSV Eindhoven",
    "feyenoord": "Feyenoord",
    "celtic": "Celtic",
    "rangers": "Rangers",
    "galatasaray": "Galatasaray",
    "fenerbahce": "Fenerbahce",
    "manchester city": "Manchester City",
    "manchester united": "Manchester United",
    "liverpool": "Liverpool",
    "arsenal": "Arsenal",
    "chelsea": "Chelsea",
    "tottenham": "Tottenham Hotspur",
    "brighton": "Brighton & Hove Albion",
    "newcastle": "Newcastle United",
    "aston villa": "Aston Villa",
    "west ham": "West Ham United",
    "aquila trento": "Dolomiti Energia Trento",
    "trento": "Dolomiti Energia Trento",
    "olimpia milano": "Olimpia Milano",
    "virtus bologna": "Virtus Bologna",
    "reyer venezia": "Reyer Venezia",
    "panathinaikos": "Panathinaikos BC",
    "olympiacos": "Olympiacos BC",
    "fenerbahce beko": "Fenerbahce Beko",
    "anadolu efes": "Anadolu Efes",
    "partizan": "Partizan Belgrade",
    "valencia basket": "Valencia Basket",
    "baskonia": "Saski Baskonia",
    "besiktas": "Besiktas JK",
    "los angeles lakers": "Los Angeles Lakers",
    "lakers": "Los Angeles Lakers",
    "boston celtics": "Boston Celtics",
    "golden state warriors": "Golden State Warriors",
    "conegliano": "Imoco Volley Conegliano",
    "imoco conegliano": "Imoco Volley Conegliano",
    "rzeszow": "Developres Rzeszow",
    "novara": "Igor Gorgonzola Novara",
    "perugia": "Sir Safety Perugia",
    "sir safety perugia": "Sir Safety Perugia",
    "trentino volley": "Trentino Volley",
    "lube civitanova": "Cucine Lube Civitanova",
    "piacenza": "Gas Sales Bluenergy Piacenza",
    "modena volley": "Modena Volley",
    "eczacibasi": "Eczacibasi Dynavit",
    "scandicci": "Savino Del Bene Scandicci",
}

COMPETITION_THEMES = {
    "euroleague": {
        "title": "EuroLeague",
        "season": "2026-2027",
        "top_color": (255, 110, 0),
        "bottom_color": (160, 12, 22),
        "badge_color": (210, 165, 55),
        "badge_text": "LIVE",
        "sport": "Basketball",
    },
    "eurolega": {
        "title": "EuroLeague",
        "season": "2026-2027",
        "top_color": (255, 110, 0),
        "bottom_color": (160, 12, 22),
        "badge_color": (210, 165, 55),
        "badge_text": "LIVE",
        "sport": "Basketball",
    },
    "eurocup": {
        "title": "BKT EuroCup",
        "season": "2026-2027",
        "top_color": (0, 130, 230),
        "bottom_color": (10, 24, 130),
        "badge_color": (240, 130, 0),
        "badge_text": "LIVE",
        "sport": "Basketball",
    },
    "copa del rey": {
        "title": "Copa del Rey",
        "season": "2026-2027",
        "top_color": (185, 22, 30),
        "bottom_color": (22, 26, 58),
        "badge_color": (235, 145, 0),
        "badge_text": "DIRETTA",
        "sport": "Soccer",
    },
    "coppa italia": {
        "title": "Coppa Italia",
        "season": "2026-2027",
        "top_color": (0, 110, 195),
        "bottom_color": (10, 32, 75),
        "badge_color": (235, 145, 0),
        "badge_text": "DIRETTA",
        "sport": "Soccer",
    },
    "conference league": {
        "title": "Conference League",
        "season": "2026-2027",
        "top_color": (0, 165, 80),
        "bottom_color": (10, 45, 28),
        "badge_color": (0, 200, 100),
        "badge_text": "LIVE",
        "sport": "Soccer",
    },
    "serie a": {
        "title": "SERIE A",
        "season": "2026-2027",
        "top_color": (0, 120, 215),
        "bottom_color": (10, 35, 95),
        "badge_color": (235, 165, 0),
        "badge_text": "DIRETTA",
        "sport": "Soccer",
    },
    "europa league": {
        "title": "Europa League",
        "season": "2026-2027",
        "top_color": (235, 95, 0),
        "bottom_color": (24, 24, 28),
        "badge_color": (220, 40, 40),
        "badge_text": "LIVE",
        "sport": "Soccer",
    },
    "nba": {
        "title": "NBA",
        "season": "2026-2027",
        "top_color": (29, 66, 138),
        "bottom_color": (175, 16, 40),
        "badge_color": (210, 165, 55),
        "badge_text": "LIVE",
        "sport": "Basketball",
    },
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
    "gen": 1, "gennaio": 1, "febbraio": 2, "marzo": 3, "aprile": 4,
    "maggio": 5, "giugno": 6, "luglio": 7, "agosto": 8,
    "settembre": 9, "ott": 10, "ottobre": 10, "novembre": 11, "dic": 12, "dicembre": 12,
}

_BADGE_CACHE: dict[str, str] = {}


def _decode_html(text: str) -> str:
    txt = str(text or "")
    for _ in range(2):
        unescaped = html.unescape(txt)
        if unescaped == txt:
            break
        txt = unescaped
    return txt


def _strip_emoji_and_accents(text: str) -> str:
    txt = _decode_html(text)
    txt = re.sub(r"[\U0001F1E6-\U0001F1FF\U0001F300-\U0001FAFF\u2600-\u27BF]+", " ", txt)
    txt = unicodedata.normalize("NFKD", txt).encode("ascii", "ignore").decode("ascii")
    return txt


def detect_theme_and_sport(event_title: str, channel_name: str = "") -> dict:
    raw = _decode_html(f"{event_title} {channel_name}")
    low = raw.lower()

    if "🏐" in raw or any(w in low for w in ("volley", "pallavolo", "superlega", "eczacibasi", "scandicci", "imoco", "conegliano", "novara", "lube", "trentino volley")):
        title = "VOLLEY CHAMPIONS LEAGUE" if "champions" in low else "VOLLEY LIVE"
        return {
            "title": title,
            "season": "2026-2027",
            "top_color": (0, 145, 165),
            "bottom_color": (8, 42, 88),
            "badge_color": (255, 105, 30),
            "badge_text": "DIRETTA",
            "sport": "Volleyball",
        }

    if "🏀" in raw or any(w in low for w in ("basket", "lba", "eurolega", "euroleague", "eurocup", "fiba", "nba")):
        for key in ("euroleague", "eurolega", "eurocup", "nba"):
            if key in low:
                return COMPETITION_THEMES[key]
        return {
            "title": "BASKET LIVE",
            "season": "2026-2027",
            "top_color": (235, 95, 10),
            "bottom_color": (130, 20, 25),
            "badge_color": (210, 165, 55),
            "badge_text": "LIVE",
            "sport": "Basketball",
        }

    if "🏒" in raw or any(w in low for w in ("hockey", "nhl", "ice hockey")):
        return {
            "title": "HOCKEY LIVE",
            "season": "2026-2027",
            "top_color": (30, 80, 140),
            "bottom_color": (10, 22, 48),
            "badge_color": (220, 50, 50),
            "badge_text": "LIVE",
            "sport": "Ice Hockey",
        }

    if any(w in raw for w in ("🥌", "⛷️", "🏂", "🏃", "🚴", "🎱", "🎾", "🏎️", "🏍️", "⛳")) or any(
        w in low for w in ("snowboard", "downhill", "slalom", "cross country", "cyclocross", "snooker", "tennis", "golf", "formula 1", "motogp")
    ):
        return {
            "title": "LIVE SPORT",
            "season": "2026-2027",
            "top_color": (28, 72, 132),
            "bottom_color": (12, 24, 48),
            "badge_color": (235, 145, 0),
            "badge_text": "DIRETTA",
            "sport": "MultiSport",
        }

    for key, theme in COMPETITION_THEMES.items():
        if key in low:
            return theme

    return {
        "title": "LIVE SPORT",
        "season": "2026-2027",
        "top_color": (22, 65, 140),
        "bottom_color": (12, 18, 38),
        "badge_color": (235, 145, 0),
        "badge_text": "DIRETTA",
        "sport": "Soccer",
    }


def _draw_picon_field(overlay: Image.Image, sport: str):
    w, h = overlay.size
    d = ImageDraw.Draw(overlay)
    pad = 38
    line_col = (255, 255, 255, 50)
    line_soft = (255, 255, 255, 30)

    sp = sport.lower()
    if sp == "basketball":
        d.rectangle([pad, pad, w - pad, h - pad], outline=line_col, width=5)
        d.line([(w // 2, pad), (w // 2, h - pad)], fill=line_col, width=5)
        d.ellipse([w // 2 - 116, h // 2 - 116, w // 2 + 116, h // 2 + 116], outline=line_col, width=5)
        d.rectangle([pad, h // 2 - 112, pad + 180, h // 2 + 112], outline=line_soft, width=4)
        d.rectangle([w - pad - 180, h // 2 - 112, w - pad, h // 2 + 112], outline=line_soft, width=4)
        d.arc([pad - 210, pad + 15, pad + 360, h - pad - 15], start=280, end=80, fill=line_col, width=5)
        d.arc([w - pad - 360, pad + 15, w - pad + 210, h - pad - 15], start=100, end=260, fill=line_col, width=5)
    elif sp == "volleyball":
        net_top, net_bot = int(h * 0.28), int(h * 0.72)
        for x in range(0, w + 1, 48):
            d.line([(x, net_top), (x, net_bot)], fill=(255, 255, 255, 26), width=2)
        for y in range(net_top, net_bot + 1, 42):
            d.line([(0, y), (w, y)], fill=(255, 255, 255, 28), width=2)
        d.line([(0, net_top), (w, net_top)], fill=(255, 255, 255, 70), width=8)
        d.line([(0, net_bot), (w, net_bot)], fill=(255, 255, 255, 45), width=6)
        d.line([(int(w * 0.12), 0), (int(w * 0.34), h)], fill=(255, 255, 255, 16), width=52)
        d.line([(int(w * 0.68), 0), (int(w * 0.90), h)], fill=(255, 255, 255, 12), width=42)
    elif sp == "ice hockey":
        d.rounded_rectangle([pad, pad, w - pad, h - pad], radius=120, outline=line_col, width=6)
        d.line([(w // 2, pad), (w // 2, h - pad)], fill=(220, 60, 60, 75), width=8)
        d.line([(int(w * 0.32), pad), (int(w * 0.32), h - pad)], fill=(80, 155, 255, 65), width=7)
        d.line([(int(w * 0.68), pad), (int(w * 0.68), h - pad)], fill=(80, 155, 255, 65), width=7)
        d.ellipse([w // 2 - 105, h // 2 - 105, w // 2 + 105, h // 2 + 105], outline=(80, 155, 255, 70), width=6)
    elif sp == "multisport":
        d.rounded_rectangle([pad, pad, w - pad, h - pad], radius=60, outline=line_soft, width=4)
        d.line([(w // 2, pad + 24), (w // 2, h - pad - 24)], fill=line_soft, width=3)
    else:
        for i in range(0, 6, 2):
            x0 = int(w * (i / 6.0))
            x1 = int(w * ((i + 1) / 6.0))
            d.rectangle([x0, 0, x1, h], fill=(255, 255, 255, 12))
        d.rectangle([pad, pad, w - pad, h - pad], outline=line_col, width=5)
        d.line([(w // 2, pad), (w // 2, h - pad)], fill=line_col, width=5)
        d.ellipse([w // 2 - 116, h // 2 - 116, w // 2 + 116, h // 2 + 116], outline=line_col, width=5)
        d.rectangle([pad, h // 2 - 165, pad + 172, h // 2 + 165], outline=line_soft, width=4)
        d.rectangle([w - pad - 172, h // 2 - 165, w - pad, h // 2 + 165], outline=line_soft, width=4)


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


def extract_teams_and_time(event_title: str) -> tuple[str, str, str] | None:
    txt = _strip_emoji_and_accents(event_title)
    m_tm = re.search(r"\b(\d{1,2}[:.]\d{2})\b", txt)
    time_str = m_tm.group(1).replace(".", ":") if m_tm else ""

    clean_ev = re.sub(r"^\d{1,2}[:.]\d{2}\s+", "", txt)
    clean_ev = re.sub(r"\s*\([^)]*\)\s*$", "", clean_ev).strip()
    if ":" in clean_ev:
        after_colon = clean_ev.split(":")[-1].strip()
        if re.search(r"\b(?:vs\.?|v|x|@)\b|\s+[-–]\s+", after_colon, re.I):
            clean_ev = after_colon

    parts = re.split(r"\s+(?:vs\.?|v|x|@)\s+|\s+[-–]\s+", clean_ev, maxsplit=1, flags=re.I)
    if len(parts) != 2:
        return None

    team_a = clean_team_name(parts[0])
    team_b = clean_team_name(parts[1])
    if len(team_a) < 2 or len(team_b) < 2:
        return None
    return team_a, team_b, time_str


def _build_team_query_variants(team_name: str) -> list[str]:
    base = re.sub(r"\s+", " ", _decode_html(team_name).strip())
    low = base.lower()
    variants = []

    def _add(v: str):
        vv = re.sub(r"\s+", " ", (_decode_html(v) or "").strip())
        if len(vv) >= 2 and vv.lower() not in {x.lower() for x in variants}:
            variants.append(vv)

    if low in TEAM_ALIASES:
        _add(TEAM_ALIASES[low])
    _add(base)

    stripped = re.sub(
        r"\b(?:citta|city|united|club|sporting|basket|volley|calcio|atene|belgrado|lisbona|monaco|milano|roma|torino|venezia)\b",
        " ",
        base,
        flags=re.I,
    )
    _add(stripped)

    words = [w for w in re.sub(r"[^A-Za-z0-9 ]", " ", base).split() if len(w) >= 3]
    if len(words) >= 2:
        _add(words[0])
        _add(" ".join(words[:2]))

    return variants[:3]


def _search_sportsdb_once(query_name: str, preferred_sport: str = "", timeout: int = 8) -> str:
    url = f"https://www.thesportsdb.com/api/v1/json/123/searchteams.php?t={quote(query_name)}"
    for attempt in range(3):
        try:
            r = requests.get(url, headers=HTTP_HEADERS, timeout=timeout)
            if r.status_code in (429, 500, 502, 503, 504):
                time.sleep(0.4 * (attempt + 1))
                continue
            if r.status_code != 200:
                return ""
            data = r.json() or {}
            teams = data.get("teams") or []

            def _score_team(item: dict) -> tuple:
                sport = (item.get("strSport") or "").lower()
                gender = (item.get("strGender") or "").lower()
                country = (item.get("strCountry") or "").lower()
                name = (item.get("strTeam") or "").lower()
                is_pref_sport = 1 if (preferred_sport and sport == preferred_sport.lower()) else 0
                is_male = 1 if gender == "male" else 0
                is_italy = 1 if country == "italy" else 0
                exact_match = 1 if name == query_name.lower() else 0
                return (is_pref_sport, is_male, is_italy, exact_match)

            valid = [
                item for item in teams
                if (item.get("strBadge") or item.get("strTeamBadge") or "").strip().startswith("http")
            ]
            if valid:
                valid.sort(key=_score_team, reverse=True)
                return (valid[0].get("strBadge") or valid[0].get("strTeamBadge") or "").strip()
            return ""
        except Exception:
            if attempt < 2:
                time.sleep(0.4 * (attempt + 1))
    return ""


def fetch_team_badge_url(team_name: str, preferred_sport: str = "Soccer", timeout: int = 8) -> str:
    key = f"{preferred_sport.lower()}::{team_name.lower().strip()}"
    if not team_name.strip():
        return ""
    if key in _BADGE_CACHE:
        return _BADGE_CACHE[key]

    variants = _build_team_query_variants(team_name)
    sport_filter = "" if preferred_sport.lower() == "multisport" else preferred_sport

    for idx, q_name in enumerate(variants[:2]):
        badge = _search_sportsdb_once(q_name, preferred_sport=sport_filter, timeout=timeout)
        if badge:
            _BADGE_CACHE[key] = badge
            return badge
        if idx == 0 and len(variants) > 1:
            time.sleep(0.35)

    fallback_queries = variants[2:] if len(variants) > 2 else variants[:1]
    for q_name in fallback_queries:
        badge = _search_sportsdb_once(q_name, preferred_sport="", timeout=timeout)
        if badge:
            _BADGE_CACHE[key] = badge
            return badge

    _BADGE_CACHE[key] = ""
    return ""


def _slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", _strip_emoji_and_accents(name).lower()).strip("_")


def _download_badge_image(url: str, size: int = 460) -> Image.Image | None:
    if not url:
        return None
    for attempt in range(3):
        try:
            r = requests.get(url, headers=HTTP_HEADERS, timeout=10)
            if r.status_code in (429, 500, 502, 503, 504):
                time.sleep(0.4 * (attempt + 1))
                continue
            if r.status_code != 200 or not r.content:
                return None
            img = Image.open(io.BytesIO(r.content)).convert("RGBA")
            bbox = img.getbbox()
            if bbox:
                img = img.crop(bbox)
            img.thumbnail((size, size), Image.Resampling.LANCZOS)
            return img
        except Exception:
            if attempt < 2:
                time.sleep(0.4 * (attempt + 1))
    return None


def _load_font(size: int, bold: bool = True):
    font_paths = []
    if bold:
        font_paths += [
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
        ]
    else:
        font_paths += [
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
        ]
    for path in font_paths:
        if os.path.exists(path):
            try:
                return ImageFont.truetype(path, size)
            except Exception:
                pass
    return ImageFont.load_default()


def _make_monogram_badge(team_name: str, color: tuple[int, int, int], size: int = 380) -> Image.Image:
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    pad = 16
    d.ellipse(
        [pad, pad, size - pad, size - pad],
        fill=(color[0], color[1], color[2], 235),
        outline=(255, 255, 255, 240),
        width=14,
    )
    d.ellipse([pad + 22, pad + 22, size - pad - 22, size - pad - 22], outline=(255, 255, 255, 90), width=4)

    words = [w for w in re.sub(r"[^A-Za-z0-9 ]", " ", _strip_emoji_and_accents(team_name)).split() if w]
    if len(words) >= 2:
        initials = (words[0][0] + words[1][0]).upper()
    elif words:
        initials = words[0][:3].upper()
    else:
        initials = "SP"

    font = _load_font(int(size * (0.36 if len(initials) <= 2 else 0.28)), bold=True)
    bb = d.textbbox((0, 0), initials, font=font)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    d.text(((size - tw) // 2 - bb[0], (size - th) // 2 - bb[1] - 4), initials, fill=(255, 255, 255, 255), font=font)
    return img


def _paste_with_shadow(
    canvas: Image.Image,
    img: Image.Image,
    pos: tuple[int, int],
    blur: int = 12,
    offset: tuple[int, int] = (0, 8),
    alpha: int = 135,
):
    x, y = pos
    ox, oy = offset
    shadow = Image.new("RGBA", img.size, (0, 0, 0, 0))
    shadow_alpha = img.split()[3].point(lambda a: int(a * (alpha / 255.0)))
    shadow.putalpha(shadow_alpha)
    shadow = shadow.filter(ImageFilter.GaussianBlur(blur))
    canvas.alpha_composite(shadow, (x + ox, y + oy))
    canvas.alpha_composite(img, (x, y))


def _draw_radial_glow(
    canvas: Image.Image,
    center: tuple[int, int],
    radius: int,
    color: tuple[int, int, int],
    max_alpha: int = 75,
):
    cx, cy = center
    glow = Image.new("RGBA", (radius * 2, radius * 2), (0, 0, 0, 0))
    px = glow.load()
    r2 = float(radius * radius)
    for y in range(radius * 2):
        dy = y - radius
        for x in range(radius * 2):
            dx = x - radius
            d2 = dx * dx + dy * dy
            if d2 < r2:
                falloff = (1.0 - (d2 / r2)) ** 2.2
                a = int(max_alpha * falloff)
                if a > 0:
                    px[x, y] = (color[0], color[1], color[2], a)
    glow = glow.filter(ImageFilter.GaussianBlur(12))
    canvas.alpha_composite(glow, (cx - radius, cy - radius))


def _build_picon_image(
    img_a: Image.Image,
    img_b: Image.Image,
    time_str: str,
    theme: dict,
    out_path: str,
) -> bool:
    try:
        final_w, final_h = 660, 396
        w, h = final_w * 2, final_h * 2

        bg = Image.new("RGBA", (w, h), (13, 19, 33, 255))
        bg_draw = ImageDraw.Draw(bg)
        top_c = theme.get("top_color", (22, 65, 140))
        bot_c = theme.get("bottom_color", (12, 18, 38))

        for x in range(w):
            ratio = x / float(w - 1)
            r = int(13 * (1 - ratio) + 24 * ratio)
            g = int(19 * (1 - ratio) + 34 * ratio)
            b = int(33 * (1 - ratio) + 56 * ratio)
            bg_draw.line([(x, 0), (x, h)], fill=(r, g, b, 255))

        side_tint = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        st_draw = ImageDraw.Draw(side_tint)
        st_draw.ellipse([-160, -120, int(w * 0.55), h + 120], fill=(top_c[0], top_c[1], top_c[2], 55))
        st_draw.ellipse([int(w * 0.45), -120, w + 160, h + 120], fill=(bot_c[0], bot_c[1], bot_c[2], 65))
        side_tint = side_tint.filter(ImageFilter.GaussianBlur(36))
        bg.alpha_composite(side_tint)

        field_overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        _draw_picon_field(field_overlay, theme.get("sport", "Soccer"))
        field_subtle = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        fa = field_overlay.split()[3].point(lambda p: int(p * 0.45))
        field_subtle.paste(field_overlay, (0, 0))
        field_subtle.putalpha(fa)
        bg.alpha_composite(field_subtle)

        radius = 68
        mask = Image.new("L", (w, h), 0)
        ImageDraw.Draw(mask).rounded_rectangle([0, 0, w - 1, h - 1], radius=radius, fill=255)
        canvas = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        canvas.paste(bg, (0, 0), mask)

        xa_center, xb_center = int(w * 0.21), int(w * 0.79)
        y_center = h // 2 + 10
        _draw_radial_glow(canvas, (xa_center, y_center), 235, (235, 242, 255), max_alpha=72)
        _draw_radial_glow(canvas, (xb_center, y_center), 235, (235, 242, 255), max_alpha=72)

        slot_max = 350
        a_copy = img_a.copy()
        b_copy = img_b.copy()
        a_copy.thumbnail((slot_max, slot_max), Image.Resampling.LANCZOS)
        b_copy.thumbnail((slot_max, slot_max), Image.Resampling.LANCZOS)

        ya = y_center - a_copy.height // 2
        xa = xa_center - a_copy.width // 2
        _paste_with_shadow(canvas, a_copy, (xa, ya), blur=16, offset=(0, 10), alpha=150)

        yb = y_center - b_copy.height // 2
        xb = xb_center - b_copy.width // 2
        _paste_with_shadow(canvas, b_copy, (xb, yb), blur=16, offset=(0, 10), alpha=150)

        txt_layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        draw = ImageDraw.Draw(txt_layer)
        f_badge = _load_font(52, bold=True)
        f_vs = _load_font(124, bold=True)
        f_time = _load_font(82, bold=True)

        badge_txt = theme.get("badge_text", "LIVE").upper()
        badge_col = theme.get("badge_color", (235, 145, 0))
        bb = draw.textbbox((0, 0), badge_txt, font=f_badge)
        bw, bh = bb[2] - bb[0], bb[3] - bb[1]
        pad_x, pad_y = 40, 16
        bx0 = (w - (bw + pad_x * 2)) // 2
        by0 = 76
        bx1 = bx0 + bw + pad_x * 2
        by1 = by0 + bh + pad_y * 2
        draw.rounded_rectangle([bx0, by0, bx1, by1], radius=28, fill=(badge_col[0], badge_col[1], badge_col[2], 245))
        draw.text((bx0 + pad_x - bb[0], by0 + pad_y - bb[1]), badge_txt, fill=(255, 255, 255, 255), font=f_badge)

        vs_txt = "VS"
        vb = draw.textbbox((0, 0), vs_txt, font=f_vs)
        vw, vh = vb[2] - vb[0], vb[3] - vb[1]
        vx = (w - vw) // 2 - vb[0]
        vy = (h - vh) // 2 - vb[1] + 6
        draw.text((vx + 3, vy + 6), vs_txt, fill=(0, 0, 0, 150), font=f_vs)
        draw.text((vx, vy), vs_txt, fill=(248, 250, 252, 255), font=f_vs)

        time_txt = time_str.strip() if time_str else "LIVE"
        tb = draw.textbbox((0, 0), time_txt, font=f_time)
        tw, th = tb[2] - tb[0], tb[3] - tb[1]
        tx = (w - tw) // 2 - tb[0]
        ty = h - th - 78 - tb[1]
        draw.text((tx + 3, ty + 6), time_txt, fill=(0, 0, 0, 150), font=f_time)
        draw.text((tx, ty), time_txt, fill=(255, 255, 255, 255), font=f_time)

        canvas.alpha_composite(txt_layer)

        border_layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        ImageDraw.Draw(border_layer).rounded_rectangle(
            [3, 3, w - 4, h - 4],
            radius=radius - 2,
            outline=(255, 255, 255, 55),
            width=3,
        )
        canvas.alpha_composite(border_layer)

        final_img = canvas.resize((final_w, final_h), Image.Resampling.LANCZOS)
        os.makedirs(LOGOS_DIR, exist_ok=True)
        final_img.save(out_path, "PNG", optimize=True)
        return True
    except Exception:
        return False


def get_event_logo(event_title: str, channel_name: str = "", fallback_logo: str = "") -> str:
    theme = detect_theme_and_sport(event_title, channel_name)
    parsed = extract_teams_and_time(event_title)
    if not parsed:
        return fallback_logo

    team_a, team_b, time_str = parsed
    filename = f"picon_{_slug(theme['sport'])}_{_slug(team_a)}_vs_{_slug(team_b)}.png"
    local_path = os.path.join(LOGOS_DIR, filename)
    public_url = f"{REPO_RAW_BASE}/{filename}"

    if os.path.exists(local_path):
        return public_url

    badge_a = fetch_team_badge_url(team_a, preferred_sport=theme["sport"])
    badge_b = fetch_team_badge_url(team_b, preferred_sport=theme["sport"])

    img_a = _download_badge_image(badge_a, size=460) if badge_a else None
    img_b = _download_badge_image(badge_b, size=460) if badge_b else None

    if img_a is None:
        img_a = _make_monogram_badge(team_a, theme["top_color"], size=360)
    if img_b is None:
        img_b = _make_monogram_badge(team_b, theme["bottom_color"], size=360)

    if _build_picon_image(img_a, img_b, time_str, theme, local_path):
        return public_url

    return fallback_logo


def load_sport_m3u_live_entries(m3u_path: str = SPORT_M3U_FILE) -> list[dict]:
    if not os.path.exists(m3u_path):
        return []
    entries = []
    cur_extinf = ""
    try:
        with open(m3u_path, "r", encoding="utf-8", errors="ignore") as f:
            for raw_line in f:
                line = raw_line.strip()
                if not line:
                    continue
                if line.startswith("#EXTINF:"):
                    cur_extinf = line
                elif not line.startswith("#") and cur_extinf:
                    if "intestazione_eventi.m3u8" not in line and line.startswith("http"):
                        m_name = re.search(r'tvg-name="([^"]*)"', cur_extinf)
                        m_logo = re.search(r'tvg-logo="([^"]*)"', cur_extinf)
                        title = _decode_html(m_name.group(1)) if m_name else _decode_html(cur_extinf.split(",")[-1].strip())
                        logo = m_logo.group(1) if m_logo else ""
                        entries.append({"name": title, "logo": logo, "url": line})
                    cur_extinf = ""
    except Exception:
        return []
    return entries


def strip_raw_id(val: str) -> str:
    txt = _decode_html(val)
    txt = re.sub(r"\(?\bID\s*:?\s*\d+\)?", "", txt, flags=re.I)
    txt = re.sub(r"^(?:LIVE\s*[•|\-:]?\s*|[▼▶►▾▸>v]\s+)+", "", txt, flags=re.I)
    txt = re.sub(r"\s*[▼▶►▾▸>v]$", "", txt)
    return re.sub(r"\s+", " ", txt).replace('"', "").replace(",", " ").strip()


def sanitize_m3u_text(val: str) -> str:
    return re.sub(r"\s+", " ", _decode_html(val)).replace('"', "").replace(",", " ").strip()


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


def parse_schedule_date(date_header: str, fallback_year: int | None = None) -> date | None:
    if not date_header:
        return None
    m_iso = re.search(r"\b(20\d{2})-(\d{1,2})-(\d{1,2})\b", date_header)
    if m_iso:
        try:
            return datetime(int(m_iso.group(1)), int(m_iso.group(2)), int(m_iso.group(3))).date()
        except ValueError:
            return None
    m_txt = re.search(r"\b(\d{1,2})(?:st|nd|rd|th)?\s+([A-Za-z]{3,12})\s+(20\d{2})\b", date_header, re.I)
    if m_txt:
        mon = MONTH_MAP.get(m_txt.group(2).lower())
        if mon:
            try:
                return datetime(int(m_txt.group(3)), mon, int(m_txt.group(1))).date()
            except ValueError:
                return None
    m_mdy = re.search(r"\b([A-Za-z]{3,12})\s+(\d{1,2})(?:st|nd|rd|th)?,?\s+(20\d{2})\b", date_header, re.I)
    if m_mdy:
        mon = MONTH_MAP.get(m_mdy.group(1).lower())
        if mon:
            try:
                return datetime(int(m_mdy.group(3)), mon, int(m_mdy.group(2))).date()
            except ValueError:
                return None
    if fallback_year:
        m_dm = re.search(r"\b(\d{1,2})\s+([A-Za-z]{3,12})\b", date_header, re.I)
        if m_dm:
            mon = MONTH_MAP.get(m_dm.group(2).lower())
            if mon:
                try:
                    return datetime(fallback_year, mon, int(m_dm.group(1))).date()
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
    parsed_date = parse_schedule_date(date_header, fallback_year=now_rome.year)
    if parsed_date is not None:
        return datetime(parsed_date.year, parsed_date.month, parsed_date.day, hour, minute, tzinfo=tz).astimezone(ROME_TZ)
    return None


def format_rome_time(dt_rome: datetime, fallback_time: str) -> str:
    if dt_rome is not None:
        return dt_rome.strftime("%H:%M")
    m = re.search(r"\b(\d{1,2}:\d{2})\b", fallback_time or "")
    return m.group(1) if m else ""


def is_today_event(time_str: str, date_header: str, now_rome: datetime) -> tuple[bool, str]:
    parsed_date = parse_schedule_date(date_header, fallback_year=now_rome.year)
    dt_rome = parse_event_datetime(time_str, date_header, now_rome)
    today_rome = now_rome.date()

    if dt_rome is not None:
        ev_date = dt_rome.date()
        is_today = (
            ev_date == today_rome
            or (ev_date == (today_rome + timedelta(days=1)) and dt_rome.hour < 3)
            or (now_rome.hour < 3 and ev_date == (today_rome - timedelta(days=1)) and dt_rome.hour >= 21)
        )
        return is_today, ev_date.strftime("%Y-%m-%d")

    if parsed_date is not None:
        return (parsed_date == today_rome), parsed_date.strftime("%Y-%m-%d")

    return True, f"{today_rome.isoformat()} (senza data esplicita)"


def is_italian_channel(name: str) -> bool:
    low = _decode_html(name).lower()
    tokens = set(re.split(r"[\s\-_\[\]\(\)|:,/]+", low))
    has_it = bool({"italy", "italia", "italian", "italiano", "it", "ita"} & tokens) or "🇮🇹" in low
    if tokens & FOREIGN_MARKERS and not has_it:
        return False
    if has_it:
        return True
    return any(re.search(r"\b" + re.escape(brand) + r"\b", low) for brand in ITALIAN_DOMESTIC)


def is_italian_event(event_title: str) -> bool:
    decoded = _decode_html(event_title)
    low = f" {decoded.lower()} "
    if re.search(r"\b(italy|italia|italian|italiano|ita)\b", low) or "🇮🇹" in decoded:
        return True
    if re.search(r"[\[\(\|\-:]\s*it\s*[\]\)\|\-:]?|\bit\s*$", decoded.strip(), re.I):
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
                    entry_tuple = (c_name or f"Channel {c_id}", ev_clean, event_time, local_date)
                    bucket = live_found.setdefault(c_id, [])
                    if not any(
                        x["channel"] == entry_tuple[0]
                        and x["event"] == entry_tuple[1]
                        and x["time"] == entry_tuple[2]
                        and x["date"] == entry_tuple[3]
                        for x in bucket
                    ):
                        bucket.append({
                            "channel": entry_tuple[0],
                            "event": entry_tuple[1],
                            "time": entry_tuple[2],
                            "date": entry_tuple[3],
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
    skipped_other_day = []
    seen_skipped_keys = set()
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
                items = page.evaluate(r"""() => {
                    const out = [];
                    const timeRe = /\b\d{1,2}:\d{2}\b/;
                    const pureTimeRe = /^\d{1,2}:\d{2}$/;
                    const catRe = /^(?:all\s+.*events|soccer|football|basketball|tennis|cricket|motorsport|baseball|hockey|boxing|mma|rugby|golf|schedule|24\/7)$/i;
                    const dateRe = /\b(?:20\d{2}-\d{1,2}-\d{1,2}|\d{1,2}(?:st|nd|rd|th)?\s+[A-Za-z]{3,12}(?:\s+20\d{2})?|[A-Za-z]{3,12}\s+\d{1,2}(?:st|nd|rd|th)?,?\s+20\d{2})\b/i;

                    function hasStreamUrl(el) {
                        if (!el) return false;
                        const selfHref = (el.getAttribute && el.getAttribute('href')) || '';
                        if (/stream-\d+\.php|watch\.php|\/(?:stream|watch|cast|plus|player)\/\d+/i.test(selfHref)) return true;
                        return Boolean(el.querySelector && el.querySelector('a[href*="stream-"], a[href*="watch.php"], a[href*="/stream/"], a[href*="/watch/"], a[href*="/cast/"], a[href*="/plus/"]'));
                    }

                    function findSectionDate(el) {
                        const attrD = el.getAttribute('data-date') || el.getAttribute('data-day') || '';
                        if (attrD && dateRe.test(attrD)) return attrD.trim();
                        const wrapD = el.closest('[data-date], [data-day]');
                        if (wrapD) {
                            const wVal = wrapD.getAttribute('data-date') || wrapD.getAttribute('data-day') || '';
                            if (wVal && dateRe.test(wVal)) return wVal.trim();
                        }
                        let node = el;
                        for (let i = 0; i < 8 && node; i++) {
                            let prev = node.previousElementSibling, steps = 0;
                            while (prev && steps < 6) {
                                if (!hasStreamUrl(prev)) {
                                    const t = (prev.textContent || '').trim().replace(/\s+/g, ' ');
                                    if (t.length <= 120 && dateRe.test(t) && !timeRe.test(t)) return t;
                                }
                                prev = prev.previousElementSibling;
                                steps++;
                            }
                            node = node.parentElement;
                        }
                        const bodyTxt = (document.body && document.body.innerText) || '';
                        const m = bodyTxt.match(/(?:schedule|updated|date)[^\n]{0,40}(\d{1,2}(?:st|nd|rd|th)?\s+[A-Za-z]{3,12}\s+20\d{2}|20\d{2}-\d{1,2}-\d{1,2})/i);
                        return m ? m[1] : '';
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
                        out.push({ href, onclick, dataId, text, eventTitle: findEventTitle(el), sectionDate: findSectionDate(el) });
                    });
                    return out;
                }""")

                for item in items:
                    ch_id = item["dataId"].strip() if str(item["dataId"]).strip().isdigit() else extract_id_from_url(f"{item['href']} {item['onclick']}")
                    name = strip_raw_id(item["text"])
                    ev_title = strip_raw_id(item.get("eventTitle") or "")
                    sec_date = str(item.get("sectionDate") or "").strip()
                    if not ch_id.isdigit() or not name or len(name) < 2:
                        continue
                    is_it_ch = is_italian_channel(name) and not is_generic_stream_label(name)
                    is_it_ev = is_generic_stream_label(name) and bool(ev_title) and is_italian_event(ev_title)
                    if is_it_ch or is_it_ev:
                        dom_live_italian.setdefault(ch_id, []).append({
                            "channel": name,
                            "event": ev_title,
                            "date": sec_date,
                            "is_named_channel": is_it_ch,
                        })

            def collect_dom_247():
                items = page.evaluate(r"""() => {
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

    italian_live_with_event, italian_live_without_event, italian_live_channels = [], [], {}
    seen_live_keys = set()

    def record_skipped(cid: str, ev_name: str, ch_name: str, ev_date_label: str):
        sk_line = f"[ID {cid}] {ev_name} ({ch_name}) -> Data: {ev_date_label}"
        if sk_line not in seen_skipped_keys:
            seen_skipped_keys.add(sk_line)
            skipped_other_day.append(sk_line)

    def register_live_channel(cid: str, cname: str, full_ev: str):
        entry = italian_live_channels.setdefault(cid, {"name": cname, "events": []})
        entry["name"] = cname
        if full_ev and full_ev.lower() != cname.lower() and full_ev not in entry["events"]:
            entry["events"].append(full_ev)

    def add_live_with_event(cid: str, cname: str, event_title: str, ev_date_label: str):
        ch_logo = find_channel_logo(cname)
        ev_logo = get_event_logo(event_title, channel_name=cname, fallback_logo=ch_logo)
        label = sanitize_m3u_text(f"{event_title} ({cname} - ID {cid})")
        dedup_key = (cid, label.lower())
        if dedup_key not in seen_live_keys:
            seen_live_keys.add(dedup_key)
            italian_live_with_event.append((cid, label, ev_logo, ev_date_label))

    for ch_id, entries in live_events_raw.items():
        for info in entries:
            ch_name, ev_name = strip_raw_id(info["channel"]), strip_raw_id(info["event"])
            t_str, d_str = str(info.get("time") or "").strip(), str(info.get("date") or "").strip()
            is_it_ch = is_italian_channel(ch_name)
            is_it_ev = is_generic_stream_label(ch_name) and is_italian_event(ev_name)
            if not (is_it_ch or is_it_ev):
                continue
            ok_today, ev_date_label = is_today_event(t_str or ev_name, d_str, now_rome)
            if not ok_today:
                record_skipped(ch_id, ev_name, ch_name, ev_date_label)
                continue
            dt_rome = parse_event_datetime(t_str or ev_name, d_str, now_rome)
            rome_hhmm = format_rome_time(dt_rome, t_str)
            ev_no_leading_time = re.sub(r"^\d{1,2}:\d{2}\s*", "", ev_name).strip()
            full_ev = f"{rome_hhmm} {ev_no_leading_time}".strip() if (ev_no_leading_time and rome_hhmm) else ev_no_leading_time
            if is_it_ch and not is_generic_stream_label(ch_name):
                register_live_channel(ch_id, ch_name, full_ev)
            if full_ev and full_ev.lower() != ch_name.lower():
                add_live_with_event(ch_id, ch_name, full_ev, ev_date_label)
            else:
                label = sanitize_m3u_text(f"{ch_name} (ID {ch_id})")
                dedup_key = (ch_id, label.lower())
                if dedup_key not in seen_live_keys:
                    seen_live_keys.add(dedup_key)
                    italian_live_without_event.append((ch_id, label, find_channel_logo(ch_name), ev_date_label))

    for ch_id, dom_entries in dom_live_italian.items():
        for info in dom_entries:
            ch_name, ev_name = strip_raw_id(info["channel"]), strip_raw_id(info["event"])
            d_str = str(info.get("date") or "").strip()
            ok_today, ev_date_label = is_today_event(ev_name, d_str, now_rome)
            if not ok_today:
                record_skipped(ch_id, ev_name, ch_name, ev_date_label)
                continue
            if info.get("is_named_channel", True):
                register_live_channel(ch_id, ch_name, ev_name)
            if ev_name and ev_name.lower() != ch_name.lower():
                add_live_with_event(ch_id, ch_name, ev_name, ev_date_label)
            else:
                label = sanitize_m3u_text(f"{ch_name} (ID {ch_id})")
                dedup_key = (ch_id, label.lower())
                if dedup_key not in seen_live_keys:
                    seen_live_keys.add(dedup_key)
                    italian_live_without_event.append((ch_id, label, find_channel_logo(ch_name), ev_date_label))

    italian_live_entries = italian_live_with_event if italian_live_with_event else italian_live_without_event
    italian_static = {cid: {"base_name": name, "suffix": "", "is_temp": False} for cid, name in italian_247_only.items()}
    temp_live_only = {}
    temp_no_event_counter = {}

    for ch_id in sorted(italian_live_channels.keys(), key=lambda x: int(x) if x.isdigit() else 999999):
        if ch_id in italian_static:
            continue
        info = italian_live_channels[ch_id]
        own_name, evs = info["name"], info["events"]
        if evs:
            ev_summary = " / ".join(evs[:2]) + (f" (+{len(evs) - 2})" if len(evs) > 2 else "")
            entry = {"base_name": own_name, "suffix": f"[LIVE: {ev_summary}]", "is_temp": True}
        else:
            key_low = own_name.lower()
            temp_no_event_counter[key_low] = temp_no_event_counter.get(key_low, 0) + 1
            entry = {"base_name": own_name, "suffix": f"[LIVE #{temp_no_event_counter[key_low]}]", "is_temp": True}
        temp_live_only[ch_id] = entry
        if INCLUDE_TEMP_IN_ITALIA_247:
            italian_static[ch_id] = entry

    sport_m3u_entries = load_sport_m3u_live_entries(SPORT_M3U_FILE)

    lines = ["#EXTM3U"]
    base = (used_mirror if used_mirror != "Nessuno" else EMBED_DOMAIN).rstrip("/")
    main_variant_label, main_variant_folder = PLAYER_VARIANTS[0]

    for ch_id, label, ev_logo, _ in sorted(italian_live_entries, key=lambda x: x[1].lower()):
        base_label = label if label.upper().startswith("[IT]") else f"[IT] {label}"
        full_name = sanitize_m3u_text(f"{base_label} [{main_variant_label}]")
        lines.append(f'#EXTINF:-1 tvg-id="dlhd-live-{ch_id}" tvg-name="{full_name}" tvg-logo="{ev_logo}" group-title="Eventi Live IT",{full_name}')
        lines.append(f"{base}/{main_variant_folder}/stream-{ch_id}.php")

    seen_vavoo_urls = set()
    for idx, sp_ev in enumerate(sport_m3u_entries, start=1):
        u = sp_ev["url"].strip()
        if u.lower() in seen_vavoo_urls:
            continue
        seen_vavoo_urls.add(u.lower())
        v_name = sanitize_m3u_text(sp_ev["name"])
        v_logo = sp_ev["logo"] or get_event_logo(v_name)
        lines.append(f'#EXTINF:-1 tvg-id="vavoo-live-{idx}" tvg-name="{v_name}" tvg-logo="{v_logo}" group-title="{VAVOO_LIVE_GROUP}",{v_name}')
        lines.append(u)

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
        f.write(f"ORA SCANSIONE (IT): {now_rome.strftime('%Y-%m-%d %H:%M')} (Filtro: solo oggi {now_rome.date().isoformat()})\n")
        f.write(f"MIRROR USATO: {used_mirror}\n")
        f.write(f"CANALI LIVE RILEVATI: {len(live_events_raw)}\n")
        f.write(f"EVENTI LIVE ITALIANI: {len(italian_live_entries)}\n")
        for cid, lbl, ev_logo, d_lbl in italian_live_entries:
            f.write(f"  - [ID {cid}] {lbl} | Data: {d_lbl} [LOGO: {ev_logo or 'NO'}]\n")
        if skipped_other_day:
            f.write(f"EVENTI SCARTATI PER DATA DIVERSA: {len(skipped_other_day)}\n")
            for sk in skipped_other_day[:30]:
                f.write(f"  * {sk}\n")
        f.write(f"LINK IN {VAVOO_LIVE_GROUP} (da {SPORT_M3U_FILE}): {len(seen_vavoo_urls)}\n")
        f.write(f"CANALI 24/7 RILEVATI: {len(channels_247)} (Lista Italia: {len(italian_static)})\n")
        for cid, item in sorted(italian_static.items(), key=lambda x: (x[1]["base_name"].lower(), int(x[0]) if x[0].isdigit() else 999999)):
            tag = " [TEMP]" if item["is_temp"] else ""
            f.write(f"  * [ID {cid}] {item['base_name']} {item['suffix']}".strip() + f"{tag}\n")
        if temp_live_only:
            f.write(f"CANALI LIVE TEMPORANEI (non 24/7): {len(temp_live_only)}\n")
            for cid, item in sorted(temp_live_only.items(), key=lambda x: (x[1]["base_name"].lower(), int(x[0]) if x[0].isdigit() else 999999)):
                f.write(f"  * [ID {cid}] {item['base_name']} {item['suffix']} [TEMP]\n".strip() + "\n")
        if errors:
            f.write("\n--- ERRORI ---\n" + "\n".join(errors[:15]) + "\n")


if __name__ == "__main__":
    main()
