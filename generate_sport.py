from datetime import date, datetime, timedelta
import io
import os
import re
import time
import unicodedata
import urllib.request
from urllib.parse import quote
import xml.etree.ElementTree as ET
from zoneinfo import ZoneInfo
from bs4 import BeautifulSoup
from PIL import Image, ImageDraw, ImageFilter, ImageFont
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
    "champions": {
        "title": "Champions League",
        "season": "2026-2027",
        "top_color": (14, 38, 120),
        "bottom_color": (4, 10, 48),
        "badge_color": (235, 145, 0),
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


def detect_theme_and_sport(event_title: str, channel_name: str = "") -> dict:
    low = f"{event_title} {channel_name}".lower()

    if any(w in low for w in ("volley", "pallavolo", "superlega")):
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

    for key, theme in COMPETITION_THEMES.items():
        if key in low:
            return theme

    if any(w in low for w in ("basket", "lba", "eurolega", "fiba", "nba")):
        return {
            "title": "BASKET LIVE",
            "season": "2026-2027",
            "top_color": (235, 95, 10),
            "bottom_color": (130, 20, 25),
            "badge_color": (210, 165, 55),
            "badge_text": "LIVE",
            "sport": "Basketball",
        }
    if any(w in low for w in ("hockey", "nhl", "ice hockey")):
        return {
            "title": "HOCKEY LIVE",
            "season": "2026-2027",
            "top_color": (30, 80, 140),
            "bottom_color": (10, 22, 48),
            "badge_color": (220, 50, 50),
            "badge_text": "LIVE",
            "sport": "Ice Hockey",
        }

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


def _build_team_query_variants(team_name: str) -> list[str]:
    base = re.sub(r"\s+", " ", str(team_name or "").strip())
    low = base.lower()
    variants = []

    def _add(v: str):
        vv = re.sub(r"\s+", " ", (v or "").strip())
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

    for idx, q_name in enumerate(variants[:2]):
        badge = _search_sportsdb_once(q_name, preferred_sport=preferred_sport, timeout=timeout)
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
    return re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")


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

    words = [w for w in re.sub(r"[^A-Za-z0-9 ]", " ", team_name).split() if w]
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


def _build_single_event_picon(time_str: str, theme: dict, out_path: str) -> bool:
    try:
        final_w, final_h = 660, 396
        w, h = final_w * 2, final_h * 2

        bg = Image.new("RGBA", (w, h), (13, 19, 33, 255))
        bg_draw = ImageDraw.Draw(bg)
        top_c = theme.get("top_color", (22, 65, 140))

        for x in range(w):
            ratio = x / float(w - 1)
            r = int(13 * (1 - ratio) + 24 * ratio)
            g = int(19 * (1 - ratio) + 34 * ratio)
            b = int(33 * (1 - ratio) + 56 * ratio)
            bg_draw.line([(x, 0), (x, h)], fill=(r, g, b, 255))

        side_tint = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        st_draw = ImageDraw.Draw(side_tint)
        st_draw.ellipse([-140, -100, w + 140, h + 100], fill=(top_c[0], top_c[1], top_c[2], 50))
        side_tint = side_tint.filter(ImageFilter.GaussianBlur(36))
        bg.alpha_composite(side_tint)

        field_overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        _draw_picon_field(field_overlay, theme.get("sport", "Soccer"))
        field_subtle = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        fa = field_overlay.split()[3].point(lambda p: int(p * 0.4))
        field_subtle.paste(field_overlay, (0, 0))
        field_subtle.putalpha(fa)
        bg.alpha_composite(field_subtle)

        radius = 68
        mask = Image.new("L", (w, h), 0)
        ImageDraw.Draw(mask).rounded_rectangle([0, 0, w - 1, h - 1], radius=radius, fill=255)
        canvas = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        canvas.paste(bg, (0, 0), mask)

        _draw_radial_glow(canvas, (w // 2, h // 2 + 8), 260, (235, 242, 255), max_alpha=55)

        txt_layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        draw = ImageDraw.Draw(txt_layer)
        f_badge = _load_font(52, bold=True)
        f_title = _load_font(74, bold=True)
        f_time = _load_font(82, bold=True)

        badge_txt = theme.get("badge_text", "LIVE").upper()
        badge_col = theme.get("badge_color", (235, 145, 0))
        bb = draw.textbbox((0, 0), badge_txt, font=f_badge)
        bw, bh = bb[2] - bb[0], bb[3] - bb[1]
        bx0, by0 = (w - (bw + 80)) // 2, 76
        draw.rounded_rectangle([bx0, by0, bx0 + bw + 80, by0 + bh + 32], radius=28, fill=(badge_col[0], badge_col[1], badge_col[2], 245))
        draw.text((bx0 + 40 - bb[0], by0 + 16 - bb[1]), badge_txt, fill=(255, 255, 255, 255), font=f_badge)

        short_title = theme.get("title", "LIVE SPORT").upper()[:26]
        tb = draw.textbbox((0, 0), short_title, font=f_title)
        tw, th = tb[2] - tb[0], tb[3] - tb[1]
        tx, ty = (w - tw) // 2 - tb[0], (h - th) // 2 - tb[1] + 6
        draw.text((tx + 3, ty + 6), short_title, fill=(0, 0, 0, 150), font=f_title)
        draw.text((tx, ty), short_title, fill=(255, 255, 255, 255), font=f_title)

        time_txt = time_str.strip() if time_str else "LIVE"
        ob = draw.textbbox((0, 0), time_txt, font=f_time)
        ow, oh = ob[2] - ob[0], ob[3] - ob[1]
        ox, oy = (w - ow) // 2 - ob[0], h - oh - 78 - ob[1]
        draw.text((ox + 3, oy + 6), time_txt, fill=(0, 0, 0, 150), font=f_time)
        draw.text((ox, oy), time_txt, fill=(255, 255, 255, 255), font=f_time)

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


def get_event_logo(event_title: str, channel_name: str = "", time_str: str = "", fallback_logo: str = "") -> str:
    theme = detect_theme_and_sport(event_title, channel_name)
    teams = extract_teams(event_title)

    if teams:
        team_a, team_b = teams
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

    filename = f"picon_event_{_slug(theme['title'])}_{_slug(time_str or 'live')}.png"
    local_path = os.path.join(LOGOS_DIR, filename)
    public_url = f"{REPO_RAW_BASE}/{filename}"

    if os.path.exists(local_path) or _build_single_event_picon(time_str, theme, local_path):
        return public_url

    return fallback_logo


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
            logo_url = get_event_logo(
                event,
                channel_name=broadcaster,
                time_str=time_rome_str,
                fallback_logo=channel_logo,
            )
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
