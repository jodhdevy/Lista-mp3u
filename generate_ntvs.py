import re
import time
import traceback
from urllib.parse import urljoin, urlparse, parse_qs, urlencode, urlunparse
from playwright.sync_api import sync_playwright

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

BLOCKED_STREAM_HOSTS = (
    "jwpltx.com",
    "google-analytics.com",
    "googletagmanager.com",
    "doubleclick.net",
    "googlesyndication.com",
    "histats.com",
    "mc.yandex.ru",
)


def clean_str(val: str) -> str:
    return re.sub(r"\s+", " ", str(val or "")).replace('"', "").replace(",", " ").strip()


def normalize_vs_spacing(text: str) -> str:
    t = re.sub(r"(?<=[a-zA-Z0-9\)])vs\.?(?=[A-Z0-9\(])", " vs. ", text)
    t = re.sub(r"\s+vs\.?\s+", " vs. ", t, flags=re.IGNORECASE)
    return re.sub(r"\s+", " ", t).strip()


def is_valid_stream_url(url: str) -> bool:
    """Verifica che il percorso URL termini realmente in .m3u8 e non sia un tracker."""
    try:
        parsed = urlparse(url)
    except Exception:
        return False

    if parsed.scheme not in ("http", "https"):
        return False

    host = (parsed.netloc or "").lower()
    if any(bad_host in host for bad_host in BLOCKED_STREAM_HOSTS):
        return False

    path_low = (parsed.path or "").lower()
    if not path_low.endswith(".m3u8"):
        return False

    if any(bad in path_low for bad in ("blank.m3u8", "empty.m3u8", "dummy.m3u8")):
        return False

    return True


def build_direct_url(m3u8_url: str, referer: str, origin: str, user_agent: str) -> str:
    """Costruisce l'URL diretto con header HTTP in coda (formato |Referer=...&Origin=...&User-Agent=...)."""
    header_parts = []
    if referer:
        header_parts.append(f"Referer={referer}")
    if origin:
        header_parts.append(f"Origin={origin}")
    if user_agent:
        header_parts.append(f"User-Agent={user_agent}")

    if not header_parts:
        return m3u8_url
    return f"{m3u8_url}|{'&'.join(header_parts)}"


def check_domain_alive(page, base_url: str) -> bool:
    try:
        resp = page.goto(f"{base_url}/channels", wait_until="domcontentloaded", timeout=15000)
        if not resp or resp.status >= 400:
            return False
        page.wait_for_timeout(1200)
        return page.locator("a[href*='/channel/'], a[href*='/matches']").count() > 0
    except Exception:
        return False


def fetch_online_mirrors_from_index(page) -> list:
    discovered = []
    try:
        resp = page.goto(MIRROR_INDEX_URL, wait_until="domcontentloaded", timeout=15000)
        if not resp or resp.status >= 400:
            return discovered
        page.wait_for_timeout(1000)
        raw_domains = page.evaluate("""() => {
            const out = [];
            const text = document.body ? document.body.innerText : '';
            const lines = text.split('\\n').map(l => l.trim()).filter(Boolean);
            for (let i = 0; i < lines.length; i++) {
                const m = lines[i].match(/^([a-z0-9-]+\\.[a-z]{2,})$/i);
                if (m) {
                    const context = (lines[i] + ' ' + (lines[i + 1] || '')).toLowerCase();
                    if (context.includes('online')) {
                        out.push('https://' + m[1].toLowerCase());
                    }
                }
            }
            return out;
        }""")
        for d in raw_domains:
            if d not in discovered:
                discovered.append(d)
    except Exception:
        pass
    return discovered


def resolve_working_base_url(page, debug_logs: list) -> str:
    primary = DEFAULT_DOMAINS[0]
    if check_domain_alive(page, primary):
        debug_logs.append(f"DOMINIO ATTIVO: {primary} (principale)")
        return primary

    debug_logs.append(f"DOMINIO PRINCIPALE NON RAGGIUNGIBILE ({primary}), controllo mirror su {MIRROR_INDEX_URL}...")
    candidates = []
    for d in fetch_online_mirrors_from_index(page) + DEFAULT_DOMAINS[1:]:
        if d not in candidates and d != primary:
            candidates.append(d)

    for candidate in candidates:
        if check_domain_alive(page, candidate):
            debug_logs.append(f"DOMINIO ATTIVO (FALLBACK): {candidate}")
            return candidate

    debug_logs.append(f"NESSUN MIRROR RISPONDE, uso fallback predefinito: {primary}")
    return primary


def normalize_channel_url(base_url: str, raw_url: str = "", ch_id: str = "") -> str:
    if ch_id and str(ch_id).isdigit():
        return f"{base_url}/channel/phoenix/{ch_id}"
    m = re.search(r"/channel/[^/]+/(\d+)", raw_url)
    if m:
        return f"{base_url}/channel/phoenix/{m.group(1)}"
    if raw_url.startswith("http"):
        return raw_url.strip()
    return ""


def is_italian_channel(name: str, context_text: str = "") -> bool:
    name_low = name.lower()
    full_low = f"{name} {context_text}".lower()
    tokens = set(re.split(r"[\s\-_\[\]\(\)|:,/]+", name_low))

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


def trigger_player_click(page):
    """Tenta di avviare il player sia nella pagina principale sia negli iframe interni."""
    try:
        play_btn = page.locator("button[aria-label*='play' i], .vjs-big-play-button, .jw-icon-display, svg").first
        if play_btn.count() > 0:
            play_btn.click(timeout=500, force=True)
    except Exception:
        pass

    for frame in page.frames:
        if frame == page.main_frame:
            continue
        f_url = (frame.url or "").lower()
        if not f_url or f_url == "about:blank" or any(x in f_url for x in ("discord", "google", "doubleclick")):
            continue
        try:
            frame.locator("body").click(timeout=500, force=True)
        except Exception:
            pass


def extract_stream_from_page(page, target_url: str, capture_state: dict, already_loaded: bool = False) -> dict | None:
    """
    Apre (o legge se già aperta) la pagina target_url isolando la cattura di rete
    per evitare che richieste tardive della pagina precedente contaminino quella attuale.
    """
    bucket = capture_state["bucket"]

    if already_loaded:
        if bucket:
            res = bucket[0]
            capture_state["active"] = False
            return res
        capture_state["active"] = True
    else:
        capture_state["active"] = False
        bucket.clear()
        try:
            page.goto(target_url, wait_until="domcontentloaded", timeout=22000)
        except Exception:
            return None
        # Svuota e riattiva solo dopo il commit della nuova pagina
        bucket.clear()
        capture_state["active"] = True

    deadline = time.time() + 2.5
    while time.time() < deadline:
        if bucket:
            res = bucket[0]
            capture_state["active"] = False
            return res
        page.wait_for_timeout(150)

    trigger_player_click(page)
    deadline = time.time() + 3.0
    while time.time() < deadline:
        if bucket:
            res = bucket[0]
            capture_state["active"] = False
            return res
        page.wait_for_timeout(150)

    capture_state["active"] = False
    return bucket[0] if bucket else None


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
            m = re.search(r"/channel/[^/]+/(\d+)", raw_url)
            resolved_id = str(ch_id) if (ch_id and str(ch_id).isdigit()) else (m.group(1) if m else "")
            if resolved_id:
                results.append({
                    "name": clean_str(name),
                    "url": f"{base_url}/channel/phoenix/{resolved_id}",
                    "context": clean_str(country),
                    "logo": clean_str(logo),
                })

        for v in obj.values():
            if isinstance(v, (dict, list)):
                extract_json_channels(v, base_url, results)


def collect_247_channel_list(page, base_url: str, errors: list) -> list:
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
        "input[type='search'], input[placeholder*='search' i], input[placeholder*='cerca' i], input[type='text']"
    ).first
    if search_box.count() > 0:
        for query in ("Italy", "Rai", "Sky", "Canale", "DAZN", "Mediaset"):
            try:
                search_box.fill("")
                search_box.fill(query)
                page.wait_for_timeout(1100)
                collect_dom()
            except Exception as e:
                errors.append(f"Ricerca 24/7 '{query}': {e}")

    page.remove_listener("response", on_json_response)

    unique = []
    seen = set()
    for ch in raw_channels:
        if ch["url"] and ch["url"] not in seen and ch["name"]:
            seen.add(ch["url"])
            if is_italian_channel(ch["name"], ch["context"]):
                unique.append(ch)

    unique.sort(key=lambda x: x["name"].lower())
    return unique


def extract_event_links_from_dom(page) -> list:
    return page.evaluate("""() => {
        const results = [];
        const seen = new Set();
        const excludedExact = new Set([
            '/', '/channels', '/discord', '/favorites', '/menu',
            '/multi-stream', '/safety', '/contact', '/terms', '/privacy', '/dmca',
            '/matches', '/matches/phoenix', '/matches/raptor',
            '/matches/falcon', '/matches/titan'
        ]);

        document.querySelectorAll('a[href]').forEach(a => {
            const rawHref = (a.getAttribute('href') || '').trim();
            if (!rawHref || rawHref === '#' || rawHref.startsWith('javascript:') || rawHref.startsWith('mailto:')) return;

            let parsed;
            try {
                parsed = new URL(rawHref, window.location.origin);
            } catch (e) {
                return;
            }

            if (parsed.origin !== window.location.origin) return;
            const path = parsed.pathname.replace(/\\/+$/, '') || '/';
            if (excludedExact.has(path.toLowerCase())) return;
            if (path.toLowerCase().startsWith('/channel/')) return;

            const rawText = (a.innerText || '').trim();
            if (!rawText || rawText.length < 3) return;
            if (seen.has(parsed.href)) return;
            seen.add(parsed.href);

            const lines = rawText.split('\\n').map(s => s.trim()).filter(Boolean);
            results.push({ href: parsed.href, lines });
        });
        return results;
    }""")


def parse_match_card(m: dict) -> dict:
    lines = m["lines"]
    time_str = ""
    title_parts = []

    for line in lines:
        low = line.lower()
        if re.match(r"^\d{1,2}:\d{2}$", line):
            time_str = line
        elif low in BADGE_NOISE or re.match(r"^(mon|tue|wed|thu|fri|sat|sun)\s+\d+", low):
            continue
        elif re.match(r"^\d+(\s*(streams?|sources?))?$", low):
            continue
        else:
            title_parts.append(normalize_vs_spacing(line))

    if len(title_parts) >= 2 and "vs" not in title_parts[0].lower():
        title = f"{title_parts[0]} vs. {title_parts[1]}"
        meta = " ".join(title_parts[2:])
    else:
        title = title_parts[0] if title_parts else normalize_vs_spacing(" ".join(lines))
        meta = " ".join(title_parts[1:]) if len(title_parts) > 1 else ""

    return {
        "time": time_str,
        "title": clean_str(title),
        "meta": clean_str(meta),
        "url": m["href"],
    }


def scrape_and_extract_live(page, base_url: str, capture_state: dict, debug_logs: list, errors: list) -> list:
    live_servers = [
        ("raptor", f"{base_url}/matches/raptor"),
        ("phoenix", f"{base_url}/matches/phoenix"),
        ("falcon", f"{base_url}/matches/falcon"),
        ("titan", f"{base_url}/matches/titan"),
    ]
    extracted_live = []
    seen_m3u8 = set()

    for server_name, server_url in live_servers:
        server_upper = server_name.upper()
        collected_by_url = {}

        try:
            capture_state["active"] = False
            page.goto(server_url, wait_until="domcontentloaded", timeout=30000)
            page.wait_for_timeout(2000)

            for _ in range(4):
                for item in extract_event_links_from_dom(page):
                    ev = parse_match_card(item)
                    collected_by_url[ev["url"]] = ev
                page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
                page.wait_for_timeout(500)

            search_box = page.locator(
                "input[placeholder*='search' i], input[type='search'], input[type='text']"
            ).first
            if search_box.count() > 0:
                for q in ("Serie", "Italy", "Italia", "Coppa", "Juventus", "Milan", "Inter", "Napoli", "Roma", "Atalanta"):
                    try:
                        search_box.fill("")
                        search_box.fill(q)
                        page.wait_for_timeout(800)
                        for item in extract_event_links_from_dom(page):
                            ev = parse_match_card(item)
                            collected_by_url[ev["url"]] = ev
                    except Exception:
                        pass
                try:
                    search_box.fill("")
                except Exception:
                    pass

            all_events = list(collected_by_url.values())
            events_to_visit = []
            for ev in all_events:
                ev_it = is_italian_event(ev["title"], ev["meta"])
                if ev_it or (server_name == "phoenix" and is_international_broadcast_event(ev["title"], ev["meta"])):
                    ev["is_italian"] = ev_it
                    events_to_visit.append(ev)

            debug_logs.append(f"[{server_upper}] Eventi raccolti: {len(all_events)} | Rilevanti IT: {len(events_to_visit)}")

            for ev in events_to_visit:
                try:
                    capture_state["active"] = False
                    capture_state["bucket"].clear()
                    page.goto(ev["url"], wait_until="domcontentloaded", timeout=22000)
                    capture_state["bucket"].clear()
                    capture_state["active"] = True
                    page.wait_for_timeout(800)

                    select_loc = page.locator("select").first
                    target_sources = []

                    if select_loc.count() > 0:
                        options = select_loc.locator("option").evaluate_all(
                            "opts => opts.map((o, idx) => ({ idx, text: (o.innerText || '').trim() }))"
                        )
                        for opt in options:
                            label = clean_str(opt["text"]) or f"Source {opt['idx'] + 1}"
                            if classify_source(label, ev["is_italian"], server_name):
                                target_sources.append((opt["idx"], label))
                    else:
                        if ev["is_italian"]:
                            target_sources.append((0, "Source 1"))

                    if not target_sources:
                        capture_state["active"] = False
                        continue

                    prefix_time = f"{ev['time']} - " if ev["time"] else ""
                    for idx, src_label in target_sources:
                        src_page_url = build_source_url(ev["url"], idx)
                        already_on_page = (idx == 0)
                        stream_info = extract_stream_from_page(
                            page, src_page_url, capture_state, already_loaded=already_on_page
                        )

                        if stream_info and stream_info["m3u8"] not in seen_m3u8:
                            seen_m3u8.add(stream_info["m3u8"])
                            display_name = f"{prefix_time}{ev['title']} [{server_upper} - {src_label}]"
                            extracted_live.append({
                                "name": display_name,
                                "m3u8": stream_info["m3u8"],
                                "referer": stream_info["referer"],
                                "origin": stream_info["origin"],
                                "user_agent": stream_info["user_agent"],
                            })
                            debug_logs.append(f"  [OK] {display_name} -> {stream_info['m3u8']}")
                        else:
                            debug_logs.append(f"  [--] {ev['title']} [{server_upper} - {src_label}] -> nessun .m3u8")

                except Exception as ev_err:
                    capture_state["active"] = False
                    errors.append(f"Errore evento '{ev['title']}' su {server_upper}: {ev_err}")

        except Exception as srv_err:
            capture_state["active"] = False
            errors.append(f"Errore server {server_upper}: {srv_err}")

    return extracted_live


def main():
    extracted_247 = []
    extracted_live = []
    debug_logs = []
    errors = []
    capture_state = {"active": False, "bucket": []}

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(
                headless=True,
                args=[
                    "--no-sandbox",
                    "--disable-dev-shm-usage",
                    "--disable-blink-features=AutomationControlled",
                    "--autoplay-policy=no-user-gesture-required",
                ],
            )
            context = browser.new_context(
                user_agent=DEFAULT_UA,
                viewport={"width": 1280, "height": 900},
            )

            context.add_init_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined});")

            page = context.new_page()

            def close_popup(popup):
                if popup != page:
                    try:
                        popup.close()
                    except Exception:
                        pass

            context.on("page", close_popup)

            page.route(
                "**/*",
                lambda route: route.abort()
                if route.request.resource_type in ("image", "font")
                else route.continue_(),
            )

            def on_request(req):
                if not capture_state["active"]:
                    return
                u = req.url
                if is_valid_stream_url(u):
                    headers = req.headers
                    ref = headers.get("referer") or ""
                    orig = headers.get("origin") or ""
                    if not ref:
                        try:
                            f_url = req.frame.url
                            if f_url.startswith("http"):
                                p_f = urlparse(f_url)
                                ref = f"{p_f.scheme}://{p_f.netloc}/"
                        except Exception:
                            ref = ""
                    if not orig and ref.startswith("http"):
                        p_ref = urlparse(ref)
                        orig = f"{p_ref.scheme}://{p_ref.netloc}"
                    ua = headers.get("user-agent") or DEFAULT_UA
                    capture_state["bucket"].append({
                        "m3u8": u,
                        "referer": ref,
                        "origin": orig,
                        "user_agent": ua,
                    })

            page.on("request", on_request)

            active_base_url = resolve_working_base_url(page, debug_logs)

            # 1. Estrae la lista dei canali 24/7 italiani e risolve il loro .m3u8
            channels_list = collect_247_channel_list(page, active_base_url, errors)
            debug_logs.append(f"\n[24/7 PHOENIX] Canali italiani trovati: {len(channels_list)}")

            for ch in channels_list:
                stream_info = extract_stream_from_page(page, ch["url"], capture_state, already_loaded=False)
                if stream_info:
                    extracted_247.append({
                        "name": ch["name"],
                        "logo": ch["logo"],
                        "m3u8": stream_info["m3u8"],
                        "referer": stream_info["referer"],
                        "origin": stream_info["origin"],
                        "user_agent": stream_info["user_agent"],
                    })
                    debug_logs.append(f"  [OK] 24/7 {ch['name']} -> {stream_info['m3u8']}")
                else:
                    debug_logs.append(f"  [--] 24/7 {ch['name']} -> nessun .m3u8 intercettato")

            # 2. Estrae i link .m3u8 dagli eventi live sui 4 server
            debug_logs.append("\n[LIVE 4 SERVER] Scansione eventi:")
            extracted_live = scrape_and_extract_live(page, active_base_url, capture_state, debug_logs, errors)

            browser.close()
    except Exception:
        errors.append(traceback.format_exc())

    # Generazione playlist M3U con URL diretti + header
    lines = ["#EXTM3U"]

    for ev in extracted_live:
        direct_url = build_direct_url(ev["m3u8"], ev["referer"], ev["origin"], ev["user_agent"])
        lines.append(f'#EXTINF:-1 tvg-name="{ev["name"]}" group-title="NTVS Live",{ev["name"]}')
        if ev["referer"]:
            lines.append(f'#EXTVLCOPT:http-referrer={ev["referer"]}')
        if ev["user_agent"]:
            lines.append(f'#EXTVLCOPT:http-user-agent={ev["user_agent"]}')
        lines.append(direct_url)

    for ch in extracted_247:
        display = ch["name"] if ch["name"].upper().startswith("[IT]") else f"[IT] {ch['name']}"
        direct_url = build_direct_url(ch["m3u8"], ch["referer"], ch["origin"], ch["user_agent"])
        lines.append(
            f'#EXTINF:-1 tvg-name="{display}" tvg-logo="{ch["logo"]}" group-title="Italia",{display}'
        )
        if ch["referer"]:
            lines.append(f'#EXTVLCOPT:http-referrer={ch["referer"]}')
        if ch["user_agent"]:
            lines.append(f'#EXTVLCOPT:http-user-agent={ch["user_agent"]}')
        lines.append(direct_url)

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")

    with open(DEBUG_FILE, "w", encoding="utf-8") as f:
        f.write(f"CANALI 24/7 ESTRATTI (.m3u8): {len(extracted_247)}\n")
        f.write(f"EVENTI LIVE ESTRATTI (.m3u8): {len(extracted_live)}\n\n")
        f.write("--- LOG ESTRAZIONE ---\n")
        f.write("\n".join(debug_logs) + "\n\n")
        if errors:
            f.write("--- ERRORI ---\n")
            f.write("\n".join(errors) + "\n")


if __name__ == "__main__":
    main()
