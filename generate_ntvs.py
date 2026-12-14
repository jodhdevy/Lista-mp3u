import re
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

# Canali 24/7 italiani su Phoenix
ITALIAN_DOMESTIC_CHANNELS = (
    "rai 1", "rai 2", "rai 3", "rai 4", "rai 5", "rai1", "rai2", "rai3",
    "rai sport", "rai news", "rai movie", "rai premium", "rai gulp", "rai yoyo",
    "canale 5", "italia 1", "italia 2", "rete 4", "la7", "la 7", "tv8", "nove",
    "mediaset", "iris", "boing", "cartoonito", "focus", "real time", "dmax",
    "giallo", "top crime", "cielo", "tgcom24", "twentyseven", "20 mediaset",
    "cine34", "la5", "sportitalia", "supertennis", "sky sport", "dazn",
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

# Competizioni internazionali da controllare su Phoenix per eventuali canali Eurosport/Rai IT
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
    "dazn1 de", "dazn2 de", "dazn 1 de", "dazn 2 de",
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


def check_domain_alive(page, base_url: str) -> bool:
    try:
        resp = page.goto(f"{base_url}/channels", wait_until="domcontentloaded", timeout=15000)
        if not resp or resp.status >= 400:
            return False
        page.wait_for_timeout(1500)
        has_links = page.locator("a[href*='/channel/'], a[href*='/matches']").count() > 0
        return has_links
    except Exception:
        return False


def fetch_online_mirrors_from_index(page) -> list:
    """Legge da ntvx.link eventuali nuovi domini contrassegnati come Online."""
    discovered = []
    try:
        resp = page.goto(MIRROR_INDEX_URL, wait_until="domcontentloaded", timeout=15000)
        if not resp or resp.status >= 400:
            return discovered
        page.wait_for_timeout(1200)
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

    if tokens & FOREIGN_MARKERS and not ({"italy", "italia", "italian", "it", "ita"} & tokens):
        return False

    if "🇮🇹" in full_low or ({"italy", "italia", "italian", "it", "ita"} & tokens):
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


def build_source_url(base_event_url: str, source_idx: int, current_page_url: str = "") -> str:
    target = current_page_url if current_page_url and current_page_url != base_event_url else base_event_url
    parsed = urlparse(target)
    qs = parse_qs(parsed.query)
    qs["source"] = [str(source_idx)]
    new_query = urlencode(qs, doseq=True)
    return urlunparse(parsed._replace(query=new_query, fragment=""))


def get_active_player_iframe(page) -> str:
    return page.evaluate("""() => {
        const iframes = Array.from(document.querySelectorAll('iframe[src]'));
        for (const f of iframes) {
            const src = (f.src || '').trim();
            if (!src || src === 'about:blank') continue;
            if (/discord|google|doubleclick|googlesyndication|adservice|analytics/i.test(src)) continue;
            if (src.startsWith('http')) return src;
        }
        return '';
    }""")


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
            final_url = normalize_channel_url(base_url, raw_url, str(ch_id or ""))
            if final_url and "/channel/" in final_url:
                results.append({
                    "name": clean_str(name),
                    "url": final_url,
                    "context": clean_str(country),
                    "logo": clean_str(logo),
                })

        for v in obj.values():
            if isinstance(v, (dict, list)):
                extract_json_channels(v, base_url, results)


def scrape_247_channels(page, base_url: str, errors: list) -> list:
    raw_channels = []
    channels_url = f"{base_url}/channels"

    def on_response(resp):
        u = resp.url
        try:
            ct = resp.headers.get("content-type", "").lower()
            if "json" in ct or "api" in u.lower():
                extract_json_channels(resp.json(), base_url, raw_channels)
        except Exception:
            pass

    page.on("response", on_response)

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
        page.goto(channels_url, wait_until="domcontentloaded", timeout=40000)
        page.wait_for_timeout(2500)

    for _ in range(5):
        collect_dom()
        page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
        page.wait_for_timeout(800)

    search_box = page.locator(
        "input[type='search'], input[placeholder*='search' i], input[placeholder*='cerca' i], input[type='text']"
    ).first
    if search_box.count() > 0:
        for query in ("Italy", "Rai", "Sky", "Canale", "DAZN", "Mediaset"):
            try:
                search_box.fill("")
                search_box.fill(query)
                page.wait_for_timeout(1500)
                collect_dom()
            except Exception as e:
                errors.append(f"Ricerca 24/7 '{query}': {e}")

    page.remove_listener("response", on_response)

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


def scrape_live_servers(page, base_url: str, debug_logs: list, errors: list) -> list:
    live_servers = [
        ("raptor", f"{base_url}/matches/raptor"),
        ("phoenix", f"{base_url}/matches/phoenix"),
        ("falcon", f"{base_url}/matches/falcon"),
        ("titan", f"{base_url}/matches/titan"),
    ]
    live_entries = []
    seen_entry_urls = set()

    for server_name, server_url in live_servers:
        server_upper = server_name.upper()
        collected_by_url = {}

        try:
            page.goto(server_url, wait_until="domcontentloaded", timeout=40000)
            page.wait_for_timeout(3000)

            for _ in range(6):
                for item in extract_event_links_from_dom(page):
                    ev = parse_match_card(item)
                    collected_by_url[ev["url"]] = ev
                page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
                page.wait_for_timeout(700)

            search_box = page.locator(
                "input[placeholder*='search' i], input[type='search'], input[type='text']"
            ).first
            if search_box.count() > 0:
                for q in ("Serie", "Italy", "Italia", "Coppa", "Juventus", "Milan", "Inter", "Napoli", "Roma", "Atalanta"):
                    try:
                        search_box.fill("")
                        search_box.fill(q)
                        page.wait_for_timeout(1000)
                        for item in extract_event_links_from_dom(page):
                            ev = parse_match_card(item)
                            collected_by_url[ev["url"]] = ev
                    except Exception:
                        pass
                try:
                    search_box.fill("")
                    page.wait_for_timeout(500)
                except Exception:
                    pass

            all_events = list(collected_by_url.values())
            debug_logs.append(f"[{server_upper}] Eventi totali raccolti: {len(all_events)}")

            events_to_visit = []
            for ev in all_events:
                ev_it = is_italian_event(ev["title"], ev["meta"])
                if ev_it or (server_name == "phoenix" and is_international_broadcast_event(ev["title"], ev["meta"])):
                    ev["is_italian"] = ev_it
                    events_to_visit.append(ev)

            debug_logs.append(f"[{server_upper}] Eventi italiani/rilevanti da aprire: {len(events_to_visit)}")

            for ev in events_to_visit:
                try:
                    page.goto(ev["url"], wait_until="domcontentloaded", timeout=25000)
                    page.wait_for_timeout(1200)

                    select_loc = page.locator("select").first
                    sources_found = []

                    if select_loc.count() > 0:
                        options = select_loc.locator("option").evaluate_all(
                            "opts => opts.map((o, idx) => ({ idx, value: o.value || '', text: (o.innerText || '').trim() }))"
                        )
                        opt_names = [o["text"] for o in options]
                        resolved_details = []

                        for opt in options:
                            label = clean_str(opt["text"]) or f"Source {opt['idx'] + 1}"
                            if not classify_source(label, ev["is_italian"], server_name):
                                continue

                            try:
                                select_loc.select_option(index=opt["idx"])
                                page.wait_for_url(f"**source={opt['idx']}**", timeout=1200)
                            except Exception:
                                pass

                            final_stream_url = build_source_url(ev["url"], opt["idx"], page.url)
                            sources_found.append((label, final_stream_url))
                            resolved_details.append(f"{label} -> {final_stream_url}")

                        debug_logs.append(
                            f"  -> {ev['title']} ({server_upper}): opzioni={opt_names} | salvate={len(sources_found)}"
                        )
                        for det in resolved_details:
                            debug_logs.append(f"       * {det}")
                    else:
                        if ev["is_italian"] and get_active_player_iframe(page):
                            sources_found.append(("Source 1", ev["url"]))
                            debug_logs.append(
                                f"  -> {ev['title']} ({server_upper}): player diretto attivo salvato"
                            )
                        else:
                            debug_logs.append(
                                f"  -> {ev['title']} ({server_upper}): nessuno stream attivo (evento futuro)"
                            )

                    prefix_time = f"{ev['time']} - " if ev["time"] else ""
                    for src_label, src_url in sources_found:
                        if src_url in seen_entry_urls:
                            continue
                        seen_entry_urls.add(src_url)

                        display_name = f"{prefix_time}{ev['title']} [{server_upper} - {src_label}]"
                        live_entries.append({
                            "name": display_name,
                            "url": src_url,
                        })

                except Exception as ev_err:
                    errors.append(f"Errore evento '{ev['title']}' su {server_upper}: {ev_err}")

        except Exception as srv_err:
            errors.append(f"Errore server {server_upper} ({server_url}): {srv_err}")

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
                user_agent=(
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
                    " (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
                ),
                viewport={"width": 1280, "height": 900},
            )
            page = context.new_page()

            page.route(
                "**/*",
                lambda route: route.abort()
                if route.request.resource_type in ("image", "media", "font")
                else route.continue_(),
            )

            active_base_url = resolve_working_base_url(page, debug_logs)
            channels_247 = scrape_247_channels(page, active_base_url, errors)
            live_events = scrape_live_servers(page, active_base_url, debug_logs, errors)

            browser.close()
    except Exception:
        errors.append(traceback.format_exc())

    lines = ["#EXTM3U"]

    for ev in live_events:
        lines.append(
            f'#EXTINF:-1 tvg-name="{ev["name"]}" group-title="NTVS Live",{ev["name"]}'
        )
        lines.append(ev["url"])

    for ch in channels_247:
        display = ch["name"] if ch["name"].upper().startswith("[IT]") else f"[IT] {ch['name']}"
        lines.append(
            f'#EXTINF:-1 tvg-name="{display}" tvg-logo="{ch["logo"]}"'
            f' group-title="Italia",{display}'
        )
        lines.append(ch["url"])

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")

    with open(DEBUG_FILE, "w", encoding="utf-8") as f:
        f.write(f"CANALI 24/7 ITALIANI (PHOENIX): {len(channels_247)}\n")
        f.write(f"LINK LIVE ITALIANI (4 SERVER): {len(live_events)}\n\n")
        f.write("--- DETTAGLIO SERVER & SORGENTI ---\n")
        f.write("\n".join(debug_logs) + "\n\n")
        if errors:
            f.write("--- ERRORI ---\n")
            f.write("\n".join(errors) + "\n")


if __name__ == "__main__":
    main()
