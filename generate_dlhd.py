import json
import re
import traceback
from urllib.parse import urljoin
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

ITALIAN_DOMESTIC = (
    "rai 1", "rai 2", "rai 3", "rai 4", "rai 5", "rai1", "rai2", "rai3",
    "rai sport", "rai news", "rai movie", "rai premium", "rai gulp", "rai yoyo",
    "canale 5", "italia 1", "italia 2", "rete 4", "la7", "la 7", "tv8", "nove",
    "mediaset", "20 mediaset", "twentyseven", "cine34", "la5", "iris",
    "boing", "cartoonito", "focus", "real time", "dmax", "giallo",
    "top crime", "cielo", "tgcom24", "sportitalia", "supertennis",
    "sky sport uno", "sky sport calcio", "sky sport 24", "sky sport f1",
    "sky sport motogp", "sky sport arena", "sky sport max", "sky sport tennis",
    "sky cinema", "sky uno", "sky atlantic", "sky tg24", "dazn zona",
)

ITALIAN_EVENTS_KEYWORDS = (
    "serie a", "serie b", "serie c", "coppa italia", "supercoppa italiana",
    "lega basket", "superlega",
    "juventus", "inter", "ac milan", "milan", "napoli", "roma", "lazio",
    "atalanta", "fiorentina", "bologna", "torino", "udinese", "genoa",
    "cagliari", "venezia", "lecce", "empoli", "parma", "como", "verona",
    "hellas", "monza", "sassuolo", "palermo", "sampdoria", "bari",
    "cremonese", "spezia", "pisa", "brescia", "salernitana", "frosinone",
    "catanzaro", "cesena", "modena", "mantova", "reggiana", "cosenza",
    "sudtirol", "juve stabia", "carrarese", "cittadella",
)

FOREIGN_MARKERS = {
    "uk", "spain", "es", "de", "germany", "bundesliga", "france", "fr",
    "portugal", "pt", "usa", "us", "canada", "ca", "nl", "dutch",
    "poland", "pl", "turkey", "tr", "brazil", "br", "arabic", "ar",
    "latam", "mx", "argentina", "be", "belgium", "ch", "austria", "at",
    "greece", "gr", "romania", "ro", "bulgaria", "bg", "serbia",
    "croatia", "hungary", "czech", "sweden", "norway", "denmark",
}

IGNORED_PATHS = (
    "webmasters.php", "contact.php", "api.php", "index.php",
    "discord.gg", "t.me", "nakopay.com", "chatango.com",
)


def clean_str(val: str) -> str:
    txt = re.sub(r"\(ID\s*\d+\)", "", str(val or ""), flags=re.I)
    return re.sub(r"\s+", " ", txt).replace('"', "").replace(",", " ").strip()


def is_italian_channel(name: str) -> bool:
    low = name.lower()
    tokens = set(re.split(r"[\s\-_\[\]\(\)|:,/]+", low))
    has_it = bool({"italy", "italia", "italian", "it", "ita"} & tokens) or "🇮🇹" in low

    if tokens & FOREIGN_MARKERS and not has_it:
        return False
    if has_it:
        return True
    return any(brand in low for brand in ITALIAN_DOMESTIC)


def is_italian_event(event_title: str) -> bool:
    low = f" {event_title.lower()} "
    if re.search(r"\b(italy|italia|italian|ita)\b", low):
        return True
    if re.search(r"[\[\(\|\-]\s*it\s*[\]\)\|\-]?|\bit\s*$", event_title.strip(), re.I):
        return True
    return any(kw in low for kw in ITALIAN_EVENTS_KEYWORDS)


def extract_id(href: str, text: str = "") -> str:
    if any(bad in href.lower() for bad in IGNORED_PATHS):
        return ""
    patterns = (
        r"stream-(\d+)",
        r"watch\.php\?[^\"'\s]*\bid=(\d+)",
        r"[?&](?:id|ch|channel|stream)=(\d+)",
        r"/(?:stream|watch|cast|plus|player)/(\d+)",
        r"/channel/[^/]+/(\d+)",
    )
    for pat in patterns:
        m = re.search(pat, href, re.I)
        if m:
            return m.group(1)
    m_txt = re.search(r"\b(?:ID|CH|Channel)\s*[:#-]?\s*(\d+)\b", text, re.I)
    if m_txt:
        return m_txt.group(1)
    m_prefix = re.match(r"^(\d{1,4})\s*-\s*Channel\b", text.strip(), re.I)
    return m_prefix.group(1) if m_prefix else ""


def parse_schedule_json(obj, live_found: dict):
    if isinstance(obj, list):
        for item in obj:
            parse_schedule_json(item, live_found)
    elif isinstance(obj, dict):
        event_title = obj.get("event") or obj.get("match") or obj.get("title")
        event_time = str(obj.get("time") or "").strip()
        ch_lists = []
        for key in ("channels", "channels2", "streams", "links"):
            val = obj.get(key)
            if isinstance(val, list):
                ch_lists.extend(val)
            elif isinstance(val, dict):
                ch_lists.extend(val.values())

        if isinstance(event_title, str) and ch_lists:
            ev_clean = clean_str(event_title)
            for ch in ch_lists:
                if not isinstance(ch, dict):
                    continue
                c_name = clean_str(ch.get("channel_name") or ch.get("name") or "")
                c_id = str(ch.get("channel_id") or ch.get("id") or "").strip()
                if not c_id.isdigit():
                    c_id = extract_id(str(ch.get("url") or ""), c_name)
                if c_id.isdigit():
                    live_found[c_id] = {
                        "channel": c_name or f"Channel {c_id}",
                        "event": ev_clean,
                        "time": event_time,
                    }

        for v in obj.values():
            if isinstance(v, (dict, list)):
                parse_schedule_json(v, live_found)


def extract_247_json(obj, found: dict):
    if isinstance(obj, list):
        for item in obj:
            extract_247_json(item, found)
    elif isinstance(obj, dict):
        if "event" in obj and ("channels" in obj or "channels2" in obj):
            return
        name = obj.get("name") or obj.get("title") or obj.get("channel_name")
        ch_id = str(obj.get("id") or obj.get("channel_id") or obj.get("stream_id") or "")
        raw_url = str(obj.get("url") or obj.get("link") or obj.get("stream") or "")
        if not ch_id.isdigit():
            ch_id = extract_id(raw_url, str(name or ""))
        if isinstance(name, str) and name.strip() and ch_id.isdigit():
            found[ch_id] = clean_str(name)
        for v in obj.values():
            if isinstance(v, (dict, list)):
                extract_247_json(v, found)


def main():
    channels_247 = {}
    live_events_raw = {}
    mirror_responses = []
    errors = []
    used_mirror = "Nessuno"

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

            def on_response(resp):
                u = resp.url
                if not any(d in u for d in ("thedaddy", "dlhd", "dlstreams", "dlive")):
                    return
                if any(u.lower().endswith(e) for e in (".css", ".png", ".jpg", ".svg", ".woff2", ".ico")):
                    return
                mirror_responses.append(f"[{resp.status}] {u}")
                try:
                    raw_txt = resp.text().strip()
                    if raw_txt.startswith(("{", "[")):
                        data = json.loads(raw_txt)
                        parse_schedule_json(data, live_events_raw)
                        extract_247_json(data, channels_247)
                except Exception:
                    pass

            page.on("response", on_response)

            def collect_all_dom(is_schedule_page: bool):
                items = page.evaluate("""() => {
                    const out = [];
                    document.querySelectorAll('a[href], [onclick], [data-id], [data-channel], [data-stream]').forEach(el => {
                        const href = el.getAttribute('href') || '';
                        const onclick = el.getAttribute('onclick') || '';
                        const dataId = el.getAttribute('data-id') || el.getAttribute('data-channel') || el.getAttribute('data-stream') || '';
                        const text = (el.innerText || el.getAttribute('title') || '').trim().replace(/\\s+/g, ' ');
                        if (!href && !onclick && !dataId) return;

                        let eventContext = '';
                        let p = el.parentElement;
                        for (let i = 0; i < 6 && p; i++) {
                            const t = (p.innerText || '').trim().replace(/\\s+/g, ' ');
                            if (t.length > text.length && t.length < 450) {
                                eventContext = t;
                                if (/\\b\\d{1,2}:\\d{2}\\b/.test(t) || /\\bvs\\b|\\s-\\s|\\sx\\s/i.test(t)) {
                                    break;
                                }
                            }
                            if (p.previousElementSibling) {
                                const prevT = (p.previousElementSibling.innerText || '').trim().replace(/\\s+/g, ' ');
                                if (prevT.length > 4 && prevT.length < 250 && (/\\b\\d{1,2}:\\d{2}\\b/.test(prevT) || /\\bvs\\b|\\s-\\s|\\sx\\s/i.test(prevT))) {
                                    eventContext = prevT + ' | ' + t;
                                    break;
                                }
                            }
                            p = p.parentElement;
                        }
                        out.push({ href, onclick, dataId, text, eventContext });
                    });
                    return out;
                }""")

                for item in items:
                    raw_target = f"{item['href']} {item['onclick']}"
                    ch_id = item["dataId"] if str(item["dataId"]).isdigit() else extract_id(raw_target, item["text"])
                    name = clean_str(item["text"])
                    if not ch_id or not name:
                        continue

                    ctx = clean_str(item["eventContext"])
                    if is_schedule_page:
                        ev_clean = ctx.replace(name, "").strip(" -:|•")
                        if ch_id not in live_events_raw or len(ev_clean) > len(live_events_raw[ch_id]["event"]):
                            live_events_raw[ch_id] = {
                                "channel": name,
                                "event": ev_clean,
                                "time": "",
                            }
                    else:
                        channels_247[ch_id] = name

            def search_on_page(is_schedule_page: bool):
                search_box = page.locator(
                    "input[type='search'], input[placeholder*='search' i], input[id*='search' i], input[type='text']"
                ).first
                if search_box.count() > 0 and search_box.is_visible():
                    for kw in ("Italy", "Serie A", "Serie B", "Sky", "DAZN", "Rai", "Canale"):
                        try:
                            search_box.fill("")
                            search_box.fill(kw)
                            page.wait_for_timeout(1200)
                            collect_all_dom(is_schedule_page=is_schedule_page)
                        except Exception:
                            pass
                    try:
                        search_box.fill("")
                        page.wait_for_timeout(800)
                    except Exception:
                        pass

            for mirror in SCRAPE_MIRRORS:
                try:
                    # 1. Pagina principale (Schedule / Eventi Live)
                    resp = page.goto(mirror + "/", wait_until="domcontentloaded", timeout=30000)
                    if not resp or resp.status >= 400:
                        continue
                    page.wait_for_timeout(4500)

                    page.evaluate("""() => {
                        document.querySelectorAll('details').forEach(d => d.open = true);
                        document.querySelectorAll('[aria-expanded="false"], .accordion-button, .card-header').forEach(el => {
                            try { el.click(); } catch (e) {}
                        });
                    }""")
                    page.wait_for_timeout(1500)
                    collect_all_dom(is_schedule_page=True)
                    search_on_page(is_schedule_page=True)

                    # 2. Pagina 24/7 Channels
                    page.goto(urljoin(mirror + "/", "24-7-channels.php"), wait_until="domcontentloaded", timeout=30000)
                    page.wait_for_timeout(4000)
                    collect_all_dom(is_schedule_page=False)
                    search_on_page(is_schedule_page=False)

                    # 3. Interroga api.php e gli endpoint schedule interni nel contesto del browser
                    fetched_blobs = page.evaluate("""async (base) => {
                        const urls = [
                            base + '/api.php',
                            base + '/schedule/schedule-generated.php',
                            base + '/schedule/schedule-generated.json'
                        ];
                        const results = [];
                        for (const u of urls) {
                            try {
                                const r = await fetch(u);
                                if (r.ok) {
                                    results.push({ url: u, text: await r.text() });
                                }
                            } catch (e) {}
                        }
                        return results;
                    }""", mirror)

                    for blob in fetched_blobs:
                        txt = blob["text"].strip()
                        if txt.startswith(("{", "[")):
                            try:
                                parsed = json.loads(txt)
                                parse_schedule_json(parsed, live_events_raw)
                                extract_247_json(parsed, channels_247)
                            except Exception:
                                pass
                        else:
                            for ep in re.findall(r"https?://[^\s\"'<>]+(?:\.json|\.php)", txt):
                                if any(d in ep for d in ("thedaddy", "dlhd", "dlstreams", "dlive")):
                                    try:
                                        sub_txt = page.evaluate(f"async () => (await fetch('{ep}')).text()")
                                        if sub_txt.strip().startswith(("{", "[")):
                                            parsed = json.loads(sub_txt)
                                            parse_schedule_json(parsed, live_events_raw)
                                            extract_247_json(parsed, channels_247)
                                    except Exception:
                                        pass

                    if len(channels_247) > 15 or len(live_events_raw) > 7:
                        used_mirror = mirror
                        break
                    elif used_mirror == "Nessuno":
                        used_mirror = mirror
                except Exception as e:
                    errors.append(f"Mirror {mirror}: {e}")

            browser.close()
    except Exception:
        errors.append(traceback.format_exc())

    # Filtra i canali italiani dagli Eventi Live (inclusi canali numerici come Ch 68 su partite italiane)
    italian_live = {}
    for ch_id, info in live_events_raw.items():
        ch_name = info["channel"]
        ev_name = info["event"]
        t_str = info["time"]
        is_generic_num = bool(
            re.match(r"^(?:channel|ch|stream|link|hd)?\s*#?\d+\s*(?:-\s*channel)?$", ch_name, re.I)
        )

        if is_italian_channel(ch_name) or (is_generic_num and is_italian_event(ev_name)):
            prefix_t = f"{t_str} " if t_str else ""
            if ev_name and ev_name.lower() != ch_name.lower():
                label = f"{prefix_t}{ev_name} ({ch_name} - ID {ch_id})"
            else:
                label = f"{ch_name} (ID {ch_id})"
            italian_live[ch_id] = clean_str(label)

    # Filtra i canali italiani 24/7
    italian_static = {
        ch_id: name
        for ch_id, name in channels_247.items()
        if is_italian_channel(name) and ch_id not in italian_live
    }

    lines = ["#EXTM3U"]
    base = EMBED_DOMAIN.rstrip("/")

    for ch_id, label in sorted(italian_live.items(), key=lambda x: x[1].lower()):
        base_label = label if label.upper().startswith("[IT]") else f"[IT] {label}"
        for p_label, folder in PLAYER_VARIANTS:
            full_name = f"{base_label} [{p_label}]"
            lines.append(f'#EXTINF:-1 tvg-name="{full_name}" group-title="Eventi Live IT",{full_name}')
            lines.append(f"{base}/{folder}/stream-{ch_id}.php")

    for ch_id, name in sorted(italian_static.items(), key=lambda x: x[1].lower()):
        base_label = name if name.upper().startswith("[IT]") else f"[IT] {name}"
        for p_label, folder in PLAYER_VARIANTS:
            full_name = f"{base_label} [{p_label}]"
            lines.append(f'#EXTINF:-1 tvg-name="{full_name}" group-title="Italia",{full_name}')
            lines.append(f"{base}/{folder}/stream-{ch_id}.php")

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")

    with open(DEBUG_FILE, "w", encoding="utf-8") as f:
        f.write(f"MIRROR USATO: {used_mirror}\n")
        f.write(f"CANALI LIVE RILEVATI: {len(live_events_raw)}\n")
        f.write(f"CANALI LIVE ITALIANI: {len(italian_live)}\n")
        for cid, lbl in italian_live.items():
            f.write(f"  - [ID {cid}] {lbl}\n")
        f.write(f"CANALI 24/7 RILEVATI: {len(channels_247)} (Italiani: {len(italian_static)})\n")
        f.write("\n--- RICHIESTE MIRROR ---\n" + "\n".join(list(dict.fromkeys(mirror_responses))[:30]) + "\n")
        if errors:
            f.write("\n--- ERRORI ---\n" + "\n".join(errors[:15]) + "\n")


if __name__ == "__main__":
    main()
