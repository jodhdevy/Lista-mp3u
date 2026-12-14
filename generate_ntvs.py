import os
import re
import traceback
from urllib.parse import urljoin, urlparse, parse_qs, urlencode, urlunparse, quote
from playwright.sync_api import sync_playwright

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

ITALIAN_DOMESTIC_CHANNELS = (
    "rai 1", "rai 2", "rai 3", "rai 4", "rai 5", "rai1", "rai2", "rai3",
    "rai sport", "rai news", "rai movie", "rai premium", "rai gulp", "rai yoyo",
    "canale 5", "italia 1", "italia 2", "rete 4", "la7", "la 7", "tv8", "nove",
    "mediaset", "iris", "boing", "cartoonito", "focus", "real time", "dmax",
    "giallo", "top crime", "cielo", "tgcom24", "twentyseven", "20 mediaset",
    "cine34", "la5", "sportitalia", "supertennis", "sky sport", "sky cinema",
    "sky calcio", "sky serie", "sky uno", "zona dazn", "dazn it",
)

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
    t = re.sub(r"(?<=[a-zA-Z0-9\)])vs\.?(?=[A-Z0-9\(])", " vs. ", text)
    t = re.sub(r"\s+vs\.?\s+", " vs. ", t, flags=re.IGNORECASE)
    return re.sub(r"\s+", " ", t).strip()


def format_output_url(ntv_page_url: str) -> str:
    proxy_base = EASYPROXY_URL.rstrip("/")
    if not proxy_base:
        return ntv_page_url
    return f"{proxy_base}/extractor/video?host=ntv&d={quote(ntv_page_url, safe='')}"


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
                    const nextLine = lines[i + 1] ? lines[i + 1] : '';
                    const context = (lines[i] + ' ' + nextLine).toLowerCase();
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
    m = re.search(r"/channel/([^/]+)/(\d+)", raw_url)
    if m:
        return f"{base_url}/channel/{m.group(1)}/{m.group(2)}"
    if ch_id and str(ch_id).isdigit():
        return f"{base_url}/channel/phoenix/{ch_id}"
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
                const href = a.getAttribute('href') ? a.getAttribute('href') : '';
                const text = a.innerText ? a.innerText : (a.getAttribute('title') ? a.getAttribute('title') : '');
                const img = a.querySelector('img');
                const logo = (img && img.src) ? img.src : '';
                out.push({ href: href, text: text.trim(), logo: logo });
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
                page.wait_for_timeout(1000)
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
            const attrHref = a.getAttribute('href');
            const rawHref = attrHref ? attrHref.trim() : '';
            if (!rawHref) return;
            if (rawHref === '#') return;
            if (rawHref.startsWith('javascript:')) return;
            if (rawHref.startsWith('mailto:')) return;

            let parsed;
            try {
                parsed = new URL(rawHref, window.location.origin);
            } catch (e) {
                return;
            }

            if (parsed.origin !== window.location.origin) return;
            let path = parsed.pathname.replace(/\\/+$/, '');
            if (!path) path = '/';
            if (excludedExact.has(path.toLowerCase())) return;
            if (path.toLowerCase().startsWith('/channel/')) return;

            const rawText = a.innerText ? a.innerText.trim() : '';
            if (rawText.length < 3) return;
            if (seen.has(parsed.href)) return;
            seen.add(parsed.href);

            const lines = rawText.split('\\n').map(s => s.trim()).filter(Boolean);
            results.push({ href: parsed.href, lines: lines });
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


def collect_live_events(page, base_url: str, debug_logs: list, errors: list) -> list:
    live_servers = [
        ("phoenix", f"{base_url}/matches/phoenix"),
        ("raptor", f"{base_url}/matches/raptor"),
        ("falcon", f"{base_url}/matches/falcon"),
        ("titan", f"{base_url}/matches/titan"),
    ]
    live_entries = []
    seen_urls = set()

    for server_name, server_url in live_servers:
        server_upper = server_name.upper()
        collected_by_url = {}

        try:
            page.goto(server_url, wait_until="domcontentloaded", timeout=30000)
            page.wait_for_timeout(1800)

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
                        page.wait_for_timeout(700)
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
                    page.goto(ev["url"], wait_until="domcontentloaded", timeout=20000)
                    page.wait_for_timeout(700)

                    select_loc = page.locator("select").first
                    target_sources = []

                    if select_loc.count() > 0:
                        options = select_loc.locator("option").evaluate_all(
                            "opts => opts.map((o, idx) => ({ idx: idx, text: (o.innerText ? o.innerText : '').trim() }))"
                        )
                        for opt in options:
                            label = clean_str(opt["text"]) or f"Source {opt['idx'] + 1}"
                            if classify_source(label, ev["is_italian"], server_name):
                                target_sources.append((build_source_url(ev["url"], opt["idx"]), label))
                    else:
                        if ev["is_italian"]:
                            target_sources.append((ev["url"], "Source 1"))

                    prefix_time = f"{ev['time']} - " if ev["time"] else ""
                    for src_url, src_label in target_sources:
                        if src_url not in seen_urls:
                            seen_urls.add(src_url)
                            display_name = f"{prefix_time}{ev['title']} [{server_upper} - {src_label}]"
                            live_entries.append({
                                "name": display_name,
                                "url": src_url,
                            })
                            debug_logs.append(f"  [OK] {display_name} -> {src_url}")

                except Exception as ev_err:
                    errors.append(f"Errore evento '{ev['title']}' su {server_upper}: {ev_err}")

        except Exception as srv_err:
            errors.append(f"Errore server {server_upper}: {srv_err}")

    return live_entries


def main():
    channels_247 = []
    live_events = []
    debug_logs = []
    errors = []

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(
                headless=True,
                args=[
                    "--no-sandbox",
                    "--disable-dev-shm-usage",
                    "--disable-blink-features=AutomationControlled",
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
                if route.request.resource_type in ("image", "font", "media")
                else route.continue_(),
            )

            active_base_url = resolve_working_base_url(page, debug_logs)

            channels_247 = collect_247_channels(page, active_base_url, errors)
            debug_logs.append(f"\n[24/7 PHOENIX] Canali italiani trovati: {len(channels_247)}")
            for ch in channels_247:
                debug_logs.append(f"  [OK] 24/7 {ch['name']} -> {ch['url']}")

            debug_logs.append("\n[LIVE 4 SERVER] Scansione eventi:")
            live_events = collect_live_events(page, active_base_url, debug_logs, errors)

            browser.close()
    except Exception:
        errors.append(traceback.format_exc())

    lines = ["#EXTM3U"]

    for ev in live_events:
        out_url = format_output_url(ev["url"])
        lines.append(f'#EXTINF:-1 tvg-name="{ev["name"]}" group-title="NTVS Live",{ev["name"]}')
        lines.append(out_url)

    for ch in channels_247:
        display = ch["name"] if ch["name"].upper().startswith("[IT]") else f"[IT] {ch['name']}"
        out_url = format_output_url(ch["url"])
        lines.append(
            f'#EXTINF:-1 tvg-name="{display}" tvg-logo="{ch["logo"]}" group-title="Italia",{display}'
        )
        lines.append(out_url)

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")

    with open(DEBUG_FILE, "w", encoding="utf-8") as f:
        f.write(f"CANALI 24/7 TROVATI: {len(channels_247)}\n")
        f.write(f"EVENTI LIVE TROVATI: {len(live_events)}\n\n")
        f.write("--- LOG ESTRAZIONE ---\n")
        f.write("\n".join(debug_logs) + "\n\n")
        if errors:
            f.write("--- ERRORI ---\n")
            f.write("\n".join(errors) + "\n")


if __name__ == "__main__":
    main()
