import os
import re
import traceback
from urllib.parse import urljoin, urlparse, parse_qs, urlencode, urlunparse, quote
from playwright.sync_api import sync_playwright

# Rimane vuoto nel repository pubblico per non esporre il tuo dominio EasyProxy.
# Opzionale: puoi impostarlo come GitHub Secret privato chiamato EASYPROXY_URL.
EASYPROXY_URL = os.environ.get("EASYPROXY_URL", "").strip()

MIRROR_INDEX_URL = "https://ntvx.link"
DEFAULT_DOMAINS = [
    "https://ntvs.cx",
    "https://ntv.cx",
    "https://ntv.st",
    "https://ntvstream.cx",
]

OUTPUT_FILE = "ntvs.m3u"
DEBUG_FILE = "debug_ntvs.txt"

DEFAULT_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
    " (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)

# Canali 24/7 italiani su Phoenix
ITALIAN_DOMESTIC_CHANNELS = (
    "rai 1", "rai 2", "rai 3", "rai 4", "rai 5", "rai1", "rai2", "rai3",
    "rai sport", "rai news", "rai movie", "rai premium", "rai gulp", "rai yoyo",
    "canale 5", "italia 1", "italia 2", "rete 4", "la7", "la 7", "tv8", "nove",
    "mediaset", "iris", "boing", "cartoonito", "focus", "real time", "dmax",
    "giallo", "top crime", "cielo", "tgcom24", "twentyseven", "20 mediaset",
    "cine34", "la5", "sportitalia", "supertennis", "sky sport", "sky cinema",
    "sky calcio", "sky serie", "sky uno", "zona dazn", "dazn it",
)

# Eventi e squadre italiane
ITALIAN_EVENT_KEYWORDS = (
    "serie a", "seriea", "serie b", "serieb", "serie c", "coppa italia",
    "supercoppa", "italy", "italia", "italian", "azzurri",
    "juventus", "inter milan", "fc inter", "internazionale", "ac milan", "milan",
    "napoli", "as roma", "roma", "lazio", "atalanta", "fiorentina", "bologna",
    "torino", "udinese", "genoa", "cagliari", "empoli", "lecce", "parma",
    "verona", "hellas", "monza", "venezia", "como", "sassuolo", "sampdoria",
    "palermo", "bari", "brescia", "union brescia", "cremonese", "spezia",
    "pisa", "salernitana", "frosinone", "catanzaro", "modena", "cesena",
    "reggiana", "mantova", "carrarese", "juve stabia", "cittadella",
    "cosenza", "sudtirol", "südtirol", "carpi", "trento", "perugia",
    "pescara", "ravenna", "arezzo", "virtus entella", "avellino", "novara",
    "folgore caratese", "alcione", "dolomiti bellunesi", "monopoli", "giugliano",
    "potenza", "gubbio", "sambenedettese", "pergolettese", "desenzano",
    "vis pesaro", "vado", "arzignano",
    "lega basket", "olimpia milano", "virtus bologna", "reyer venezia",
    "bc roma", "maxima roma", "napoli basket", "pallacanestro",
    "formula 1", "f1", "ferrari", "monza gp", "imola", "gran premio",
    "motogp", "ducati", "mugello", "misano", "bagnaia",
    "sinner", "musetti", "paolini", "berrettini", "internazionali",
)

INTERNATIONAL_IT_BROADCAST_EVENTS = (
    "champions league", "europa league", "conference league", "nations league",
    "world cup", "davis cup", "six nations", "sei nazioni",
)

FOREIGN_MARKERS = {
    "en", "eng", "uk", "usa", "us", "ca", "canada",
    "es", "esp", "spain", "latam", "mx", "mexico", "arg", "argentina",
    "br", "bra", "brazil", "chi", "col", "uru", "per", "ven", "ecu",
    "de", "ger", "germany", "at", "austria", "ch",
    "fr", "fra", "france",
    "pt", "por", "portugal",
    "nl", "dutch", "be", "belgium",
    "pl", "pol", "poland",
    "tr", "tur", "turkey",
    "ar", "ara", "arabic",
    "ru", "rus", "russia",
    "gr", "greece", "cy", "cyprus",
    "ro", "romania", "bg", "bulgaria",
    "rs", "serbia", "hr", "croatia",
    "cz", "czech", "sk", "slovakia", "hu", "hungary",
    "se", "sweden", "no", "norway", "dk", "denmark",
    "il", "israel",
}

FOREIGN_BROADCASTER_SUBSTRINGS = (
    "paramount", "tnt sports", "cbs sports", "nbc", "fox soccer", "fox sports",
    "astro", "arena sport", "arena 1", "arena 2", "arena 3", "digi sport",
    "prima sport", "ziggo", "max sport", "telemundo", "supersport", "sport tv",
    "polsat", "eleven sport", "cytavision", "magentasport", "tv2 sport",
    "tv4", "srf", "das erste", "tvp", "ct sport", "rtvs", "m+ ", "espn",
    "dazn1 de", "dazn2 de", "dazn 1 de", "dazn 2 de", "dazn laliga",
    "sky sports premier", "sky sports main", "sky sports cricket",
    "sky sports+", "sky sports plus", "sky sports news", "sky sports f1",
    "sky sports football", "sky sports arena", "sky sports action",
    "sky sport bundesliga", "sky sport austria", "sky sport top event",
    "event sd stream", "backup stream", "stream sd", "stream hd",
)

ITALIAN_SOURCE_TOKENS = {
    "italy", "italia", "italian", "it", "ita", "seriea", "serieb",
    "rai", "mediaset", "sportitalia", "supertennis",
}

ITALIAN_SOURCE_SUBSTRINGS = (
    "dazn it", "dazn italia", "zona dazn", "zona serie b",
    "sky sport", "eurosport 1 italy", "eurosport 2 italy",
    "rai sport", "rai 1", "rai 2", "rai 3", "🇮🇹",
)

BADGE_NOISE = {
    "today", "live", "tomorrow", "winter sports", "all soccer events",
    "football", "basketball", "american football", "cricket", "tennis",
}


def clean_str(val: str) -> str:
    return re.sub(r"\s+", " ", str(val or "")).replace('"', "").replace(",", " ").strip()


def normalize_vs_spacing(text: str) -> str:
    t = re.sub(r"(?<=[a-zA-Z0-9\)])vs\.?(?=[A-Z0-9\(])", " vs. ", text) t = re.sub(r"\s+vs\.?\s+", " vs. ", t, flags=re.IGNORECASE) return re.sub(r"\s+", " ", t).strip()   def format_output_url(ntv_page_url: str) -> str: """ Se EASYPROXY_URL non è impostato (default pubblico), restituisce l'URL pulito della pagina sorgente NTV pronto per l'estrattore 'ntv' di EasyProxy. """ proxy_base = EASYPROXY_URL.rstrip("/") if not proxy_base: return ntv_page_url return f"{proxy_base}/extractor/video?host=ntv&d={quote(ntv_page_url, safe='')}"   def check_domain_alive(page, base_url: str) -> bool: try: resp = page.goto(f"{base_url}/channels", wait_until="domcontentloaded", timeout=15000) if not resp or resp.status >= 400: return False page.wait_for_timeout(1200) return page.locator("a[href*='/channel/'], a[href*='/matches']").count() > 0 except Exception: return False   def fetch_online_mirrors_from_index(page) -> list: discovered = [] try: resp = page.goto(MIRROR_INDEX_URL, wait_until="domcontentloaded", timeout=15000) if not resp or resp.status >= 400: return discovered page.wait_for_timeout(1000) raw_domains = page.evaluate("""() => { const out = []; const text = document.body ? document.body.innerText : ''; const lines = text.split('\\n').map(l => l.trim()).filter(Boolean); for (let i = 0; i < lines.length; i++) { const m = lines[i].match(/^([a-z0-9-]+\\.[a-z]{2,})$/i); if (m) { const context = (lines[i] + ' ' + (lines[i + 1] \vert{}\vert{} '')).toLowerCase(); if (context.includes('online')) { out.push('https://' + m[1].toLowerCase()); } } } return out; }""") for d in raw_domains: if d not in discovered: discovered.append(d) except Exception: pass return discovered   def resolve_working_base_url(page, debug_logs: list) -> str: primary = DEFAULT_DOMAINS[0] if check_domain_alive(page, primary): debug_logs.append(f"DOMINIO ATTIVO: {primary} (principale)") return primary      debug_logs.append(f"DOMINIO PRINCIPALE NON RAGGIUNGIBILE ({primary}), controllo mirror su {MIRROR_INDEX_URL}...") candidates = [] for d in fetch_online_mirrors_from_index(page) + DEFAULT_DOMAINS[1:]: if d not in candidates and d != primary: candidates.append(d)      for candidate in candidates: if check_domain_alive(page, candidate): debug_logs.append(f"DOMINIO ATTIVO (FALLBACK): {candidate}") return candidate      debug_logs.append(f"NESSUN MIRROR RISPONDE, uso fallback predefinito: {primary}") return primary   def normalize_channel_url(base_url: str, raw_url: str = "", ch_id: str = "") -> str: m = re.search(r"/channel/([^/]+)/(\d+)", raw_url) if m: return f"{base_url}/channel/{m.group(1)}/{m.group(2)}" if ch_id and str(ch_id).isdigit(): return f"{base_url}/channel/phoenix/{ch_id}" if raw_url.startswith("http"): return raw_url.strip() return ""   def is_italian_channel(name: str, context_text: str = "") -> bool: name_low = name.lower() full_low = f"{name} {context_text}".lower() tokens = set(re.split(r"[\s\-_\[\]\(\)|:,/]+", name_low))

    has_explicit_it = "🇮🇹" in full_low or bool({"italy", "italia", "italian", "it", "ita"} & tokens)

    if not has_explicit_it:
        if tokens & FOREIGN_MARKERS:
            return False
        if any(sub in name_low for sub in FOREIGN_BROADCASTER_SUBSTRINGS):
            return False

    if has_explicit_it:
        return True

    return any(brand in name_low for brand in ITALIAN_DOMESTIC_CHANNELS)


def is_italian_event(title: str, meta: str = "") -> bool:
    full_low = normalize_vs_spacing(f"{title} {meta}").lower()

    if re.search(r"\b(italy|italia)\s*\([^)]+\)\s*vs\.?\s*[a-z]+\s*\([^)]+\)", full_low):
        return False

    tokens = set(re.split(r"[\s\-_\[\]\(\)|:,/]+", full_low))
    if "🇮🇹" in full_low or ({"italy", "italia", "italian", "it", "ita", "seriea"} & tokens):
        return True

    for kw in ITALIAN_EVENT_KEYWORDS:
        if re.search(rf"\b{re.escape(kw)}\b", full_low):
            return True

    return False


def is_international_broadcast_event(title: str, meta: str = "") -> bool:
    full_low = f"{title} {meta}".lower()
    return any(kw in full_low for kw in INTERNATIONAL_IT_BROADCAST_EVENTS)


def classify_source(source_label: str, event_is_italian: bool, server_name: str) -> bool:
    low = source_label.lower()
    tokens = set(re.split(r"[\s\-_\[\]\(\)|:,/]+", low))

    if tokens & FOREIGN_MARKERS:
        return False
    if any(sub in low for sub in FOREIGN_BROADCASTER_SUBSTRINGS):
        return False

    has_italian_tag = (
        bool(ITALIAN_SOURCE_TOKENS & tokens)
        or any(sub in low for sub in ITALIAN_SOURCE_SUBSTRINGS)
    )
    if has_italian_tag:
        return True

    if server_name == "phoenix":
        return False

    return event_is_italian


def build_source_url(base_event_url: str, source_idx: int) -> str:
    parsed = urlparse(base_event_url)
    qs = parse_qs(parsed.query)
    qs["source"] = [str(source_idx)]
    new_query = urlencode(qs, doseq=True)
    return urlunparse(parsed._replace(query=new_query, fragment=""))


def extract_json_channels(obj, base_url: str, results: list):
    if isinstance(obj, list):
        for item in obj:
            extract_json_channels(item, base_url, results)
    elif isinstance(obj, dict):
        name = obj.get("name") or obj.get("title") or obj.get("channel_name")
        ch_id = obj.get("id") or obj.get("channel_id")
        raw_url = str(obj.get("url") or obj.get("link") or obj.get("stream") or obj.get("m3u8") or "")
        country = str(obj.get("country") or obj.get("code") or obj.get("category") or obj.get("group") or "")
        logo = str(obj.get("logo") or obj.get("image") or obj.get("icon") or "")

        if isinstance(name, str) and name.strip() and ("/channel/" in raw_url or ch_id):
            resolved_url = normalize_channel_url(
                base_url,
                urljoin(base_url, raw_url) if raw_url else "",
                str(ch_id) if ch_id else "",
            )
            if resolved_url:
                results.append({
                    "name": clean_str(name),
                    "url": resolved_url,
                    "context": clean_str(country),
                    "logo": clean_str(logo),
                })

        for v in obj.values():
            if isinstance(v, (dict, list)):
                extract_json_channels(v, base_url, results)


def collect_247_channels(page, base_url: str, errors: list) -> list:
    raw_channels = []
    channels_url = f"{base_url}/channels"

    def on_json_response(resp):
        u = resp.url
        try:
            ct = resp.headers.get("content-type", "").lower()
            if "json" in ct or "api" in u.lower():
                extract_json_channels(resp.json(), base_url, raw_channels)
        except Exception:
            pass

    page.on("response", on_json_response)

    def collect_dom():
        items = page.evaluate("""() => {
            const out = [];
            document.querySelectorAll('a[href*="/channel/"]').forEach(a => {
                const href = a.getAttribute('href') || '';
                const text = (a.innerText || a.getAttribute('title') || '').trim();
                const img = a.querySelector('img');
                const logo = img ? (img.src || '') : '';
                out.push({ href, text, logo });
            });
            return out;
        }""")

        for item in items:
            full_url = normalize_channel_url(base_url, urljoin(base_url, item["href"]))
            name = item["text"].split("\n")[0].strip()
            if full_url and name:
                raw_channels.append({
                    "name": clean_str(name),
                    "url": full_url,
                    "context": "",
                    "logo": clean_str(item["logo"]),
                })

    if not page.url.startswith(channels_url):
        page.goto(channels_url, wait_until="domcontentloaded", timeout=35000)
        page.wait_for_timeout(2000)

    for _ in range(4):
        collect_dom()
        page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
        page.wait_for_timeout(600)

    search_box = page.locator(
        "input[type='search'], input[placeholder*='search'
