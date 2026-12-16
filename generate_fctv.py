import os
import re
import time
import traceback
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime
from zoneinfo import ZoneInfo
from playwright.sync_api import sync_playwright

HOME_URLS = [
    "https://www.fctv33go.me/it",
    "https://www.fctv33go.me/",
]

OUTPUT_FILE = "fctv.m3u"
DEBUG_FILE = "debug_fctv.txt"
GROUP_NAME = "FCTV Live IT"

OPEN_EPG_URLS = [
    "https://www.open-epg.com/files/italy1.xml",
    "https://www.open-epg.com/files/italy2.xml",
    "https://www.open-epg.com/files/italy3.xml",
    "https://www.open-epg.com/files/italy4.xml",
]

ROME_TZ = ZoneInfo("Europe/Rome")

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)

DEFAULT_LOGOS = {
    "sky sport uno": "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/sky-sport-uno-it.png",
    "sky sport calcio": "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/sky-sport-calcio-it.png",
    "sky sport max": "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/sky-sport-max-it.png",
    "sky sport arena": "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/sky-sport-arena-it.png",
    "sky sport f1": "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/sky-sport-f1-it.png",
    "sky sport motogp": "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/sky-sport-motogp-it.png",
    "sky sport tennis": "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/sky-sport-tennis-it.png",
    "sky sport nba": "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/sky-sport-nba-it.png",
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
    "tv8": "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/tv8-it.png",
    "nove": "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/nove-it.png",
    "sportitalia": "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/sport-italia-it.png",
}

ITALIAN_BTN_REGEX = re.compile(
    r"^(?:dz\s*it|dazn(?:\s*\d+)?(?:\s*it)?|sky(?:\s*sport[^\n]{0,18})?(?:\s*it)?|"
    r"rai\s*(?:sport|[123])|italia\s*1|mediaset\s*1|canale\s*5|tv\s*8|nove|eurosport\s*[12]\s*it|sportitalia|it|ita)$",
    re.I,
)

STREAM_URL_REGEX = re.compile(r"https?://[^\s\"'<>]+?\.(?:m3u8|mpd|ts)(?:\?[^\s\"'<>]*)?", re.I)

AD_DOMAINS_REGEX = re.compile(
    r"luugy\.com|yandex\.ru|ukankingwithea\.com|google\.com/ServiceLogin|facebook\.com/login|doubleclick\.net",
    re.I,
)


def ts() -> str:
    return datetime.now(ROME_TZ).strftime("%H:%M:%S.%f")[:-3]


def clean(val) -> str:
    return re.sub(r"\s+", " ", str(val or "")).replace('"', "").replace(",", " ").strip()


def short(val, limit: int = 240) -> str:
    s = re.sub(r"\s+", " ", str(val or "")).strip()
    return s if len(s) <= limit else s[:limit] + "...[TRUNC]"


def normalize_channel_key(name: str) -> str:
    txt = str(name or "").lower()
    txt = re.sub(r"\[[^\]]*\]|\([^\)]*\)", " ", txt)
    txt = re.sub(r"[^a-z0-9]+", " ", txt).strip()
    if not txt:
        return ""
    txt = re.sub(r"\bdz\s*it\b|\bdazn\b|\bzona\s+dazn\b", "dazn 1", txt)
    txt = re.sub(r"\brai\s*uno\b|\brai\s*1\b", "rai 1", txt)
    txt = re.sub(r"\brai\s*due\b|\brai\s*2\b", "rai 2", txt)
    txt = re.sub(r"\brai\s*tre\b|\brai\s*3\b", "rai 3", txt)
    txt = re.sub(r"\bcanale\s*5\b", "canale 5", txt)
    txt = re.sub(r"\b(?:italia|mediaset)\s*1\b", "italia 1", txt)
    txt = re.sub(r"\bsport\s+italia\b", "sportitalia", txt)
    txt = re.sub(r"\bsky\s+sports?\b", "sky sport", txt)
    txt = re.sub(r"\beurosport\s*1\b", "eurosport 1", txt)
    txt = re.sub(r"\beurosport\s*2\b", "eurosport 2", txt)
    drop = {"it", "ita", "italy", "italia", "italian", "italiano", "hd", "fhd", "uhd", "4k", "sd", "tv"}
    return " ".join(t for t in txt.split() if t not in drop)


def load_epg_and_logos(logs: list[str]) -> tuple[dict, dict]:
    logos = dict(DEFAULT_LOGOS)
    epg_ids = {}
    for xml_url in OPEN_EPG_URLS:
        try:
            req = urllib.request.Request(xml_url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=10) as resp:
                raw_xml = resp.read()
            root = ET.fromstring(raw_xml)
            cnt = 0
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
                        cnt += 1
            logs.append(f"[{ts()}] [EPG] OK {xml_url} (+{cnt} canali)")
        except Exception as e:
            logs.append(f"[{ts()}] [EPG] SKIP {xml_url}: {type(e).__name__}")
    return logos, epg_ids


def resolve_meta(btn_label: str, logos_map: dict, epg_map: dict) -> tuple[str, str, str]:
    lbl = clean(btn_label).upper()
    if re.search(r"\bDZ\s*IT\b|\bDAZN\b", lbl):
        ch_name = "DAZN 1"
    elif re.search(r"\b(?:ITALIA|MEDIASET)\s*1\b", lbl):
        ch_name = "Italia 1"
    elif re.search(r"\bCANALE\s*5\b", lbl):
        ch_name = "Canale 5"
    elif re.search(r"\bSKY\b", lbl):
        ch_name = lbl.title() if "SKY" in lbl else "Sky Sport"
    elif re.search(r"\bRAI\b", lbl):
        ch_name = lbl.title()
    elif re.search(r"\bEUROSPORT\b", lbl):
        ch_name = lbl.title()
    else:
        ch_name = lbl or "DAZN 1"

    key = normalize_channel_key(ch_name)
    logo = logos_map.get(key) or logos_map.get("dazn 1", "")
    tvg_id = epg_map.get(key) or epg_map.get("dazn 1", "")
    return ch_name, logo, tvg_id


def read_varint(buf: bytes, pos: int) -> tuple[int, int]:
    val = 0
    shift = 0
    while pos < len(buf):
        b = buf[pos]
        pos += 1
        val |= (b & 0x7F) << shift
        if not (b & 0x80):
            return val, pos
        shift += 7
    return val, pos


def decode_proto_tree(buf: bytes, depth: int = 0):
    fields = []
    pos = 0
    n = len(buf)
    while pos < n:
        tag, next_pos = read_varint(buf, pos)
        field_num = tag >> 3
        wire = tag & 0x07
        if field_num == 0 or wire > 5:
            return None
        if wire == 0:
            val, pos = read_varint(buf, next_pos)
            fields.append((field_num, "int", val))
        elif wire == 1:
            if next_pos + 8 > n:
                return None
            fields.append((field_num, "fix64", int.from_bytes(buf[next_pos:next_pos + 8], "little")))
            pos = next_pos + 8
        elif wire == 2:
            length, start = read_varint(buf, next_pos)
            end = start + length
            if end > n:
                return None
            chunk = buf[start:end]
            sub = decode_proto_tree(chunk, depth + 1) if (depth < 5 and length > 1) else None
            if sub and len(sub) >= 2:
                fields.append((field_num, "msg", sub))
            else:
                try:
                    s = chunk.decode("utf-8")
                    if all(c.isprintable() or c in "\r\n\t" for c in s):
                        fields.append((field_num, "str", s))
                    else:
                        fields.append((field_num, "bytes", len(chunk)))
                except UnicodeDecodeError:
                    fields.append((field_num, "bytes", len(chunk)))
            pos = end
        elif wire == 5:
            if next_pos + 4 > n:
                return None
            fields.append((field_num, "fix32", int.from_bytes(buf[next_pos:next_pos + 4], "little")))
            pos = next_pos + 4
        else:
            return None
    return fields


def find_match_records(node, out: list):
    if not isinstance(node, list):
        return
    strs = [v for _, t, v in node if t == "str"]
    if any(" vs " in s.lower() or "-vs-" in s.lower() for s in strs):
        out.append(node)
        return
    for _, t, v in node:
        if t == "msg":
            find_match_records(v, out)


def extract_ascii_tokens(blob: bytes) -> list[str]:
    return [m.group(0).decode("utf-8", errors="ignore") for m in re.finditer(rb"[a-zA-Z0-9._:/-]{2,}", blob)]


def build_context(browser):
    ctx = browser.new_context(
        locale="it-IT",
        timezone_id="Europe/Rome",
        user_agent=USER_AGENT,
        viewport={"width": 1366, "height": 768},
        screen={"width": 1366, "height": 768},
        ignore_https_errors=True,
    )
    ctx.add_init_script("""
        Object.defineProperty(navigator, 'webdriver', {get: () => undefined});
        Object.defineProperty(navigator, 'languages', {get: () => ['it-IT', 'it', 'en-US', 'en']});
        Object.defineProperty(navigator, 'plugins', {get: () => [1, 2, 3, 4, 5]});
        window.chrome = { runtime: {}, loadTimes: () => {}, csi: () => {} };
        const fakeWin = {
            close: () => {},
            focus: () => {},
            blur: () => {},
            postMessage: () => {},
            document: { write: () => {}, close: () => {}, open: () => {} },
            location: { href: '', replace: () => {}, assign: () => {} }
        };
        window.close = () => {};
        self.close = () => {};
        top.close = () => {};
        window.open = function() { return fakeWin; };
        const origReplace = Location.prototype.replace;
        Location.prototype.replace = function(u) {
            if (String(u).includes('about:blank')) return;
            return origReplace.call(this, u);
        };
        const origAssign = Location.prototype.assign;
        Location.prototype.assign = function(u) {
            if (String(u).includes('about:blank')) return;
            return origAssign.call(this, u);
        };
    """)

    def handle_route(route):
        url = route.request.url
        if url.startswith("about:blank"):
            route.abort()
            return
        if AD_DOMAINS_REGEX.search(url):
            route.abort()
            return
        if route.request.resource_type == "script" or ".js" in url:
            try:
                resp = route.fetch(timeout=15000)
                body = resp.text()
                if "about:blank" in body or "dd detect" in body or "use DEVTOOL!" in body or "disable-devtool" in body:
                    patched = (
                        body.replace("dd detect", "dd_off")
                        .replace("use DEVTOOL!", "DEVTOOL_OFF")
                        .replace("about:blank", "javascript:void(0)")
                    )
                    route.fulfill(response=resp, body=patched)
                    return
                route.fulfill(response=resp, body=body)
                return
            except Exception:
                pass
        route.continue_()

    ctx.route("**/*", handle_route)
    return ctx


def main():
    t0 = time.monotonic()
    now_rome = datetime.now(ROME_TZ)
    logs = []
    errors = []
    results = []
    seen_streams = set()

    has_display = bool(os.environ.get("DISPLAY"))
    use_headless = not has_display
    logs.append(f"[{ts()}] [INIT] Avvio scansione FCTV (DISPLAY={os.environ.get('DISPLAY', 'NONE')}, headless={use_headless})")
    logos_map, epg_map = load_epg_and_logos(logs)

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(
                headless=use_headless,
                args=[
                    "--no-sandbox",
                    "--disable-dev-shm-usage",
                    "--disable-blink-features=AutomationControlled",
                    "--window-size=1366,768",
                ],
            )
            logs.append(f"[{ts()}] [BROWSER] Avviato Chromium {browser.version} (headless={use_headless})")
            context = build_context(browser)

            live_api_payloads = []
            for h_url in HOME_URLS:
                logs.append(f"[{ts()}] [HOME] Apertura {h_url} ...")
                home_page = context.new_page()
                try:
                    def on_home_resp(resp):
                        u = resp.url
                        if "/api/match/live" in u and resp.status == 200:
                            try:
                                b = resp.body()
                                logs.append(f"[{ts()}] [HOME:API-LIVE] {resp.status} ({len(b)} B) -> {u}")
                                if len(b) > 200:
                                    live_api_payloads.append((u, b))
                            except Exception as e:
                                logs.append(f"[{ts()}] [HOME:API-ERR] {u}: {type(e).__name__}")

                    home_page.on("response", on_home_resp)
                    home_page.goto(h_url, wait_until="domcontentloaded", timeout=25000)
                    home_page.wait_for_timeout(5500)
                except Exception as e:
                    logs.append(f"[{ts()}] [HOME:EXC] {h_url}: {type(e).__name__}: {short(e, 180)}")
                finally:
                    try:
                        if not home_page.is_closed():
                            home_page.close()
                    except Exception:
                        pass
                if live_api_payloads:
                    break

            match_records = []
            for api_u, raw_b in live_api_payloads:
                tree = decode_proto_tree(raw_b)
                if tree:
                    find_match_records(tree, match_records)
                logs.append(f"[{ts()}] [PROTO-TREE] Record partita strutturati trovati: {len(match_records)}")
                for r_i, rec in enumerate(match_records[:6], 1):
                    summary = [(fn, t, (v if t != "msg" else f"msg({len(v)})")) for fn, t, v in rec]
                    logs.append(f"    RECORD #{r_i}: {summary}")

            candidate_urls = []
            for rec in match_records:
                ints = [v for fn, t, v in rec if t == "int" and v > 1000]
                strs = [v for fn, t, v in rec if t == "str"]
                slug = next((s for s in strs if "-vs-" in s.lower()), "")
                title = next((s for s in strs if " vs " in s.lower()), slug)
                match_id = ints[0] if ints else ""
                if slug and match_id:
                    candidate_urls.append((title, f"https://www.fctv33go.me/it/football/{slug}-{match_id}.html"))
                elif slug:
                    candidate_urls.append((title, f"https://www.fctv33go.me/it/football/{slug}.html"))

            logs.append(f"[{ts()}] [CANDIDATE-URLS] Costruiti {len(candidate_urls)} URL partita")

            for idx_m, (match_title, ev_url) in enumerate(candidate_urls[:25], 1):
                ev_page = context.new_page()
                captured_m3u8 = []
                ev_apis = []

                def on_ev_req(req, b_m3u=captured_m3u8):
                    if STREAM_URL_REGEX.search(req.url):
                        b_m3u.append(req.url)

                def on_ev_resp(resp, b_api=ev_apis, b_m3u=captured_m3u8):
                    if "/api/" in resp.url:
                        b_api.append(f"{resp.status}:{resp.url.split('/api/')[-1][:60]}")
                        if resp.status == 200:
                            try:
                                for t in extract_ascii_tokens(resp.body()):
                                    if STREAM_URL_REGEX.search(t):
                                        b_m3u.append(t)
                            except Exception:
                                pass

                ev_page.on("request", on_ev_req)
                ev_page.on("response", on_ev_resp)

                try:
                    ev_page.goto(ev_url, wait_until="domcontentloaded", timeout=20000)
                    ev_page.wait_for_timeout(4500)
                except Exception as e:
                    logs.append(f"[{ts()}] [EVENTO {idx_m}] Errore {ev_url}: {type(e).__name__}")
                    try:
                        if not ev_page.is_closed():
                            ev_page.close()
                    except Exception:
                        pass
                    continue

                if ev_page.is_closed():
                    continue

                if captured_m3u8:
                    logs.append(f"    [M3U8-HIT] {captured_m3u8[:3]}")

                cur_ev_url = ev_page.url
                visible_channels = []
                it_buttons = []
                for el in ev_page.locator("button, a, div, span").all():
                    try:
                        if not el.is_visible(timeout=100):
                            continue
                        txt = clean(el.inner_text(timeout=100))
                        if not (2 <= len(txt) <= 22):
                            continue
                        if re.search(r"\b(?:DZ|DAZN|SKY|ESPN|MOVISTAR|RAI|ITALIA\s*1|MEDIASET\s*1|CANALE\s*5|EUROSPORT|TYR|TNT|BT|BEIN|CANAL)\b", txt, re.I):
                            if txt not in visible_channels:
                                visible_channels.append(txt)
                        if ITALIAN_BTN_REGEX.match(txt):
                            it_buttons.append((el, txt))
                    except Exception:
                        continue

                logs.append(
                    f"[{ts()}] [EVENTO {idx_m}] '{match_title}' | final_url={cur_ev_url} "
                    f"| apis={ev_apis[:4]} | dom_canali={visible_channels} | dom_it={[b[1] for b in it_buttons]} | m3u8={len(captured_m3u8)}"
                )

                for el, btn_label in it_buttons:
                    before = len(captured_m3u8)
                    try:
                        el.click(timeout=1500)
                        ev_page.wait_for_timeout(3500)
                    except Exception:
                        pass

                    new_streams = captured_m3u8[before:] or captured_m3u8
                    ch_label, logo_url, tvg_id = resolve_meta(btn_label, logos_map, epg_map)
                    for s_url in dict.fromkeys(new_streams):
                        if s_url in seen_streams:
                            continue
                        seen_streams.add(s_url)
                        full_title = clean(f"[IT] {match_title} ({ch_label})")
                        results.append({
                            "name": full_title,
                            "url": s_url,
                            "logo": logo_url,
                            "tvg_id": tvg_id,
                            "channel": ch_label,
                            "referer": ev_url,
                        })

                try:
                    if not ev_page.is_closed():
                        ev_page.close()
                except Exception:
                    pass

            browser.close()
    except Exception:
        errors.append(traceback.format_exc())

    elapsed = round(time.monotonic() - t0, 2)
    date_header = now_rome.strftime("%d/%m/%Y")
    out = [
        "#EXTM3U",
        f'#EXTINF:-1 tvg-name="══════ FCTV LIVE IT ({date_header}) ══════" group-title="{GROUP_NAME}",══════ FCTV LIVE IT ({date_header}) ══════',
        "http://127.0.0.1/intestazione_fctv.m3u8",
    ]
    for item in results:
        out.append(
            f'#EXTINF:-1 tvg-id="{item["tvg_id"]}" tvg-name="{item["name"]}" tvg-logo="{item["logo"]}" group-title="{GROUP_NAME}",{item["name"]}'
        )
        out.append(f'#EXTVLCOPT:http-user-agent={USER_AGENT}')
        out.append(f'#EXTVLCOPT:http-referrer={item["referer"]}')
        out.append(item["url"])

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        f.write("\n".join(out) + "\n")

    dbg = [
        f"ORA SCANSIONE (IT): {now_rome.strftime('%Y-%m-%d %H:%M:%S')} (durata: {elapsed}s)",
        f"LIVE ITALIANE TROVATE: {len(results)}",
        "--- LOG DETTAGLIATO ---",
        *logs,
        "--- EVENTI ESTRATTI ---",
        *[f"  - {r['name']} | Canale: {r['channel']} | EPG: {r['tvg_id'] or 'NO'} -> {r['url']}" for r in results],
    ]
    if errors:
        dbg += ["--- ERRORI FATALI ---", *errors]

    with open(DEBUG_FILE, "w", encoding="utf-8") as f:
        f.write("\n".join(dbg) + "\n")


if __name__ == "__main__":
    main()
