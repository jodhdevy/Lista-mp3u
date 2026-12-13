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


def clean_str(val: str) -> str:
    txt = re.sub(r"\(?\bID\s*:?\s*\d+\)?", "", str(val or ""), flags=re.I)
    txt = re.sub(r"^(?:LIVE\s*[•|\-:]?\s*|[▼▶►▾▸>v]\s+)+", "", txt, flags=re.I)
    return re.sub(r"\s+", " ", txt).replace('"', "").replace(",", " ").strip()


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
    patterns = (
        r"stream-(\d+)\.php",
        r"watch\.php\?[^\"'\s]*\bid=(\d+)",
        r"[?&](?:id|ch|channel|stream)=(\d+)(?:&|$)",
        r"/(?:stream|watch|cast|plus|player)/(\d+)(?:[/?#]|$)",
        r"/channel/[^/]+/(\d+)(?:[/?#]|$)",
    )
    for pat in patterns:
        m = re.search(pat, href, re.I)
        if m:
            return m.group(1)
    return ""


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
                    c_id = extract_id_from_url(str(ch.get("url") or ""))
                if c_id.isdigit():
                    live_found.setdefault(c_id, []).append({
                        "channel": c_name or f"Channel {c_id}",
                        "event": ev_clean,
                        "time": event_time,
                    })

        for v in obj.values():
            if isinstance(v, (dict, list)):
                parse_schedule_json(v, live_found)


def extract_247_json(obj, found: dict):
    if isinstance(obj, list):
        for item in obj:
            extract_247_json(item, found)
    elif isinstance(obj, dict):
        if "event" in obj or "channels" in obj or "channels2" in obj:
            return
        name = obj.get("name") or obj.get("title") or obj.get("channel_name")
        ch_id = str(obj.get("id") or obj.get("channel_id") or obj.get("stream_id") or "").strip()
        raw_url = str(obj.get("url") or obj.get("link") or obj.get("stream") or "")
        if not ch_id.isdigit():
            ch_id = extract_id_from_url(raw_url)
        if isinstance(name, str) and name.strip() and ch_id.isdigit():
            found[ch_id] = clean_str(name)
        for v in obj.values():
            if isinstance(v, (dict, list)):
                extract_247_json(v, found)


def main():
    channels_247 = {}
    live_events_raw = {}
    dom_live_italian = {}
    errors = []
    used_mirror = "Nessuno"
    current_mode = "schedule"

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

                    function isValidHeader(el, targetEl) {
                        if (!el || el === targetEl || el.contains(targetEl)) return '';
                        if (el.querySelector('a[href*="stream-"], a[href*="watch.php"]')) return '';
                        const txt = (el.textContent || '').trim().replace(/\s+/g, ' ');
                        if (txt.length >= 8 && txt.length <= 200 && timeRe.test(txt)) {
                            return txt;
                        }
                        return '';
                    }

                    function findEventTitle(el) {
                        let node = el;
                        for (let i = 0; i < 6 && node; i++) {
                            let prev = node.previousElementSibling;
                            while (prev) {
                                const h = isValidHeader(prev, el);
                                if (h) return h;
                                prev = prev.previousElementSibling;
                            }
                            const firstChild = node.firstElementChild;
                            const hFirst = isValidHeader(firstChild, el);
                            if (hFirst) return hFirst;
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
                    raw_target = f"{item['href']} {item['onclick']}"
                    ch_id = item["dataId"].strip() if str(item["dataId"]).strip().isdigit() else extract_id_from_url(raw_target)
                    name = clean_str(item["text"])
                    ev_title = clean_str(item.get("eventTitle") or "")
                    if not ch_id.isdigit() or not name or len(name) < 2:
                        continue

                    is_it_ch = is_italian_channel(name) and not is_generic_stream_label(name)
                    is_it_ev = is_generic_stream_label(name) and bool(ev_title) and is_italian_event(ev_title)

                    if is_it_ch or is_it_ev:
                        dom_live_italian.setdefault(ch_id, []).append({
                            "channel": name,
                            "event": ev_title,
                            "is_named_channel": is_it_ch,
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
                    name = clean_str(item["text"])
                    if not ch_id.isdigit() or not name or len(name) < 2:
                        continue
                    if is_generic_stream_label(name):
                        continue
                    channels_247[ch_id] = name

            for mirror in SCRAPE_MIRRORS:
                try:
                    current_mode = "schedule"
                    resp = page.goto(mirror + "/", wait_until="domcontentloaded", timeout=30000)
                    if not resp or resp.status >= 400:
                        continue
                    page.wait_for_timeout(4000)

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

                    if len(channels_247) > 15 or len(live_events_raw) > 15:
                        used_mirror = mirror
                        break
                    elif used_mirror == "Nessuno":
                        used_mirror = mirror
                except Exception as e:
                    errors.append(f"Mirror {mirror}: {e}")

            browser.close()
    except Exception:
        errors.append(traceback.format_exc())

    # Filtra gli eventi live italiani (inclusi eventi di leghe estere come NBA, Premier, F1, ecc. se su canali IT o marcati IT)
    italian_live_entries = []
    italian_live_channels = {}
    seen_live_keys = set()

    def register_live_channel(cid: str, cname: str, full_ev: str):
        entry = italian_live_channels.setdefault(cid, {"name": cname, "events": []})
        entry["name"] = cname
        if full_ev and full_ev.lower() != cname.lower() and full_ev not in entry["events"]:
            entry["events"].append(full_ev)

    for ch_id, entries in live_events_raw.items():
        for info in entries:
            ch_name = info["channel"]
            ev_name = info["event"]
            t_str = info["time"]

            is_it_ch = is_italian_channel(ch_name)
            is_it_ev = is_generic_stream_label(ch_name) and is_italian_event(ev_name)

            if not (is_it_ch or is_it_ev):
                continue

            prefix_t = f"{t_str} " if t_str else ""
            full_ev = clean_str(f"{prefix_t}{ev_name}") if ev_name else ""

            if full_ev and full_ev.lower() != ch_name.lower():
                label = clean_str(f"{full_ev} ({ch_name} - ID {ch_id})")
            else:
                label = clean_str(f"{ch_name} (ID {ch_id})")

            dedup_key = (ch_id, label.lower())
            if dedup_key not in seen_live_keys:
                seen_live_keys.add(dedup_key)
                italian_live_entries.append((ch_id, label))

            if is_it_ch and not is_generic_stream_label(ch_name):
                register_live_channel(ch_id, clean_str(ch_name), full_ev)

    # Aggiunge in Eventi Live IT e in Italia anche i canali/eventi italiani trovati nel DOM dello schedule
    live_ids_with_event = {
        cid for cid, lbl in italian_live_entries if "(" in lbl and " - ID " in lbl
    }
    live_ids_all = {cid for cid, _ in italian_live_entries}

    for ch_id, dom_entries in dom_live_italian.items():
        for info in dom_entries:
            ch_name = info["channel"]
            ev_name = info["event"]
            if info.get("is_named_channel", True):
                register_live_channel(ch_id, ch_name, ev_name)

            if ev_name and ev_name.lower() != ch_name.lower():
                label = clean_str(f"{ev_name} ({ch_name} - ID {ch_id})")
                dedup_key = (ch_id, label.lower())
                if dedup_key not in seen_live_keys:
                    seen_live_keys.add(dedup_key)
                    italian_live_entries.append((ch_id, label))
                    live_ids_with_event.add(ch_id)
                    live_ids_all.add(ch_id)
            elif ch_id not in live_ids_all:
                label = clean_str(f"{ch_name} (ID {ch_id})")
                dedup_key = (ch_id, label.lower())
                if dedup_key not in seen_live_keys:
                    seen_live_keys.add(dedup_key)
                    italian_live_entries.append((ch_id, label))
                    live_ids_all.add(ch_id)

    # Se per un ID abbiamo già la voce completa con il nome partita, rimuovi l'eventuale voce senza partita
    italian_live_entries = [
        (cid, lbl)
        for cid, lbl in italian_live_entries
        if not (cid in live_ids_with_event and " - ID " not in lbl)
    ]

    # Lista Italia: canali 24/7 fissi + canali temporanei con tag distintivo [LIVE] + evento (o #1, #2 se senza evento)
    italian_static = {
        ch_id: name
        for ch_id, name in channels_247.items()
        if is_italian_channel(name) and not is_generic_stream_label(name)
    }

    temp_no_event_counter = {}
    for ch_id in sorted(italian_live_channels.keys(), key=lambda x: int(x) if x.isdigit() else 999999):
        if ch_id in italian_static:
            continue
        info = italian_live_channels[ch_id]
        own_name = info["name"]
        evs = info["events"]
        if evs:
            ev_summary = " / ".join(evs[:2])
            if len(evs) > 2:
                ev_summary += f" (+{len(evs) - 2})"
            italian_static[ch_id] = f"[LIVE] {own_name} - {ev_summary}"
        else:
            key_low = own_name.lower()
            temp_no_event_counter[key_low] = temp_no_event_counter.get(key_low, 0) + 1
            idx = temp_no_event_counter[key_low]
            italian_static[ch_id] = f"[LIVE #{idx}] {own_name}"

    lines = ["#EXTM3U"]
    base = EMBED_DOMAIN.rstrip("/")

    for ch_id, label in sorted(italian_live_entries, key=lambda x: x[1].lower()):
        base_label = label if label.upper().startswith("[IT]") else f"[IT] {label}"
        for p_label, folder in PLAYER_VARIANTS:
            full_name = f"{base_label} [{p_label}]"
            lines.append(f'#EXTINF:-1 tvg-name="{full_name}" group-title="Eventi Live IT",{full_name}')
            lines.append(f"{base}/{folder}/stream-{ch_id}.php")

    for ch_id, name in sorted(italian_static.items(), key=lambda x: x[1].lower()):
        base_name = name if name.upper().startswith("[IT]") else f"[IT] {name}"
        base_label = f"{base_name} (ID {ch_id})"
        for p_label, folder in PLAYER_VARIANTS:
            full_name = f"{base_label} [{p_label}]"
            lines.append(f'#EXTINF:-1 tvg-name="{full_name}" group-title="Italia",{full_name}')
            lines.append(f"{base}/{folder}/stream-{ch_id}.php")

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")

    with open(DEBUG_FILE, "w", encoding="utf-8") as f:
        f.write(f"MIRROR USATO: {used_mirror}\n")
        f.write(f"CANALI LIVE RILEVATI: {len(live_events_raw)}\n")
        f.write(f"EVENTI LIVE ITALIANI: {len(italian_live_entries)}\n")
        for cid, lbl in italian_live_entries:
            f.write(f"  - [ID {cid}] {lbl}\n")
        f.write(f"CANALI 24/7 RILEVATI: {len(channels_247)} (Lista Italia: {len(italian_static)})\n")
        for cid, cname in sorted(italian_static.items(), key=lambda x: x[1].lower()):
            tag = " [TEMP]" if cid not in channels_247 else ""
            f.write(f"  * [ID {cid}] {cname}{tag}\n")
        if errors:
            f.write("\n--- ERRORI ---\n" + "\n".join(errors[:15]) + "\n")


if __name__ == "__main__":
    main()
