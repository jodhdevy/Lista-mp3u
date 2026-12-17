import io
import json
import os
import re
import time
import traceback
import unicodedata
import warnings
from urllib.parse import parse_qsl, quote, unquote, urlencode, urljoin, urlsplit, urlunsplit
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
import requests
from bs4 import BeautifulSoup, XMLParsedAsHTMLWarning
from PIL import Image, ImageDraw, ImageFilter, ImageFont
from playwright.sync_api import sync_playwright

warnings.filterwarnings("ignore", category=XMLParsedAsHTMLWarning)

TARGET_URL = "https://geil.to/#/channels"
OUTPUT_FILE = "italia.m3u"
DEBUG_FILE = "debug.txt"

# False = genera voci separate per ciascun canale abbinato alla stessa partita
GROUP_SAME_MATCH_IN_ONE_ENTRY = False

# Numero massimo di stream generati per singolo evento sportivo live
MAX_STREAMS_PER_EVENT = 4

OASPORT_RSS_URL = "https://www.oasport.it/tag/sport-in-tv-oggi/feed/"
SUPERSCOMMESSE_URL = "https://www.superscommesse.it/notizie/calcio_in_tv_oggi___le_partite_in_diretta_stasera-2323.html"
GOAL_HOME_URL = "https://www.goal.com/it"
GOAL_LIVE_SCORES_URL = "https://www.goal.com/it/risultati-in-diretta"
GOAL_IT_URL = "https://www.goal.com/it/notizie/guida-tv-dove-vedere-tutto-il-calcio-in-diretta-e-streaming/1674frahvw8qt1nojf0cwjwlzr"
TVZOOM_URL = "https://www.tvzoom.it/partite-oggi-in-tv/"
DIGITAL_NEWS_SKY_URL = "https://www.digital-news.it/news/sky-italia/"
DIRETTA_BASE_URL = "https://www.diretta.it"

# Sezioni principali + sport extra su Diretta.it per dettagli evento e emittenti TV
DIRETTA_MAIN_SPORT_PATHS = [
    "/",
    "/basket/",
    "/volley/",
    "/hockey-ghiaccio/",
    "/tennis/",
]

DIRETTA_EXTRA_SPORT_PATHS = [
    "/motori/",
    "/ciclismo/",
    "/golf/",
    "/pallanuoto/",
    "/pallamano/",
    "/rugby/",
    "/sport-in-tv/",
    "/boxe/",
    "/mma/",
    "/snooker/",
    "/freccette/",
]

MAX_DIRETTA_DETAIL_PAGES = 15
MAX_GOAL_POPUP_CLICKS = 25

EXTRA_SPORT_SOURCES = [
    ("TVZoom", TVZOOM_URL),
    ("Digital-News", DIGITAL_NEWS_SKY_URL),
]

OPEN_EPG_URLS = [
    "https://www.open-epg.com/files/italy1.xml",
    "https://www.open-epg.com/files/italy2.xml",
    "https://www.open-epg.com/files/italy3.xml",
    "https://www.open-epg.com/files/italy4.xml",
]

LOGOS_DIR = "logos_eventi"
REPO_RAW_BASE = "https://raw.githubusercontent.com/jodhdevy/Lista-mp3u/main/logos_eventi"

ROME_TZ = ZoneInfo("Europe/Rome")

# Ordine prioritario delle categorie nell'M3U: Calcio Live sempre per primo
CATEGORY_PRIORITY_ORDER = [
    "Calcio Live",
    "Volley Live",
    "Basket Live",
    "Tennis Live",
    "Sport Invernali & Motori",
    "Altri Sport Live",
]

HTTP_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
        " (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "it-IT,it;q=0.9,en;q=0.8",
}

TEAM_ALIASES = {
    # Calcio - Serie A & Italia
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
    "sassuolo": "Sassuolo",
    "como": "Como 1907",
    "venezia": "Venezia",
    "palermo": "Palermo",
    "bari": "Bari",
    "frosinone": "Frosinone",
    "samp": "Sampdoria",

    # Calcio - Europa & Estero
    "bayern monaco": "Bayern Munich",
    "bayern munich": "Bayern Munich",
    "borussia dortmund": "Borussia Dortmund",
    "bvb": "Borussia Dortmund",
    "stella rossa": "Crvena Zvezda",
    "stella rossa belgrado": "Crvena Zvezda",
    "crvena zvezda": "Crvena Zvezda",
    "barcellona": "Barcelona",
    "fc barcelona": "Barcelona",
    "real madrid": "Real Madrid",
    "real madrid w": "Real Madrid Femenino",
    "real avila": "Real Avila",
    "siviglia": "Sevilla",
    "atletico madrid": "Atletico Madrid",
    "athletic bilbao": "Athletic Bilbao",
    "granada": "Granada",
    "psg": "Paris Saint-Germain",
    "psg w": "Paris Saint-Germain Feminines",
    "paris saint germain": "Paris Saint-Germain",
    "olympique marsiglia": "Marseille",
    "marsiglia": "Marseille",
    "lione": "Lyon",
    "nizza": "Nice",
    "monaco": "AS Monaco",
    "stoccarda": "Stuttgart",
    "francoforte": "Eintracht Frankfurt",
    "eintracht francoforte": "Eintracht Frankfurt",
    "lipsia": "RB Leipzig",
    "rb lipsia": "RB Leipzig",
    "colonia": "FC Koln",
    "basilea": "Basel",
    "bruges": "Club Brugge",
    "anversa": "Royal Antwerp",
    "dinamo zagabria": "Dinamo Zagreb",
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
    "arsenal w": "Arsenal Women",
    "chelsea": "Chelsea",
    "tottenham": "Tottenham Hotspur",
    "brighton": "Brighton & Hove Albion",
    "brighton hove albion": "Brighton & Hove Albion",
    "newcastle": "Newcastle United",
    "aston villa": "Aston Villa",
    "west ham": "West Ham United",
    "everton": "Everton",
    "fleetwood town": "Fleetwood Town",
    "cadice": "Cadiz",
    "cadiz": "Cadiz",
    "sporting gijon": "Sporting Gijon",
    "mjallby": "Mjallby AIF",
    "castellon": "CD Castellon",
    "albacete": "Albacete",
    "arosa": "Arosa SC",
    "mamelodi sundowns": "Mamelodi Sundowns",
    "al ahly": "Al Ahly",
    "sint truiden": "Sint-Truiden",
    "st truiden": "Sint-Truiden",
    "saint truiden": "Sint-Truiden",

    # Basket - EuroLeague, EuroCup, NBA, Italia
    "aquila trento": "Dolomiti Energia Trento",
    "trento": "Dolomiti Energia Trento",
    "chemnitz": "Niners Chemnitz",
    "niners chemnitz": "Niners Chemnitz",
    "olimpia milano": "Olimpia Milano",
    "ea7 emporio armani milano": "Olimpia Milano",
    "virtus bologna": "Virtus Bologna",
    "fortitudo bologna": "Fortitudo Bologna",
    "pesaro": "Victoria Libertas Pesaro",
    "reyer venezia": "Reyer Venezia",
    "turk telekom": "Turk Telekom",
    "turk telekom ankara": "Turk Telekom",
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
    "minnesota timberwolves": "Minnesota Timberwolves",
    "boston celtics": "Boston Celtics",
    "golden state warriors": "Golden State Warriors",
    "chicago bulls": "Chicago Bulls",
    "miami heat": "Miami Heat",
    "denver nuggets": "Denver Nuggets",
    "milwaukee bucks": "Milwaukee Bucks",
    "phoenix suns": "Phoenix Suns",
    "dallas mavericks": "Dallas Mavericks",
    "new york knicks": "New York Knicks",

    # Volley
    "conegliano": "Imoco Volley Conegliano",
    "imoco conegliano": "Imoco Volley Conegliano",
    "conegliano w": "Imoco Volley Conegliano",
    "rzeszow": "Developres Rzeszow",
    "rzeszow w": "Developres Rzeszow",
    "novara": "Igor Gorgonzola Novara",
    "novara w": "Igor Gorgonzola Novara",
    "dresda": "Dresdner SC",
    "dresdner": "Dresdner SC",
    "dresdner sc w": "Dresdner SC",
    "perugia": "Sir Safety Perugia",
    "sir safety perugia": "Sir Safety Perugia",
    "verona volley": "Rana Verona",
    "monza volley": "Vero Volley Monza",
    "milano volley": "Numia Vero Volley Milano",
    "trentino volley": "Trentino Volley",
    "lube civitanova": "Cucine Lube Civitanova",
    "piacenza": "Gas Sales Bluenergy Piacenza",
    "modena volley": "Modena Volley",

    # Hockey & Pallanuoto
    "olimpija ljubljana": "HK Olimpija",
    "milano hockey": "Hockey Milano Rossoblu",
    "pro recco": "Pro Recco",
    "radnicki": "Radnicki Kragujevac",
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
    "coppa del re": {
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
    "sky sport action": "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/sky-sport-action-it.png",
    "sky sport football": "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/sky-sport-football-it.png",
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
    "sky sport serie a", "sky sport 4k", "sky go italia",
    "sky sport 251", "sky sport 252", "sky sport 253", "sky sport 254",
    "sky sport 255", "sky sport 256", "sky sport 257", "sky sport 258",
    "sky sport 259", "sky sport",
    "now tv", "now", "zona dazn", "dazn italia", "dazn 1", "dazn 2", "dazn",
    "eurosport1", "eurosport2", "eurosport 1", "eurosport 2",
    "rai sport", "rai 1", "rai 2", "rai 3", "rai1", "rai2", "rai3",
    "canale 5", "italia 1", "mediaset 1", "italia 2", "rete 4", "20 mediaset",
    "la7", "la 7", "tv8", "nove", "cielo",
    "sportitalia", "solo calcio", "solocalcio", "supertennis",
    "rsi la 1", "rsi la 2",
)

CHANNEL_EXTRACT_REGEX = re.compile(
    r"\b(?:" + "|".join(re.escape(c) for c in ITALIAN_CHANNEL_TOKENS) + r")\b",
    re.I,
)

BROADCAST_TAIL_REGEX = re.compile(
    r"\s*(?:\b(?:sky\s+sport(?:\s+(?:uno|calcio|max|arena|f1|motogp|tennis|nba|basket|golf|24|mix|collection|action|football|serie\s+a|4k|25\d|now(?:\s+di\s+norma)?))?|sky\s+go\s+italia|now\s+tv|now|zona\s+dazn|dazn\s+italia|dazn\s*\d*|eurosport\s*\d*|rai\s+sport|rai\s*[123]|canale\s*5|italia\s*[12]|rete\s*4|tv8|nove|cielo|supertennis|sportitalia|solo\s*calcio)\b.*)$",
    re.I,
)

NON_MATCH_EVENT_REGEX = re.compile(
    r"\b(?:simulcast|diretta\s+gol|championships?|world\s+cup|round\s+\d+|day\s+\d+|part\s+(?:one|two|\d+)|trials?|slopestyle|giant\s+slalom|downhill|elite\s+race|cross\s+country|open\b)\b",
    re.I,
)

PROSE_START_REGEX = re.compile(
    r"^(?:e|ed|ma|per|che|dove|quando|se|con|tra|fra|mentre|inoltre|quindi|cosi|così|cioè|cioe|anche|oppure|ovvero|dopo|prima|durante|spesso|solitamente|infatti|pertanto|tuttavia|nonostante|soprattutto|specie|chi|cui|il\s+quale|la\s+quale|i\s+quali|le\s+quali|un|uno|una|del|della|dei|degli|delle|nel|nella|nei|negli|nelle|sul|sulla|sui|sugli|sulle|al|alla|ai|agli|alle|dal|dalla|dai|dagli|dalle)\b",
    re.I,
)

ITALIAN_MONTHS = {
    "gennaio": 1, "febbraio": 2, "marzo": 3, "aprile": 4,
    "maggio": 5, "giugno": 6, "luglio": 7, "agosto": 8,
    "settembre": 9, "ottobre": 10, "novembre": 11, "dicembre": 12,
    "gen": 1, "feb": 2, "mar": 3, "apr": 4,
    "mag": 5, "giu": 6, "lug": 7, "ago": 8,
    "set": 9, "ott": 10, "nov": 11, "dic": 12,
}

WEEKDAY_NAMES = (
    "lunedì", "lunedi", "martedì", "martedi", "mercoledì", "mercoledi",
    "giovedì", "giovedi", "venerdì", "venerdi", "sabato", "domenica",
)

CANONICAL_DISPLAY_NAMES = {
    "rai 1": "Rai 1", "rai 2": "Rai 2", "rai 3": "Rai 3", "rai sport": "Rai Sport",
    "canale 5": "Canale 5", "italia 1": "Italia 1", "italia 2": "Italia 2",
    "rete 4": "Rete 4", "20 mediaset": "20 Mediaset", "la7": "LA7",
    "tv8": "TV8", "nove": "NOVE", "cielo": "Cielo",
    "dazn": "DAZN", "dazn 1": "DAZN 1", "dazn 2": "DAZN 2", "zona dazn": "Zona DAZN",
    "eurosport 1": "Eurosport 1", "eurosport 2": "Eurosport 2",
    "sportitalia": "Sportitalia", "solocalcio": "SoloCalcio", "supertennis": "SuperTennis",
    "sky sport": "Sky Sport", "sky sport uno": "Sky Sport Uno",
    "sky sport calcio": "Sky Sport Calcio", "sky sport max": "Sky Sport Max",
    "sky sport arena": "Sky Sport Arena", "sky sport f1": "Sky Sport F1",
    "sky sport motogp": "Sky Sport MotoGP", "sky sport tennis": "Sky Sport Tennis",
    "sky sport nba": "Sky Sport NBA", "sky sport basket": "Sky Sport Basket",
    "sky sport golf": "Sky Sport Golf", "sky sport 24": "Sky Sport 24",
    "sky sport mix": "Sky Sport Mix", "sky sport collection": "Sky Sport Collection",
    "sky sport action": "Sky Sport Action", "sky sport football": "Sky Sport Football",
    "sky sport serie a": "Sky Sport Serie A", "sky sport 4k": "Sky Sport 4K",
    "sky go italia": "Sky Go", "now tv": "NOW TV", "now": "NOW TV",
    "rsi la 1": "RSI LA 1", "rsi la 2": "RSI LA 2",
}

TRAILING_NOISE_REGEX = re.compile(
    r"(?:\s*[-–|•:/]\s*|\s+)(?:it|ita|italy|italia|italian|italiano|hd|fhd|uhd|4k|sd|hevc|h265|h264|raw|bk|backup|tv)$",
    re.I,
)
TRAILING_USELESS_NUM_REGEX = re.compile(r"\s*[-–|•:/]\s*\d+\s*$")
PAREN_USELESS_NUM_REGEX = re.compile(r"\s*\(\s*\d+\s*\)\s*")
BRACKET_SUFFIX_REGEX = re.compile(r"\s*\[[^\]]*\]\s*")
STREAM_META_TAIL_REGEX = re.compile(r"\s*[–-]\s*diretta\b.*$", re.I)

_BADGE_CACHE: dict[str, str] = {}
_LAST_BADGE_META: dict[str, str] = {}


def log_step(msg: str):
    ts = datetime.now(ROME_TZ).strftime("%H:%M:%S")
    print(f"[{ts}] {msg}", flush=True)


def _strip_emoji_and_accents(text: str) -> str:
    txt = str(text or "")
    txt = re.sub(r"[\U0001F1E6-\U0001F1FF\U0001F300-\U0001FAFF\u2600-\u27BF]+", " ", txt)
    txt = unicodedata.normalize("NFKD", txt).encode("ascii", "ignore").decode("ascii")
    return txt


def is_valid_event_title(title: str) -> bool:
    t = re.sub(r"\s+", " ", str(title or "")).strip()
    if len(t) < 4 or len(t) > 95:
        return False
    if "—" in t or (" – " in t and len(t) > 65):
        return False
    if re.search(r"[.;!?]{2,}|[.!?]\s+[A-ZÀ-Ú]", t):
        return False
    if PROSE_START_REGEX.match(t) and not extract_teams(t):
        return False
    words = t.split()
    if len(words) > 14 and not extract_teams(t):
        return False
    return True


def strip_broadcast_tail(text: str) -> str:
    txt = re.sub(r"\s+", " ", str(text or "")).strip()
    while txt:
        cleaned = BROADCAST_TAIL_REGEX.sub("", txt).strip(" -–|/.,:")
        if cleaned == txt or not cleaned:
            break
        txt = cleaned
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


def detect_sport_category(event_title: str, channel_name: str = "") -> str:
    low = f"{event_title} {channel_name}".lower()

    if any(w in low for w in ("volley", "pallavolo", "superlega")):
        return "Volley Live"
    if any(w in low for w in ("basket", "pallacanestro", "lba", "eurolega", "euroleague", "eurocup", "fiba", "nba")):
        return "Basket Live"
    if any(w in low for w in ("tennis", "atp", "wta", "davis", "billie jean king", "supertennis")):
        return "Tennis Live"
    if any(
        w in low
        for w in (
            "sci", "snowboard", "biathlon", "curling", "ciclocross", "ciclismo",
            "motori", "formula 1", "f1", "motogp", "moto3", "moto2", "rally", "superbike",
        )
    ):
        return "Sport Invernali & Motori"
    if any(
        w in low
        for w in (
            "calcio", "serie a", "serie b", "champions", "europa league", "conference league",
            "coppa italia", "copa del rey", "efl cup", "premier league", "bundesliga", "liga", "ligue 1",
            "calcio femminile", "solocalcio", "solo calcio",
        )
    ):
        return "Calcio Live"

    theme = detect_theme_and_sport(event_title, channel_name)
    sport = theme.get("sport", "").lower()
    if sport == "volleyball":
        return "Volley Live"
    if sport == "basketball":
        return "Basket Live"
    if sport == "soccer" and extract_teams(event_title):
        return "Calcio Live"

    return "Altri Sport Live"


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
    t = strip_broadcast_tail(t)
    t = re.sub(
        r"\b(?:fc|cf|ac|as|ss|us|ssd|bc|kk|hc|sc|u19|u21|u23|w|women|femminile|calcio|basket|volley)\b",
        " ",
        t,
        flags=re.I,
    )
    t = re.sub(r"\s+", " ", t).strip(" -–|/.,:")
    return t


def normalize_team_key(team_name: str) -> str:
    base = clean_team_name(team_name).lower()
    base = re.sub(r"[^a-z0-9]+", " ", base).strip()
    if base in TEAM_ALIASES:
        base = _strip_emoji_and_accents(TEAM_ALIASES[base]).lower()
        base = re.sub(r"[^a-z0-9]+", " ", base).strip()
    return base


def extract_teams(event_title: str) -> tuple[str, str] | None:
    txt = _strip_emoji_and_accents(event_title)
    txt = re.sub(r"^\d{1,2}[:.]\d{2}\s+", "", txt)
    if ":" in txt:
        after_colon = txt.split(":")[-1].strip()
        if re.search(r"\b(?:vs\.?|v|x|@)\b|[-–]", after_colon, re.I):
            txt = after_colon
    txt = re.sub(r"\([^)]*\)", " ", txt)
    txt = re.sub(r"\s*–\s*diretta\b.*$", "", txt, flags=re.I)
    txt = strip_broadcast_tail(txt).strip()

    if NON_MATCH_EVENT_REGEX.search(txt) and not re.search(r"\b(?:vs\.?|v|x|@)\b", txt, re.I):
        return None

    explicit_vs = re.split(r"\s+(?:vs\.?|v|x|@)\s+", txt, maxsplit=1, flags=re.I)
    if len(explicit_vs) == 2:
        parts = explicit_vs
    elif not NON_MATCH_EVENT_REGEX.search(txt):
        parts = re.split(r"\s*[-–]\s*", txt, maxsplit=1)
    else:
        return None

    if len(parts) != 2:
        return None

    team_a = clean_team_name(parts[0])
    team_b = clean_team_name(parts[1])
    if len(team_a) < 2 or len(team_b) < 2:
        return None
    if NON_MATCH_EVENT_REGEX.search(team_a) or NON_MATCH_EVENT_REGEX.search(team_b):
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


def _search_sportsdb_once(query_name: str, preferred_sport: str = "", timeout: int = 5) -> str:
    url = f"https://www.thesportsdb.com/api/v1/json/123/searchteams.php?t={quote(query_name)}"
    for attempt in range(2):
        try:
            r = requests.get(url, headers=HTTP_HEADERS, timeout=timeout)
            if r.status_code in (429, 500, 502, 503, 504):
                time.sleep(0.25 * (attempt + 1))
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
            if attempt < 1:
                time.sleep(0.25 * (attempt + 1))
    return ""


def fetch_team_badge_url(team_name: str, preferred_sport: str = "Soccer", timeout: int = 5) -> str:
    key = f"{preferred_sport.lower()}::{team_name.lower().strip()}"
    if not team_name.strip():
        return ""
    if key in _BADGE_CACHE:
        return _BADGE_CACHE[key]

    variants = _build_team_query_variants(team_name)

    for q_name in variants[:2]:
        badge = _search_sportsdb_once(q_name, preferred_sport=preferred_sport, timeout=timeout)
        if badge:
            _BADGE_CACHE[key] = badge
            return badge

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
    for attempt in range(2):
        try:
            r = requests.get(url, headers=HTTP_HEADERS, timeout=6)
            if r.status_code in (429, 500, 502, 503, 504):
                time.sleep(0.25 * (attempt + 1))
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
            if attempt < 1:
                time.sleep(0.25 * (attempt + 1))
    return None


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
            sp_key = theme["sport"].lower()
            meta_a = _BADGE_CACHE.get(f"{sp_key}::{team_a.lower()}", "cached")
            meta_b = _BADGE_CACHE.get(f"{sp_key}::{team_b.lower()}", "cached")
            _LAST_BADGE_META[filename] = f"CACHE:{team_a}={meta_a}, {team_b}={meta_b}"
            return public_url

        badge_a = fetch_team_badge_url(team_a, preferred_sport=theme["sport"])
        badge_b = fetch_team_badge_url(team_b, preferred_sport=theme["sport"])

        img_a = _download_badge_image(badge_a, size=460) if badge_a else None
        img_b = _download_badge_image(badge_b, size=460) if badge_b else None

        src_a = "badge" if img_a is not None else "monogram"
        src_b = "badge" if img_b is not None else "monogram"

        if img_a is None:
            img_a = _make_monogram_badge(team_a, theme["top_color"], size=360)
        if img_b is None:
            img_b = _make_monogram_badge(team_b, theme["bottom_color"], size=360)

        _LAST_BADGE_META[filename] = f"{team_a}:{src_a} | {team_b}:{src_b}"

        if _build_picon_image(img_a, img_b, time_str, theme, local_path):
            return public_url

    filename = f"picon_event_{_slug(theme['title'])}_{_slug(time_str or 'live')}.png"
    local_path = os.path.join(LOGOS_DIR, filename)
    public_url = f"{REPO_RAW_BASE}/{filename}"
    _LAST_BADGE_META[filename] = f"SINGLE_EVENT:{theme['title']}"

    if os.path.exists(local_path) or _build_single_event_picon(time_str, theme, local_path):
        return public_url

    return fallback_logo


def clean(val) -> str:
    return re.sub(r"\s+", " ", str(val or "")).replace('"', "").replace(",", " ").strip()


def sanitize_event_text(val: str) -> str:
    txt = re.sub(r"\(?\bID\s*:?\s*\d+\)?", "", str(val or ""), flags=re.I)
    txt = re.sub(r"^(?:LIVE\s*[•|\-:]?\s*|[▼▶►▾▸>•\-]\s+)+", "", txt, flags=re.I)
    txt = STREAM_META_TAIL_REGEX.sub("", txt)
    txt = strip_broadcast_tail(txt)
    return clean(txt)


def strip_useless_trailing_number(name: str) -> str:
    txt = PAREN_USELESS_NUM_REGEX.sub(" ", str(name or "")).strip()
    txt = re.sub(r"\s+", " ", txt)
    while TRAILING_USELESS_NUM_REGEX.search(txt):
        cand = TRAILING_USELESS_NUM_REGEX.sub("", txt).strip()
        if not cand or re.fullmatch(r"(?:rai|canale|italia|rete|dazn|sky\s+sport|eurosport)", cand, re.I):
            break
        txt = cand
    return txt


def normalize_channel_key(name: str) -> str:
    txt = strip_useless_trailing_number(sanitize_event_text(name)).lower()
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
    txt = re.sub(r"\bdazn\s+italia\b", "dazn 1", txt)
    txt = re.sub(r"\bnow\s+tv\b|\bnow\b", "now tv", txt)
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


def format_vavoo_channel_name(raw_name: str) -> str:
    txt = sanitize_event_text(raw_name)
    if not txt:
        return ""

    txt = re.sub(r"\b(?:mediaset|italia)\s*1\b", "Italia 1", txt, flags=re.I)
    txt = BRACKET_SUFFIX_REGEX.sub(" ", txt)
    txt = strip_useless_trailing_number(txt)
    txt = re.sub(r"\s*\((?:it|ita|italy|italia|hd|fhd|uhd|4k|sd|hevc|h265|h264|raw|bk|backup)\)\s*$", "", txt, flags=re.I).strip()

    while True:
        cleaned_once = TRAILING_NOISE_REGEX.sub("", txt).strip()
        if cleaned_once == txt or not cleaned_once:
            break
        txt = cleaned_once

    txt = strip_useless_trailing_number(txt)
    txt = re.sub(r"\s*[-–|•:]\s*$", "", txt).strip()
    txt = re.sub(r"\s+", " ", txt)

    key = normalize_channel_key(txt)
    if key in CANONICAL_DISPLAY_NAMES:
        return clean(CANONICAL_DISPLAY_NAMES[key])
    if re.match(r"^sky sport 25\d$", key):
        return clean(f"Sky Sport {key.rsplit(' ', 1)[-1]}")

    words = []
    upper_tokens = {"RAI", "TV8", "LA7", "DAZN", "SKY", "HD", "FHD", "UHD", "4K", "RSI", "NBA", "F1", "UFC", "WWE"}
    for w in txt.split(" "):
        w_clean = w.strip()
        if not w_clean:
            continue
        if w_clean.upper() in upper_tokens:
            words.append(w_clean.upper())
        elif w_clean.lower() == "motogp":
            words.append("MotoGP")
        elif w_clean.lower() == "mediaset":
            words.append("Mediaset")
        else:
            words.append(w_clean.capitalize())
    return clean(" ".join(words))


def format_channel_inside_parens(vavoo_name: str) -> str:
    txt = format_vavoo_channel_name(vavoo_name)
    return txt.replace("(", "").replace(")", "").strip()


def load_logos_map() -> dict:
    logos = dict(DEFAULT_LOGOS)

    for xml_url in OPEN_EPG_URLS:
        try:
            r = requests.get(xml_url, headers=HTTP_HEADERS, timeout=8)
            if r.status_code != 200 or not r.content:
                continue
            root = ET.fromstring(r.content)
            for ch_el in root.findall(".//channel"):
                icon_el = ch_el.find("icon")
                if icon_el is None:
                    continue
                src = (icon_el.get("src") or "").strip()
                if not src.startswith("http"):
                    continue
                for disp_el in ch_el.findall("display-name"):
                    key = normalize_channel_key((disp_el.text or "").strip())
                    if key:
                        logos[key] = src
        except Exception:
            pass

    return logos


def find_channel_logo(channel_name: str, logos_map: dict, existing_logo: str = "") -> str:
    if existing_logo and existing_logo.startswith("http"):
        return existing_logo

    base_name = strip_useless_trailing_number(BRACKET_SUFFIX_REGEX.sub(" ", str(channel_name or "")).strip())
    key = normalize_channel_key(base_name) or normalize_channel_key(channel_name)
    if not key:
        return ""
    if key in logos_map:
        return logos_map[key]

    key_no_num = re.sub(r"\s+\d+$", "", key).strip()
    if key_no_num and key_no_num in logos_map:
        return logos_map[key_no_num]

    if key.startswith("sky sport 25") and "sky sport calcio" in logos_map:
        return logos_map["sky sport calcio"]
    if key.startswith("dazn") and "dazn 1" in logos_map:
        return logos_map["dazn 1"]
    return ""


def parse_rome_time(time_str: str, now_rome: datetime):
    m = re.search(r"\b(\d{1,2})[:.](\d{2})\b", str(time_str or ""))
    if not m:
        return None, ""
    hour, minute = int(m.group(1)), int(m.group(2))
    if not (0 <= hour <= 23 and 0 <= minute <= 59):
        return None, ""
    dt = now_rome.replace(hour=hour, minute=minute, second=0, microsecond=0)
    if hour < 3 and now_rome.hour >= 3:
        dt = dt + timedelta(days=1)
    return dt, f"{hour:02d}:{minute:02d}"


def detect_heading_day_status(heading_text: str, now_rome: datetime) -> str:
    low = clean(heading_text).lower()
    if not low:
        return "neutral"

    today = now_rome.date()
    today_day_name = WEEKDAY_NAMES[today.weekday() * 2]
    today_day_name_alt = WEEKDAY_NAMES[today.weekday() * 2 + 1]
    month_name = next((k for k, v in ITALIAN_MONTHS.items() if v == today.month), "")

    m_date = re.search(r"\b(\d{1,2})\s+(" + "|".join(ITALIAN_MONTHS.keys()) + r")\b", low)
    if m_date:
        day_num = int(m_date.group(1))
        mon_num = ITALIAN_MONTHS[m_date.group(2)]
        return "today" if (day_num == today.day and mon_num == today.month) else "other"

    m_num_date = re.search(r"\b(\d{1,2})[/-](\d{1,2})(?:[/-]\d{2,4})?\b", low)
    if m_num_date:
        d_val, m_val = int(m_num_date.group(1)), int(m_num_date.group(2))
        if d_val == today.day and m_val == today.month:
            return "today"
        if 1 <= d_val <= 31 and 1 <= m_val <= 12:
            return "other"

    if re.search(r"\b(?:domani|dopodomani|ieri)\b", low):
        return "other"

    has_today_wd = bool(re.search(rf"\b(?:{re.escape(today_day_name)}|{re.escape(today_day_name_alt)})\b", low))
    other_wds = [w for w in WEEKDAY_NAMES if w not in (today_day_name, today_day_name_alt)]
    has_other_wd = bool(re.search(r"\b(?:" + "|".join(re.escape(w) for w in other_wds) + r")\b", low))

    if has_other_wd and not has_today_wd:
        return "other"
    if "oggi" in low or "stasera" in low or has_today_wd or (month_name and month_name in low):
        return "today"
    return "neutral"


def extract_tv_channels(raw_text: str) -> list[str]:
    if not raw_text:
        return []
    found, seen = [], set()
    for m in CHANNEL_EXTRACT_REGEX.finditer(raw_text):
        ch = clean(m.group(0))
        norm = normalize_channel_key(ch)
        if norm and norm not in seen:
            seen.add(norm)
            found.append(ch)
    return found


def _extract_diretta_tv_section_text(full_text: str) -> str:
    txt = str(full_text or "")
    if not txt.strip():
        return ""
    m = re.search(r"\bCANALE\s+TV\b", txt, re.I)
    if not m:
        return ""
    sub = txt[m.start(): m.start() + 1400]
    sub = re.split(
        r"\b(?:INFORMAZIONI\s+PARTITA|INFORMAZIONI|CLASSIFICA|FORMAZIONI?|QUOTE|PRECEDENTI|ULTIME\s+PARTITE)\b",
        sub,
        maxsplit=1,
        flags=re.I,
    )[0]
    return sub


def fetch_html_with_fallback(url: str, browser=None, use_browser_fallback: bool = True) -> tuple[int, str]:
    status = 0
    try:
        r = requests.get(url, headers=HTTP_HEADERS, timeout=8)
        if r.status_code == 200 and r.text:
            return 200, r.text
        status = r.status_code
    except Exception:
        status = 0

    if use_browser_fallback and browser is not None:
        pg = None
        try:
            pg = browser.new_page(locale="it-IT", viewport={"width": 1280, "height": 900})
            resp = pg.goto(url, wait_until="domcontentloaded", timeout=12000)
            pg.wait_for_timeout(1200)
            html = pg.content()
            st = resp.status if resp else 200
            if st < 400 and html:
                return st, html
        except Exception:
            pass
        finally:
            if pg is not None:
                try:
                    pg.close()
                except Exception:
                    pass

    return status, ""


def _dismiss_cookie_banner(pg):
    for label in (
        "Accetto", "Accetta tutto", "Accetta tutti", "Accetta e chiudi",
        "Agree", "Accept all", "I agree", "OK", "Chiudi",
    ):
        try:
            btn = pg.get_by_role("button", name=re.compile(rf"^{re.escape(label)}$", re.I)).first
            if btn.is_visible(timeout=500):
                btn.click(timeout=1000)
                pg.wait_for_timeout(350)
                return
        except Exception:
            pass


def _parse_goal_cards_from_dom(pg, now_rome: datetime, default_comp: str = "Calcio", click_popups: bool = False) -> list:
    events = []
    popups_clicked = 0

    # Seleziona il tab di oggi se presente in Risultati in diretta (es. "Oggi 17 dic")
    try:
        today_num = str(now_rome.day)
        day_tabs = pg.locator("button, a, [role='tab'], [class*='day'], [class*='date']")
        for i in range(min(day_tabs.count(), 25)):
            el = day_tabs.nth(i)
            txt = clean(el.inner_text(timeout=400))
            if re.search(rf"\boggi\b|\b{today_num}\s+(?:gen|feb|mar|apr|mag|giu|lug|ago|set|ott|nov|dic)\b", txt, re.I):
                try:
                    el.click(timeout=800)
                    pg.wait_for_timeout(600)
                    break
                except Exception:
                    pass
    except Exception:
        pass

    for _ in range(5):
        pg.evaluate("window.scrollBy(0, 850)")
        pg.wait_for_timeout(350)
    pg.evaluate("window.scrollTo(0, 0)")
    pg.wait_for_timeout(400)

    cards = pg.evaluate("""() => {
        const out = [];
        const seenTexts = new Set();
        const candidates = Array.from(document.querySelectorAll(
            '[class*="match"], [class*="fixture"], [class*="event"], [class*="broadcast"], [class*="tv"], article, li'
        ));

        for (const el of candidates) {
            if (el.querySelectorAll('article, [class*="match-row"], [class*="fixture-card"]').length > 2) {
                continue;
            }
            const rect = el.getBoundingClientRect();
            if (rect.width < 120 || rect.height < 35) continue;

            const txt = (el.innerText || '').trim();
            if (!txt || txt.length > 420) continue;

            const hasTime = /\\b\\d{1,2}[:.]\\d{2}\\b/.test(txt);
            const hasVs = /\\bvs\\b/i.test(txt) || txt.split('\\n').map(s => s.trim()).filter(Boolean).length >= 2;
            if (!hasTime && !hasVs) continue;

            const key = txt.replace(/\\s+/g, ' ').trim();
            if (seenTexts.has(key)) continue;
            seenTexts.add(key);

            // Cerca eventuali bottoni / icone tre puntini ("Guarda in diretta su" / menu) dentro la card
            const menuBtn = el.querySelector(
                'button[aria-haspopup], button[aria-expanded], button[class*="more"], button[class*="menu"], [class*="dots"], [class*="kebab"], [class*="three-dots"], svg[class*="dots"]'
            );
            const hasMenuTrigger = Boolean(menuBtn);

            // Risali per trovare l'intestazione della competizione se presente
            let comp = '';
            let parent = el.parentElement;
            for (let depth = 0; depth < 5 && parent; depth++) {
                const heading = parent.querySelector('h1, h2, h3, h4, [class*="competition"], [class*="league"], [class*="tournament"]');
                if (heading && heading !== el && !heading.contains(el)) {
                    const ht = (heading.innerText || '').trim().split('\\n')[0].trim();
                    if (ht && ht.length >= 3 && ht.length <= 70) {
                        comp = ht;
                        break;
                    }
                }
                parent = parent.parentElement;
            }

            out.push({
                text: txt,
                comp,
                hasMenuTrigger,
                y: rect.top + window.scrollY,
            });
        }
        return out;
    }""") or []

    for c in cards:
        raw_txt = str(c.get("text") or "")
        lines = [clean(x) for x in raw_txt.splitlines() if clean(x)]
        if not lines:
            continue

        joined = clean(" ".join(lines))
        if detect_heading_day_status(joined, now_rome) == "other":
            continue

        # Salta risultati già conclusi ("FIN" o punteggi fissi senza orario futuro)
        if re.search(r"\bFIN\b", joined) and not re.search(r"\b\d{1,2}[:.]\d{2}\b", joined):
            continue

        m_time = re.search(r"\b(\d{1,2}[:.]\d{2})\b", joined)
        dt_rome, hhmm = parse_rome_time(m_time.group(1), now_rome) if m_time else (None, "")

        # Prova a ricavare le due squadre da righe consecutive o separatori "vs" / "-"
        title_cand = ""
        team_lines = []
        for ln in lines:
            if re.fullmatch(r"\d{1,2}[:.]\d{2}", ln):
                continue
            if re.fullmatch(r"\d{1,2}'|\d{1,2}\+\d{1,2}'|FIN|RINV|RIG\s*\d+\s*-\s*\d+", ln, re.I):
                continue
            if re.fullmatch(r"\d+", ln):
                continue
            if extract_tv_channels(ln) and len(ln.split()) <= 3:
                continue
            if len(ln) >= 2 and len(ln) <= 45 and not PROSE_START_REGEX.match(ln):
                team_lines.append(ln)

        if len(team_lines) >= 2:
            title_cand = f"{team_lines[0]} vs {team_lines[1]}"
        else:
            cleaned_line = re.sub(r"\b\d{1,2}[:.]\d{2}\b", " ", joined)
            cleaned_line = sanitize_event_text(cleaned_line)
            title_cand = cleaned_line

        if not is_valid_event_title(title_cand):
            continue

        comp_txt = clean(c.get("comp") or default_comp)
        if comp_txt and comp_txt.lower() not in title_cand.lower() and len(comp_txt) <= 40:
            full_title = f"{comp_txt}: {title_cand}" if is_valid_event_title(f"{comp_txt}: {title_cand}") else title_cand
        else:
            full_title = title_cand

        chs = extract_tv_channels(raw_txt)

        # Se la card ha un trigger menu/puntini e riguarda partite italiane o principali, aprilo per leggere "Guarda in diretta su"
        is_relevant_for_popup = (
            bool(extract_tv_channels(raw_txt))
            or any(k in full_title.lower() for k in (
                "serie a", "champions", "europa league", "conference league", "coppa italia",
                "juventus", "inter", "milan", "napoli", "roma", "lazio", "atalanta",
                "fiorentina", "bologna", "como", "parma", "sassuolo", "torino", "genoa", "udinese",
            ))
        )
        if click_popups and c.get("hasMenuTrigger") and is_relevant_for_popup and popups_clicked < MAX_GOAL_POPUP_CLICKS:
            popups_clicked += 1
            try:
                y_pos = float(c.get("y") or 0)
                pg.evaluate(f"window.scrollTo(0, Math.max(0, {int(y_pos - 220)}))")
                pg.wait_for_timeout(250)
                # Cerca un bottone visibile vicino a quella coordinata Y
                clicked = pg.evaluate(f"""() => {{
                    const targetY = {int(y_pos)};
                    const btns = Array.from(document.querySelectorAll('button, [role="button"], [class*="more"], [class*="dots"], [class*="menu"]'));
                    for (const b of btns) {{
                        const r = b.getBoundingClientRect();
                        const absY = r.top + window.scrollY;
                        if (Math.abs(absY - targetY) < 95 && r.width > 0 && r.height > 0 && r.left > window.innerWidth * 0.65) {{
                            b.click();
                            return true;
                        }}
                    }}
                    return false;
                }}""")
                if clicked:
                    pg.wait_for_timeout(450)
                    modal_txt = pg.evaluate("""() => {
                        const dlg = document.querySelector('[role="dialog"], [class*="modal"], [class*="sheet"], [class*="drawer"], [class*="popup"], [class*="watch"]');
                        if (dlg) return dlg.innerText || '';
                        const txt = document.body ? (document.body.innerText || '') : '';
                        const idx = txt.toLowerCase().indexOf('guarda in diretta su');
                        return idx >= 0 ? txt.slice(idx, idx + 600) : '';
                    }""") or ""
                    for extra_ch in extract_tv_channels(modal_txt):
                        if normalize_channel_key(extra_ch) not in {normalize_channel_key(x) for x in chs}:
                            chs.append(extra_ch)
                    # Chiude l'eventuale sheet/modal per non bloccare le card successive
                    pg.keyboard.press("Escape")
                    pg.wait_for_timeout(200)
            except Exception:
                pass

        for ch in chs:
            events.append({
                "time": hhmm,
                "dt": dt_rome,
                "title": full_title,
                "channel": ch,
                "source": "Goal.com IT",
            })

    return events


def fetch_goal_events_interactive(now_rome: datetime, schedule_logs: list, browser=None) -> list:
    events = []
    if browser is None:
        return events

    pg = None
    try:
        pg = browser.new_page(locale="it-IT", viewport={"width": 1280, "height": 900})
        pg.set_default_timeout(12000)

        # 1) Pagina Risultati in diretta (match del giorno + "Guarda in diretta su")
        try:
            resp = pg.goto(GOAL_LIVE_SCORES_URL, wait_until="domcontentloaded", timeout=15000)
            _dismiss_cookie_banner(pg)
            pg.wait_for_timeout(1200)
            if not resp or resp.status < 400:
                live_evs = _parse_goal_cards_from_dom(pg, now_rome, default_comp="Calcio", click_popups=True)
                events.extend(live_evs)
        except Exception:
            pass

        # 2) Pagina / articolo Calcio in TV e Streaming (calendario partite + "Guarda in diretta su")
        try:
            resp2 = pg.goto(GOAL_IT_URL, wait_until="domcontentloaded", timeout=15000)
            _dismiss_cookie_banner(pg)
            pg.wait_for_timeout(1200)
            if not resp2 or resp2.status < 400:
                tv_evs = _parse_goal_cards_from_dom(pg, now_rome, default_comp="Serie A", click_popups=True)
                events.extend(tv_evs)
                # Fallback anche sul testo / tabelle dell'articolo
                html2 = pg.content()
                if html2:
                    events.extend(_extract_events_from_text_and_tables(html2, "Goal.com IT", now_rome))
        except Exception:
            pass

        schedule_logs.append(f"[GOAL.COM IT] Risultati Live + Streaming TV -> (eventi={len(events)})")
    except Exception as e:
        schedule_logs.append(f"[GOAL.COM IT] ERRORE: {e}")
    finally:
        if pg is not None:
            try:
                pg.close()
            except Exception:
                pass

    return events


def fetch_diretta_events_and_tv(
    now_rome: datetime,
    schedule_logs: list,
    browser=None,
    vavoo_lookup: dict | None = None,
) -> list:
    events = []
    if browser is None:
        schedule_logs.append("[DIRETTA.IT TV & DETTAGLI] Browser non disponibile (eventi=0)")
        return events

    candidate_items = []
    seen_urls = set()
    sport_paths = DIRETTA_MAIN_SPORT_PATHS + DIRETTA_EXTRA_SPORT_PATHS
    visited_pages = 0
    opened_details = 0
    tv_box_found_count = 0
    matched_tv_details = 0

    pg = None
    try:
        pg = browser.new_page(locale="it-IT", viewport={"width": 1280, "height": 900})
        pg.set_default_timeout(12000)

        for idx, path in enumerate(sport_paths):
            page_url = urljoin(DIRETTA_BASE_URL, path)
            try:
                resp = pg.goto(page_url, wait_until="domcontentloaded", timeout=15000)
                st = resp.status if resp else 200
                if idx == 0:
                    _dismiss_cookie_banner(pg)
                pg.wait_for_timeout(1200)
                visited_pages += 1

                if st >= 400:
                    continue

                for _ in range(3):
                    pg.evaluate("window.scrollBy(0, 750)")
                    pg.wait_for_timeout(350)
                pg.evaluate("window.scrollTo(0, 0)")

                raw_links = pg.evaluate("""() => {
                    const out = [];
                    const seen = new Set();
                    const ignoreRe = /\\/(?:classifiche|risultati|calendario|squadre|giocatori|news|pronostici|sport-in-tv|cookie|privacy|termini)\\b/i;
                    for (const a of document.querySelectorAll('a[href]')) {
                        const href = (a.getAttribute('href') || '').trim();
                        if (!href || href.startsWith('#') || href.startsWith('mailto:') || href.startsWith('javascript:')) continue;
                        if (ignoreRe.test(href)) continue;
                        const row = a.closest('[class*="event__match"], [class*="match"], tr, li') || a;
                        const txt = (row.innerText || a.innerText || '').trim();
                        const hasTime = /\\b\\d{1,2}[:.]\\d{2}\\b/.test(txt);
                        const hasMatchSlug = /\\/(?:partita|gara|evento|match)\\b/i.test(href) || (href.includes('mid=') || href.includes('#'));
                        if (!hasTime && !hasMatchSlug) continue;
                        if (seen.has(href)) continue;
                        seen.add(href);
                        out.push({ href, txt });
                    }
                    return out;
                }""")

                for item in raw_links or []:
                    full_url = urljoin(page_url, item.get("href") or "")
                    if not full_url or full_url in seen_urls or full_url.rstrip("/") == DIRETTA_BASE_URL.rstrip("/"):
                        continue
                    seen_urls.add(full_url)

                    lines = [clean(x) for x in str(item.get("txt") or "").splitlines() if clean(x)]
                    joined = clean(" ".join(lines))
                    if not joined or detect_heading_day_status(joined, now_rome) == "other":
                        continue

                    m_time = re.search(r"\b(\d{1,2}[:.]\d{2})\b", joined)
                    hhmm = ""
                    dt_rome = None
                    if m_time:
                        dt_rome, hhmm = parse_rome_time(m_time.group(1), now_rome)

                    title_cand = re.sub(r"^\d{1,2}[:.]\d{2}\s*", "", joined)
                    title_cand = re.sub(r"\b(?:rinv\.?|annull\.?|finita|ft|live|stream)\b", " ", title_cand, flags=re.I)
                    title_cand = sanitize_event_text(title_cand)
                    if len(title_cand) < 4:
                        parts_l = [l for l in lines if not re.match(r"^\d{1,2}[:.]\d{2}$", l) and len(l) >= 3]
                        title_cand = sanitize_event_text(" - ".join(parts_l[:2]))

                    if not is_valid_event_title(title_cand):
                        continue

                    teams = extract_teams(title_cand)
                    priority = 0
                    if hhmm:
                        priority += 2
                        if dt_rome and 17 <= dt_rome.hour <= 23:
                            priority += 2
                    if path in DIRETTA_MAIN_SPORT_PATHS:
                        priority += 1
                    if teams:
                        priority += 2
                        if normalize_team_key(teams[0]) in TEAM_ALIASES or normalize_team_key(teams[1]) in TEAM_ALIASES:
                            priority += 2

                    candidate_items.append({
                        "priority": priority,
                        "url": full_url,
                        "time": hhmm,
                        "dt": dt_rome,
                        "title": title_cand,
                        "sport_path": path,
                    })
            except Exception:
                continue

        candidate_items.sort(key=lambda x: x["priority"], reverse=True)

        for cand in candidate_items:
            if opened_details >= MAX_DIRETTA_DETAIL_PAGES:
                break
            opened_details += 1
            try:
                resp = pg.goto(cand["url"], wait_until="domcontentloaded", timeout=12000)
                if resp and resp.status >= 400:
                    continue
                pg.wait_for_timeout(900)

                detail_info = pg.evaluate("""() => {
                    const h1 = (document.querySelector('h1')?.innerText || '').trim();
                    const bread = Array.from(document.querySelectorAll('[class*="breadcrumb"] a, nav a'))
                        .map(a => (a.innerText || '').trim())
                        .filter(Boolean)
                        .slice(-3)
                        .join(' / ');
                    const bodyText = document.body ? (document.body.innerText || '') : '';
                    return { h1, bread, bodyText };
                }""") or {}

                body_txt = detail_info.get("bodyText") or ""
                tv_section_txt = _extract_diretta_tv_section_text(body_txt)
                if not tv_section_txt:
                    continue

                tv_box_found_count += 1
                chs = extract_tv_channels(tv_section_txt)
                if not chs:
                    continue

                if vavoo_lookup is not None:
                    chs = [c for c in chs if match_vavoo_channels(c, vavoo_lookup)]
                if not chs:
                    continue

                sport_label = cand["sport_path"].strip("/").replace("-", " ").title() or "Calcio"
                bread_txt = clean(detail_info.get("bread") or "")
                h1_txt = sanitize_event_text(detail_info.get("h1") or "")
                enriched_title = cand["title"]
                if h1_txt and is_valid_event_title(h1_txt) and ("-" in h1_txt or "vs" in h1_txt.lower() or len(enriched_title) < 6):
                    enriched_title = h1_txt
                if bread_txt and bread_txt.lower() not in enriched_title.lower() and len(bread_txt) <= 45:
                    cand_with_bread = f"{enriched_title} ({bread_txt})"
                    if is_valid_event_title(cand_with_bread):
                        enriched_title = cand_with_bread

                matched_tv_details += 1
                for ch in chs:
                    events.append({
                        "time": cand["time"],
                        "dt": cand["dt"],
                        "title": enriched_title,
                        "channel": ch,
                        "source": f"Diretta.it ({sport_label})",
                    })
            except Exception:
                continue

        schedule_logs.append(
            f"[DIRETTA.IT TV & DETTAGLI] sezioni={visited_pages}/{len(sport_paths)}, "
            f"dettagli_aperti={opened_details}/{len(candidate_items)} (max={MAX_DIRETTA_DETAIL_PAGES}), "
            f"has_tv_box={tv_box_found_count}, con_tv_compatibile={matched_tv_details} (eventi={len(events)})"
        )
    except Exception as e:
        schedule_logs.append(f"[DIRETTA.IT TV & DETTAGLI] ERRORE: {e}")
    finally:
        if pg is not None:
            try:
                pg.close()
            except Exception:
                pass

    return events


def _extract_events_from_text_and_tables(html: str, source_name: str, now_rome: datetime) -> list:
    events = []
    soup = BeautifulSoup(html, "html.parser")
    current_day_status = "today"

    for tag in soup.find_all(["h1", "h2", "h3", "h4", "tr", "li", "p"]):
        if tag.name in ("h1", "h2", "h3", "h4"):
            day_st = detect_heading_day_status(clean(tag.get_text(" ", strip=True)), now_rome)
            if day_st in ("today", "other"):
                current_day_status = day_st
            continue

        if tag.name == "tr":
            cols = [clean(c.get_text(" ", strip=True)) for c in tag.find_all(["td", "th"]) if clean(c.get_text(" ", strip=True))]
            if not cols:
                continue
            row_day_st = detect_heading_day_status(" ".join(cols), now_rome)
            if row_day_st in ("today", "other"):
                current_day_status = row_day_st
            if current_day_status == "other" or len(cols) < 2:
                continue

            time_idx = next((i for i, c in enumerate(cols) if re.search(r"\b\d{1,2}[:.]\d{2}\b", c)), None)
            if time_idx is None:
                continue
            dt_rome, hhmm = parse_rome_time(cols[time_idx], now_rome)
            other_cols = [c for i, c in enumerate(cols) if i != time_idx]
            joined_other = " - ".join(other_cols)
            chs = extract_tv_channels(joined_other)
            if not chs:
                continue

            match_candidates = [c for c in other_cols if not extract_tv_channels(c)]
            raw_title = match_candidates[0] if match_candidates else BROADCAST_TAIL_REGEX.sub("", joined_other)
            ev_title = sanitize_event_text(raw_title)
            if is_valid_event_title(ev_title):
                for ch in chs:
                    events.append({
                        "time": hhmm, "dt": dt_rome, "title": ev_title,
                        "channel": ch, "source": source_name,
                    })
        else:
            if tag.find_parent(["table", "ul", "ol"]):
                continue
            txt = clean(tag.get_text(" ", strip=True))
            if not txt:
                continue
            line_day_st = detect_heading_day_status(txt, now_rome)
            if line_day_st in ("today", "other") and len(txt) <= 85:
                current_day_status = line_day_st
                continue

            if current_day_status == "other" or len(txt) < 8 or len(txt) > 260:
                continue

            m_time = re.search(r"\b(\d{1,2}[:.]\d{2})\b", txt)
            if not m_time:
                continue
            dt_rome, hhmm = parse_rome_time(m_time.group(1), now_rome)
            rest = txt[m_time.end():].strip(" -–:•|")
            channels = extract_tv_channels(rest)
            if not channels:
                continue

            m_paren = re.search(
                r"\(([^()]*(?:diretta|tv|sky|dazn|rai|eurosport|italia|canale|tv8|nove|supertennis|sportitalia|now)[^()]*)\)\s*$",
                rest,
                re.I,
            )
            if m_paren:
                ev_title = sanitize_event_text(rest[:m_paren.start()].rstrip(" –-:"))
            else:
                ev_title = re.split(
                    r"\s*(?:–|-|\||diretta\s+tv|dove\s+vederla|su\s+(?:sky|dazn|rai|eurosport|italia|canale|tv8|nove|supertennis|sportitalia|now))\s*(?:sky|dazn|rai|eurosport|italia|canale|tv8|nove|supertennis|sportitalia|now)?",
                    rest,
                    maxsplit=1,
                    flags=re.I,
                )[0]
                ev_title = sanitize_event_text(ev_title)

            if is_valid_event_title(ev_title):
                for ch in channels:
                    events.append({
                        "time": hhmm, "dt": dt_rome, "title": ev_title,
                        "channel": ch, "source": source_name,
                    })

    return events


def fetch_oasport_events(now_rome: datetime, schedule_logs: list, browser=None) -> list:
    events = []
    status, xml_text = fetch_html_with_fallback(OASPORT_RSS_URL, browser=browser, use_browser_fallback=False)
    if not xml_text:
        schedule_logs.append(f"[OA SPORT] {OASPORT_RSS_URL} -> HTTP {status} (eventi=0)")
        return events

    try:
        xml_soup = BeautifulSoup(xml_text, "html.parser")
        article_html, article_title, article_link = "", "", ""
        for item in xml_soup.find_all("item")[:8]:
            t_el = item.find("title")
            t = t_el.get_text(" ", strip=True) if t_el else ""
            if any(k in t.lower() for k in ("sport in tv", "programmi", "diretta", "oggi")):
                article_title = clean(t)
                enc = item.find("content:encoded")
                desc = item.find("description")
                link_el = item.find("link")
                article_html = enc.get_text() if enc else (desc.get_text() if desc else "")
                article_link = (link_el.get_text(" ", strip=True) if link_el else "").strip()
                break

        if article_html:
            events.extend(_extract_events_from_text_and_tables(article_html, "OA Sport", now_rome))

        if not events and article_link:
            st_art, full_html = fetch_html_with_fallback(article_link, browser=browser, use_browser_fallback=True)
            if full_html:
                events.extend(_extract_events_from_text_and_tables(full_html, "OA Sport", now_rome))
                status = st_art

        schedule_logs.append(f"[OA SPORT] '{article_title}' -> HTTP {status} (eventi={len(events)})")
    except Exception as e:
        schedule_logs.append(f"[OA SPORT] ERRORE parsing: {e}")

    return events


def parse_italian_article_schedule(html: str, source_name: str, now_rome: datetime) -> list:
    return _extract_events_from_text_and_tables(html, source_name, now_rome)


def fetch_extra_sport_source(source_name: str, base_url: str, now_rome: datetime, schedule_logs: list, browser=None) -> list:
    status, html = fetch_html_with_fallback(base_url, browser=browser, use_browser_fallback=True)
    if not html:
        schedule_logs.append(f"[{source_name.upper()}] HTTP {status} (eventi=0)")
        return []

    parsed = parse_italian_article_schedule(html, source_name, now_rome)
    if parsed:
        schedule_logs.append(f"[{source_name.upper()}] HTTP {status} (eventi={len(parsed)})")
        return parsed

    try:
        soup = BeautifulSoup(html, "html.parser")
        today_keywords = ("oggi", "stasera", "diretta", "palinsesto", "guida tv", "programma", "sky sport", "sport")
        for a in soup.find_all("a", href=True)[:35]:
            txt = clean(a.get_text(" ", strip=True))
            href = a["href"].strip()
            if not href or href.startswith("#") or "javascript:" in href.lower():
                continue
            if any(k in txt.lower() for k in today_keywords) and detect_heading_day_status(txt, now_rome) != "other":
                art_url = urljoin(base_url, href)
                st_art, html_art = fetch_html_with_fallback(art_url, browser=browser, use_browser_fallback=True)
                if html_art:
                    art_events = parse_italian_article_schedule(html_art, source_name, now_rome)
                    if art_events:
                        schedule_logs.append(f"[{source_name.upper()}] '{txt[:55]}' -> HTTP {st_art} (eventi={len(art_events)})")
                        return art_events
    except Exception:
        pass

    schedule_logs.append(f"[{source_name.upper()}] HTTP {status} (eventi=0)")
    return []


def fetch_today_sports_events(
    now_rome: datetime,
    schedule_logs: list,
    browser=None,
    vavoo_lookup: dict | None = None,
) -> list:
    events = []
    log_step("Palinsesto: OA Sport")
    events.extend(fetch_oasport_events(now_rome, schedule_logs, browser=browser))

    log_step("Palinsesto: Superscommesse")
    st_sc, html_sc = fetch_html_with_fallback(SUPERSCOMMESSE_URL, browser=browser, use_browser_fallback=True)
    if html_sc:
        sc_events = parse_italian_article_schedule(html_sc, "Superscommesse", now_rome)
        events.extend(sc_events)
        schedule_logs.append(f"[SUPERSCOMMESSE] HTTP {st_sc} (eventi={len(sc_events)})")
    else:
        schedule_logs.append(f"[SUPERSCOMMESSE] HTTP {st_sc} (eventi=0)")

    log_step("Palinsesto: Goal.com IT (Risultati Live + Streaming TV)")
    events.extend(fetch_goal_events_interactive(now_rome, schedule_logs, browser=browser))

    for src_name, src_url in EXTRA_SPORT_SOURCES:
        log_step(f"Palinsesto: {src_name}")
        events.extend(fetch_extra_sport_source(src_name, src_url, now_rome, schedule_logs, browser=browser))

    log_step("Palinsesto: Diretta.it Dettagli e Emittenti TV")
    events.extend(
        fetch_diretta_events_and_tv(
            now_rome,
            schedule_logs,
            browser=browser,
            vavoo_lookup=vavoo_lookup,
        )
    )

    deduped = []
    seen_ev = set()
    for ev in events:
        if not is_valid_event_title(ev["title"]):
            continue
        teams = extract_teams(ev["title"])
        if teams:
            t_pair = tuple(sorted([normalize_team_key(teams[0]), normalize_team_key(teams[1])]))
            norm_title = f"{t_pair[0]} vs {t_pair[1]}"
        else:
            norm_title = re.sub(r"[^a-z0-9]+", " ", _strip_emoji_and_accents(ev["title"]).lower()).strip()
        norm_ch = normalize_channel_key(ev["channel"])
        k = (ev["time"], norm_title, norm_ch)
        if not norm_title or k in seen_ev:
            continue
        seen_ev.add(k)
        deduped.append(ev)

    return deduped


def build_vavoo_lookup(vavoo_channels: list) -> dict:
    lookup = {}
    for ch in vavoo_channels:
        key = normalize_channel_key(ch["name"])
        if key:
            lookup.setdefault(key, []).append(ch)
    return lookup


def match_vavoo_channels(tv_channel: str, vavoo_lookup: dict) -> list:
    key = normalize_channel_key(tv_channel)
    if not key:
        return []
    if key in vavoo_lookup:
        return vavoo_lookup[key][:MAX_STREAMS_PER_EVENT]

    if re.match(r"^sky sport 25\d$", key):
        out = []
        for fb in ("sky sport calcio", "sky sport uno", "sky sport arena"):
            if fb in vavoo_lookup:
                out.extend(vavoo_lookup[fb][:2])
        return out[:MAX_STREAMS_PER_EVENT]

    if key.startswith("dazn"):
        out = []
        for exact_fb in ("dazn 1", "dazn", "dazn 2"):
            if exact_fb in vavoo_lookup:
                out.extend(vavoo_lookup[exact_fb][:2])
        return out[:MAX_STREAMS_PER_EVENT]

    if key in ("sky sport", "now tv", "sky go italia", "sky sport 4k"):
        out = []
        for fb in ("sky sport uno", "sky sport calcio", "sky sport 24"):
            if fb in vavoo_lookup:
                out.extend(vavoo_lookup[fb][:2])
        return out[:MAX_STREAMS_PER_EVENT]

    return []


def is_it_url(url: str) -> bool:
    u = unquote(url).lower()
    return "channels.json" in u and ("filter[group]=italy" in u or "group=italy" in u)


def is_it_group(val) -> bool:
    if not val:
        return True
    g = str(val).strip().lower()
    return g in ("italy", "italia", "it", "ita") or "italy" in g or "italia" in g


def extract_stream_id(url: str) -> str:
    m = re.search(r"/play/(\d+)", url)
    return f"play:{m.group(1)}" if m else url.strip().rstrip("/").lower()


def get_urls(obj: dict) -> list:
    out = []
    for k in ("url", "stream", "stream_url", "link", "m3u8", "hls", "src", "source", "play_url", "file"):
        v = obj.get(k)
        if isinstance(v, str) and v.startswith("http"):
            out.append(v.strip())
    for k in ("streams", "sources", "links", "urls", "servers"):
        v = obj.get(k)
        if isinstance(v, list):
            for e in v:
                if isinstance(e, str) and e.startswith("http"):
                    out.append(e.strip())
                elif isinstance(e, dict):
                    for sk in ("url", "stream", "stream_url", "link", "m3u8", "hls", "src", "source", "file"):
                        sv = e.get(sk)
                        if isinstance(sv, str) and sv.startswith("http"):
                            out.append(sv.strip())
                            break
    return out


def parse_json(obj, results):
    if isinstance(obj, list):
        for item in obj:
            parse_json(item, results)
    elif isinstance(obj, dict):
        grp = (
            obj.get("country") or obj.get("group") or obj.get("group_title")
            or obj.get("groupTitle") or obj.get("category")
        )
        if grp and not is_it_group(grp):
            return
        name = obj.get("name") or obj.get("title") or obj.get("channel") or obj.get("label")
        logo = obj.get("logo") or obj.get("poster") or obj.get("image") or obj.get("icon") or ""
        if isinstance(name, str) and name.strip():
            for u in get_urls(obj):
                results.append({"name": name.strip(), "url": u, "logo": logo if isinstance(logo, str) else ""})
        for v in obj.values():
            if isinstance(v, (dict, list)):
                parse_json(v, results)


def extract_total(data) -> int | None:
    if not isinstance(data, dict):
        return None
    for c in (data, data.get("meta"), data.get("pagination"), data.get("paging")):
        if not isinstance(c, dict):
            continue
        for k in ("total", "totalCount", "total_count", "count", "totalItems", "total_items"):
            v = c.get(k)
            if isinstance(v, int) and v > 0:
                return v
            if isinstance(v, str) and v.isdigit() and int(v) > 0:
                return int(v)
    return None


def get_query_param(url: str, key: str) -> str:
    for k, v in parse_qsl(urlsplit(url).query, keep_blank_values=True):
        if k.lower() == key.lower():
            return v
    return ""


def with_query_param(url: str, key: str, value: str) -> str:
    parts = urlsplit(url)
    qs = [(k, v) for k, v in parse_qsl(parts.query, keep_blank_values=True) if k.lower() != key.lower()]
    qs.append((key, str(value)))
    return urlunsplit((parts.scheme, parts.netloc, parts.path, urlencode(qs), parts.fragment))


def _category_rank(category_name: str) -> int:
    try:
        return CATEGORY_PRIORITY_ORDER.index(category_name)
    except ValueError:
        return len(CATEGORY_PRIORITY_ORDER)


def main():
    now_rome = datetime.now(ROME_TZ)
    unique, seen_urls, seen_stream_ids, seen_name_urls = [], set(), set(), set()
    raw_count = 0
    duplicates_log, logs, schedule_logs, errors = [], [], [], []
    captured_urls, processed_urls, fetched_cursors, pending_cursors = [], set(), set(), []
    api_total = None
    no_more_data = False
    today_events = []

    log_step("Caricamento loghi EPG...")
    logos_map = load_logos_map()
    log_step(f"Loghi caricati: {len(logos_map)}")

    def add_channels(batch: list, source_tag: str) -> tuple[int, int]:
        nonlocal raw_count
        added = dups = 0
        for ch in batch:
            raw_count += 1
            n = format_vavoo_channel_name(ch["name"]) or clean(ch["name"])
            u = ch["url"].strip()
            sid = extract_stream_id(u)
            key_nu = (n.lower(), u.lower())

            if u.lower() in seen_urls or sid in seen_stream_ids or key_nu in seen_name_urls:
                dups += 1
                if len(duplicates_log) < 50:
                    duplicates_log.append(f"[{source_tag}] {n} -> {u}")
                continue

            seen_urls.add(u.lower())
            seen_stream_ids.add(sid)
            seen_name_urls.add(key_nu)
            unique.append({"name": n, "url": u, "logo": find_channel_logo(n, logos_map, clean(ch["logo"]))})
            added += 1
        return added, dups

    def process_payload(status_label: str, url: str, raw_text: str):
        nonlocal api_total, no_more_data
        norm_url = url.strip()
        if norm_url in processed_urls:
            return
        processed_urls.add(norm_url)

        cur = get_query_param(norm_url, "cursor")
        if cur:
            fetched_cursors.add(str(cur))

        data = json.loads(raw_text)
        tot = extract_total(data)
        if tot and (api_total is None or tot > api_total):
            api_total = tot

        batch = []
        parse_json(data, batch)
        added, dups = add_channels(batch, status_label)

        nxt = data.get("nextCursor") if isinstance(data, dict) else None
        logs.append(f"[{status_label}] (+{added} nuovi, {dups} doppioni, totale={len(unique)}, nextCursor={nxt}) {norm_url}")

        if len(batch) == 0 or added == 0:
            no_more_data = True
            pending_cursors.clear()
            return

        if api_total is not None and len(unique) >= api_total:
            no_more_data = True
            pending_cursors.clear()
            return

        if nxt is not None and str(nxt).strip() != "":
            nxt_s = str(nxt).strip()
            if nxt_s not in fetched_cursors and nxt_s not in pending_cursors:
                pending_cursors.append(nxt_s)
        else:
            no_more_data = True

    browser = None
    try:
        with sync_playwright() as p:
            log_step("Avvio Chromium Playwright...")
            browser = p.chromium.launch(
                headless=True,
                args=["--no-sandbox", "--disable-dev-shm-usage", "--disable-blink-features=AutomationControlled"],
            )
            page = browser.new_page(locale="it-IT", viewport={"width": 1280, "height": 900})
            page.set_default_timeout(15000)

            def on_resp(res):
                if is_it_url(res.url):
                    captured_urls.append(res.url)
                    try:
                        process_payload(str(res.status), res.url, res.text())
                    except Exception as e:
                        logs.append(f"[{res.status}] {res.url}")
                        errors.append(f"JSON parse: {e}")

            page.on("response", on_resp)
            log_step(f"Apertura {TARGET_URL}...")
            page.goto(TARGET_URL, wait_until="domcontentloaded", timeout=25000)
            page.wait_for_timeout(2000)

            selects = page.locator("select")
            for i in range(selects.count()):
                sel = selects.nth(i)
                if "Italy" in sel.inner_text():
                    sel.select_option(label="Italy")
                    page.wait_for_timeout(1500)
                    break

            idle_scrolls = 0
            for _ in range(14):
                if no_more_data or (api_total is not None and len(unique) >= api_total):
                    break
                before_scroll = len(unique)
                at_bottom = page.evaluate("""() => {
                    window.scrollTo(0, document.body.scrollHeight);
                    let bottomReached = (window.innerHeight + window.scrollY) >= (document.body.scrollHeight - 10);
                    document.querySelectorAll('*').forEach(el => {
                        if (el.scrollHeight > el.clientHeight + 20) {
                            el.scrollTop = el.scrollHeight;
                            if (el.scrollTop + el.clientHeight < el.scrollHeight - 10) {
                                bottomReached = false;
                            }
                        }
                    });
                    return bottomReached;
                }""")
                page.keyboard.press("End")
                page.wait_for_timeout(700)

                if len(unique) == before_scroll:
                    idle_scrolls += 1
                    if at_bottom or idle_scrolls >= 2:
                        break
                else:
                    idle_scrolls = 0

            base_url = (
                captured_urls[0] if captured_urls
                else "/live/catalog/live/channels.json?region=IT&language=it&sort=trending&filter%5Bgroup%5D=Italy"
            )
            if not unique:
                raw = page.evaluate("async (u) => (await fetch(u)).text()", base_url)
                if raw:
                    process_payload("FETCH", base_url, raw)

            steps = 0
            while pending_cursors and not no_more_data and steps < 15:
                if api_total is not None and len(unique) >= api_total:
                    break
                cur = pending_cursors.pop(0)
                if cur in fetched_cursors:
                    continue
                steps += 1
                next_url = with_query_param(base_url, "cursor", cur)
                raw = page.evaluate(
                    "async (u) => { const r = await fetch(u); return r.ok ? await r.text() : ''; }",
                    next_url,
                )
                if not raw:
                    break
                process_payload(f"CURSOR={cur}", next_url, raw)

            log_step(f"Canali Vavoo raccolti: {len(unique)}. Avvio raccolta palinsesti sportivi...")
            vavoo_lookup_pre = build_vavoo_lookup(unique)
            today_events = fetch_today_sports_events(
                now_rome,
                schedule_logs,
                browser=browser,
                vavoo_lookup=vavoo_lookup_pre,
            )
    except Exception:
        errors.append(traceback.format_exc())
    finally:
        if browser is not None:
            try:
                browser.close()
            except Exception:
                pass

    log_step(f"Eventi sportivi oggi: {len(today_events)}. Generazione picon e file {OUTPUT_FILE}...")
    vavoo_lookup = build_vavoo_lookup(unique)
    live_sport_entries, seen_live_slots, grouped_matches = [], set(), {}
    event_stream_counts: dict[tuple[str, str], int] = {}
    event_seen_canon_ch: dict[tuple[str, str], set[str]] = {}

    for ev in today_events:
        matched_channels = match_vavoo_channels(ev["channel"], vavoo_lookup)
        if not matched_channels:
            continue

        time_prefix = f"{ev['time']} " if ev["time"] else ""
        dt = ev.get("dt")
        base_sort = (dt.hour + 24 if dt.hour < 3 else dt.hour, dt.minute) if dt else (99, 99)
        teams = extract_teams(ev["title"])
        if teams:
            t_pair = tuple(sorted([normalize_team_key(teams[0]), normalize_team_key(teams[1])]))
            norm_ev_key = f"{t_pair[0]} vs {t_pair[1]}"
        else:
            norm_ev_key = re.sub(r"[^a-z0-9]+", " ", _strip_emoji_and_accents(ev["title"]).lower()).strip()

        ev_quota_key = (ev["time"], norm_ev_key)
        category = detect_sport_category(ev["title"], ev["channel"])
        cat_rank = _category_rank(category)

        if GROUP_SAME_MATCH_IN_ONE_ENTRY:
            entry = grouped_matches.setdefault(
                ev_quota_key,
                {
                    "sort_key": (cat_rank, *base_sort, ev["title"].lower()),
                    "time": ev["time"],
                    "title": ev["title"],
                    "group": category,
                    "raw_ch_name": matched_channels[0]["name"],
                    "fallback_logo": find_channel_logo(matched_channels[0]["name"], logos_map, matched_channels[0]["logo"]),
                    "url": matched_channels[0]["url"],
                    "channels": [],
                    "seen_ch": set(),
                },
            )
            for vch in matched_channels:
                if len(entry["channels"]) >= MAX_STREAMS_PER_EVENT:
                    break
                ch_disp = format_channel_inside_parens(vch["name"])
                if ch_disp and ch_disp.lower() not in entry["seen_ch"]:
                    entry["seen_ch"].add(ch_disp.lower())
                    entry["channels"].append(ch_disp)
        else:
            seen_ch_for_ev = event_seen_canon_ch.setdefault(ev_quota_key, set())
            for vch in matched_channels:
                if event_stream_counts.get(ev_quota_key, 0) >= MAX_STREAMS_PER_EVENT:
                    break
                ch_disp = format_channel_inside_parens(vch["name"])
                canon_ch = normalize_channel_key(ch_disp) or ch_disp.lower()
                if canon_ch in seen_ch_for_ev:
                    continue

                label = clean(f"{time_prefix}{ev['title']} ({ch_disp})")
                slot_key = (ev["time"], norm_ev_key, vch["url"].lower())
                if slot_key in seen_live_slots:
                    continue
                seen_live_slots.add(slot_key)
                seen_ch_for_ev.add(canon_ch)
                event_stream_counts[ev_quota_key] = event_stream_counts.get(ev_quota_key, 0) + 1

                channel_logo = find_channel_logo(vch["name"], logos_map, vch["logo"])
                logo_url = get_event_logo(
                    ev["title"],
                    channel_name=vch["name"],
                    time_str=ev["time"],
                    fallback_logo=channel_logo,
                )
                fname = logo_url.rsplit("/", 1)[-1] if logo_url else ""
                badge_info = _LAST_BADGE_META.get(fname, "")

                sort_key = (cat_rank, *base_sort, label.lower())
                live_sport_entries.append({
                    "sort_key": sort_key,
                    "group": category,
                    "name": label,
                    "logo": logo_url,
                    "url": vch["url"],
                    "badge_info": badge_info,
                })

    if GROUP_SAME_MATCH_IN_ONE_ENTRY:
        for item in grouped_matches.values():
            ch_list_str = " / ".join(item["channels"][:MAX_STREAMS_PER_EVENT])
            t_pref = f"{item['time']} " if item["time"] else ""
            label = clean(f"{t_pref}{item['title']} ({ch_list_str})")
            logo_url = get_event_logo(
                item["title"],
                channel_name=item["raw_ch_name"],
                time_str=item["time"],
                fallback_logo=item["fallback_logo"],
            )
            fname = logo_url.rsplit("/", 1)[-1] if logo_url else ""
            live_sport_entries.append({
                "sort_key": item["sort_key"],
                "group": item["group"],
                "name": label,
                "logo": logo_url,
                "url": item["url"],
                "badge_info": _LAST_BADGE_META.get(fname, ""),
            })

    live_sport_entries.sort(key=lambda x: x["sort_key"])

    nl = chr(10)
    m3u = ["#EXTM3U"]
    for item in live_sport_entries:
        m3u.append(f'#EXTINF:-1 tvg-name="{item["name"]}" tvg-logo="{item["logo"]}" group-title="{item["group"]}",{item["name"]}')
        m3u.append(item["url"])
    for ch in unique:
        m3u.append(f'#EXTINF:-1 tvg-name="{ch["name"]}" tvg-logo="{ch["logo"]}" group-title="Italy",{ch["name"]}')
        m3u.append(ch["url"])

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        f.write(nl.join(m3u) + nl)

    logos_assigned_live = sum(1 for e in live_sport_entries if e["logo"])
    dbg = [
        f"ORA SCANSIONE (IT): {now_rome.strftime('%Y-%m-%d %H:%M')}",
        f"CANALI ITALIANI UNICI ESTRATTI: {len(unique)} | LOGHI IN DIZIONARIO: {len(logos_map)}",
        f"TOTALE GREZZO LETTO: {raw_count} | DOPPIONI RIMOSSI: {raw_count - len(unique)}",
        f"EVENTI SPORTIVI RILEVATI OGGI: {len(today_events)} | ABBINATI A VAVOO: {len(live_sport_entries)} (con logo: {logos_assigned_live})",
    ]
    if api_total is not None:
        dbg.append(f"TOTALE DICHIARATO DAL SITO/API: {api_total}")
    dbg += ["--- FONTI PALINSESTO SPORT ---"] + (schedule_logs or ["Nessun log palinsesto"])
    dbg += ["--- EVENTI LIVE VAVOO (OGGI) ---"]
    dbg += [
        f"  - [{e['group']}] {e['name']} [LOGO: {e['logo'] or 'NO'}] ({e['badge_info']}) -> {e['url']}"
        for e in live_sport_entries
    ] or ["  Nessun evento sportivo abbinato"]
    dbg += ["--- ENDPOINT ---"] + logs
    dbg += ["--- DOPPIONI RIMOSSI (primi 50) ---"] + (duplicates_log or ["Nessun doppione trovato"])
    if errors:
        dbg += ["--- ERRORI ---"] + errors

    with open(DEBUG_FILE, "w", encoding="utf-8") as f:
        f.write(nl.join(dbg) + nl)
    log_step("Completato.")


if __name__ == "__main__":
    main()
