import re
import traceback
from urllib.parse import urljoin, urlparse, parse_qs, urlencode, urlunparse
from playwright.sync_api import sync_playwright

BASE_URL = "https://ntvs.cx"
CHANNELS_URL = "https://ntvs.cx/channels"
LIVE_SERVERS = [
    ("phoenix", "https://ntvs.cx/matches/phoenix"),
    ("raptor", "https://ntvs.cx/matches/raptor"),
    ("falcon", "https://ntvs.cx/matches/falcon"),
    ("titan", "https://ntvs.cx/matches/titan"),
]

OUTPUT_FILE = "ntvs.m3u"
DEBUG_FILE = "debug_ntvs.txt"

# Parole chiave per i canali 24/7 italiani
ITALIAN_DOMESTIC_CHANNELS = (
    "rai 1", "rai 2", "rai 3", "rai 4", "rai 5", "rai1", "rai2", "rai3",
    "rai sport", "rai news", "rai movie", "rai premium", "rai gulp", "rai yoyo",
    "canale 5", "italia 1", "italia 2", "rete 4", "la7", "la 7", "tv8", "nove",
    "mediaset", "iris", "boing", "cartoonito", "focus", "real time", "dmax",
    "giallo", "top crime", "cielo", "tgcom24", "twentyseven", "20 mediaset",
    "cine34", "la5", "sportitalia", "supertennis", "sky sport", "dazn",
)

# Parole chiave per riconoscere eventi sportivi italiani / di interesse italiano
ITALIAN_EVENT_KEYWORDS = (
    # Competizioni e nazionali
    "serie a", "seriea", "serie b", "serieb", "serie c", "coppa italia",
    "supercoppa", "italy", "italia", "italian", "azzurri",
    # Squadre di calcio italiane
    "juventus", "inter", "ac milan", "milan", "napoli", "as roma", "roma",
    "lazio", "atalanta", "fiorentina", "bologna", "torino", "udinese",
    "genoa", "cagliari", "empoli", "lecce", "parma", "verona", "hellas",
    "monza", "venezia", "como", "sassuolo", "sampdoria", "palermo",
    "bari", "brescia", "cremonese", "spezia", "pisa", "salernitana",
    "frosinone", "catanzaro", "modena", "cesena", "regiana", "reggiana",
    # Basket, Motori, Tennis
    "lega basket", "olimpia milano", "virtus bologna", "reyer venezia",
    "formula 1", "f1", "ferrari", "monza gp", "imola", "gran premio",
    "motogp", "ducati", "mugello", "misano", "bagnaia",
    "sinner", "musetti", "paolini", "berrettini", "internazionali",
)

FOREIGN_MARKERS = {
    "uk", "spain", "es", "de", "germany", "france", "fr", "portugal", "pt",
    "usa", "us", "canada", "ca", "nl", "dutch", "poland", "pl", "turkey", "tr",
    "brazil", "br", "arabic", "ar", "latam", "mx", "argentina", "be", "belgium",
    "ch", "austria", "at", "greece", "gr", "romania", "ro", "bulgaria", "bg",
    "serbia", "croatia", "hungary", "czech", "sweden", "norway", "denmark",
}

ITALIAN_TOKENS = {"italy", "italia", "italian", "it", "ita", "seriea"}


def clean_str(val: str) -> str:
    return re.sub(r"\s+", " ", str(val or "")).replace('"', "").replace(",", " ").strip()


def normalize_channel_url(raw_url: str = "", ch_id: str = "") -> str:
    if ch_id and str(ch_id).isdigit():
        return f"{BASE_URL}/channel/phoenix/{ch_id}"
    m = re.search(r"/channel/[^/]+/(\d+)", raw_url)
    if m:
        return f"{BASE_URL}/channel/phoenix/{m.group(1)}"
    if raw_url.startswith("http"):
        return raw_url.strip()
    return ""


def is_italian_channel(name: str, context_text: str = "") -> bool:
    name_low = name.lower()
    full_low = f"{name} {context_text}".lower()
    tokens = set(re.split(r"[\s\-_\[\]\(\)|:,/]+", name_low))

    if tokens & FOREIGN_MARKERS and not (ITALIAN_TOKENS & tokens):
        return False

    if "🇮🇹" in full_low or (ITALIAN_TOKENS & tokens):
        return True

    return any(brand in name_low for brand in ITALIAN_DOMESTIC_CHANNELS)


def is_italian_event(title: str, meta: str = "") -> bool:
    full_low = f"{title} {meta}".lower()
    tokens = set(re.split(r"[\s\-_\[\]\(\)|:,/]+", full_low))

    if "🇮🇹" in full_low or (ITALIAN_TOKENS & tokens):
        return True

    # Evita falsi positivi su "Inter" (es. Inter Miami, Internacional, Brisbane International)
    cleaned_for_inter = re.sub(
        r"\b(inter miami|internacional|international|inter turku|inter zapresic)\b",
        "",
        full_low,
    )
    for kw in ITALIAN_EVENT_KEYWORDS:
        if re.search(rf"\b{re.escape(kw)}\b", cleaned_for_inter):
            return True

    return False


def is_italian_or_neutral_source(source_label: str) -> bool:
    """Accetta sorgenti etichettate ITA/SERIEA o prive di tag esteri espliciti."""
    low = source_label.lower()
    tokens = set(re.split(r"[\s\-_\[\]\(\)|:,/]+", low))
    if "🇮🇹" in low or (ITALIAN_TOKENS & tokens) or "serie a" in low:
        return True
    if tokens & FOREIGN_MARKERS:
        return False
    return True


def append_source_identifier(base_url: str, source_idx: int, option_value: str = "") -> str:
    """Costruisce un URL univoco per la sorgente selezionata se page.url non cambia."""
    parsed = urlparse(base_url)
    # Se option_value è già un URL completo del sito, usalo direttamente
    if option_value.startswith("http"):
        return option_value
    # Aggiunge il frammento #source=N (non altera la richiesta HTTP al server ma distingue i link nel player)
    return urlunparse(parsed._replace(fragment=f"source={source_idx}"))


def extract_json_channels(obj, results: list):
    if isinstance(obj, list):
        for item in obj:
            extract_json_channels(item, results)
    elif isinstance(obj, dict):
        name = obj.get("name") or obj.get("title") or obj.get("channel_name")
        ch_id = obj.get("id") or obj.get("channel_id")
        raw_url = str(obj.get("url") or obj.get("link") or obj.get("stream") or obj.get("m3u8") or "")
        country = str(obj.get("country") or obj.get("code") or obj.get("category") or obj.get("group") or "")
        logo = str(obj.get("logo") or obj.get("image") or obj.get("icon") or "")

        if isinstance(name, str) and name.strip() and ("/channel/" in raw_url or ch_id):
            final_url = normalize_channel_url(raw_url, str(ch_id or ""))
            if final_url and "/channel/" in final_url:
                results.append({
                    "name": clean_str(name),
                    "url": final_url,
                    "context": clean_str(country),
                    "logo": clean_str(logo),
                })

        for v in obj.values():
            if isinstance(v, (dict, list)):
                extract_json_channels(v, results)


def scrape_247_channels(page, errors: list) -> list:
    raw_channels = []

    def on_response(resp):
        u = resp.url
        if any(u.lower().endswith(ext) for ext in (".png", ".jpg", ".jpeg", ".svg", ".css", ".woff2", ".ico", ".webp")):
            return
        try:
            ct = resp.headers.get("content-type", "").lower()
            if "json" in ct or "api" in u.lower():
                extract_json_channels(resp.json(), raw_channels)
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
            full_url = normalize_channel_url(urljoin(BASE_URL, item["href"]))
            name = item["text"].split("\n")[0].strip()
            if full_url and name:
                raw_channels.append({
                    "name": clean_str(name),
                    "url": full_url,
                    "context": "",
                    "logo": clean_str(item["logo"]),
                })

    page.goto(CHANNELS_URL, wait_until="domcontentloaded", timeout=40000)
    page.wait_for_timeout(3500)

    for _ in range(5):
        collect_dom()
        page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
        page.wait_for_timeout(1000)

    search_box = page.locator(
        "input[type='search'], input[placeholder*='search' i], input[placeholder*='cerca' i], input[type='text']"
    ).first
    if search_box.count() > 0:
        for query in ("Italy", "Rai", "Sky", "Canale", "DAZN", "Mediaset"):
            try:
                search_box.fill("")
                search_box.fill(query)
                page.wait_for_timeout(1800)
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


def scrape_live_servers(page, debug_logs: list, errors: list) -> list:
    live_entries = []
    seen_entry_urls = set()

    for server_name, server_url in LIVE_SERVERS:
        server_upper = server_name.upper()
        try:
            page.goto(server_url, wait_until="domcontentloaded", timeout=40000)
            page.wait_for_timeout(3500)

            for _ in range(4):
                page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
                page.wait_for_timeout(900)

            # Estrae tutti i link degli eventi presenti nella pagina del server
            matches = page.evaluate("""() => {
                const results = [];
                const seen = new Set();
                document.querySelectorAll('a[href]').forEach(a => {
                    const href = a.getAttribute('href') || '';
                    if (!href || href === '#' || href.startsWith('javascript:')) return;
                    // Esclude link di navigazione statici
                    if (/^\\/(channels|discord|favorites|menu|matches\\/(phoenix|raptor|falcon|titan))\\/?$/i.test(href)) return;
                    if (!/(match|event|stream|watch|game|live)/i.test(href) && !/\\/\\d+/.test(href)) return;

                    const rawText = (a.innerText || '').trim();
                    if (!rawText || rawText.length < 4) return;
                    if (seen.has(href)) return;
                    seen.add(href);

                    const lines = rawText.split('\\n').map(s => s.trim()).filter(Boolean);
                    results.push({ href, lines });
                });
                return results;
            }""")

            debug_logs.append(f"[{server_upper}] Eventi totali trovati in pagina: {len(matches)}")

            italian_matches = []
            for m in matches:
                lines = m["lines"]
                time_str = ""
                title_parts = []
                for line in lines:
                    if re.match(r"^\d{1,2}:\d{2}$", line):
                        time_str = line
                    elif line.lower() in ("today", "live", "tomorrow"):
                        continue
                    else:
                        title_parts.append(line)

                title = title_parts[0] if title_parts else " ".join(lines)
                meta = " ".join(title_parts[1:]) if len(title_parts) > 1 else ""
                full_match_url = urljoin(BASE_URL, m["href"])

                if is_italian_event(title, meta):
                    italian_matches.append({
                        "time": time_str,
                        "title": clean_str(title),
                        "meta": clean_str(meta),
                        "url": full_match_url,
                    })

            debug_logs.append(f"[{server_upper}] Eventi italiani filtrati: {len(italian_matches)}")

            # Visita ogni evento italiano sul server corrente per estrarre le singole Source dal <select>
            for ev in italian_matches:
                try:
                    page.goto(ev["url"], wait_until="domcontentloaded", timeout=35000)
                    page.wait_for_timeout(2500)

                    select_loc = page.locator("select").first
                    sources_found = []

                    if select_loc.count() > 0:
                        options = select_loc.locator("option").evaluate_all(
                            "opts => opts.map((o, idx) => ({ idx, value: o.value || '', text: (o.innerText || '').trim() }))"
                        )
                        debug_logs.append(
                            f"  -> {ev['title']} ({server_upper}): {len(options)} sorgenti -> {[o['text'] for o in options]}"
                        )

                        for opt in options:
                            label = clean_str(opt["text"]) or f"Source {opt['idx'] + 1}"
                            if not is_italian_or_neutral_source(label):
                                continue

                            # Seleziona l'opzione per verificare se cambia l'URL della pagina
                            try:
                                select_loc.select_option(index=opt["idx"])
                                page.wait_for_timeout(800)
                            except Exception:
                                pass

                            current_url = page.url
                            if current_url != ev["url"]:
                                final_stream_page = current_url
                            else:
                                final_stream_page = append_source_identifier(
                                    ev["url"], opt["idx"] + 1, opt["value"]
                                )

                            sources_found.append((label, final_stream_page))
                    else:
                        # Nessun <select>: usa direttamente l'URL dell'evento sul server
                        sources_found.append(("Source 1", ev["url"]))
                        debug_logs.append(f"  -> {ev['title']} ({server_upper}): nessun <select>, link diretto")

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

            channels_247 = scrape_247_channels(page, errors)
            live_events = scrape_live_servers(page, debug_logs, errors)

            browser.close()
    except Exception:
        errors.append(traceback.format_exc())

    lines = ["#EXTM3U"]

    # 1. Eventi Live dai 4 server (Phoenix, Raptor, Falcon, Titan)
    for ev in live_events:
        lines.append(
            f'#EXTINF:-1 tvg-name="{ev["name"]}" group-title="NTVS Live",{ev["name"]}'
        )
        lines.append(ev["url"])

    # 2. Canali 24/7 italiani da Phoenix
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
