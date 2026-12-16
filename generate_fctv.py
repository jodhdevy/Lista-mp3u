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
    r"rai\s*(?:sport|[123])|italia\s*1|mediaset\s*1|canale\s*5|tv\s*8|nove|eurosport\s*[12]\s*it|sportitalia|it|ita|italian[oa]?)$",
    re.I,
)

ITALIAN_TOKEN_REGEX = re.compile(
    r"\b(?:dz\s*it|dazn|sky\s*sport|rai\s*sport|rai\s*[123]|italia\s*1|mediaset\s*1|canale\s*5|eurosport\s*[12]\s*it|sportitalia)\b",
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


def extract_proto_strings(buf: bytes, min_len: int = 3) -> list[str]:
    """Estrae tutte le stringhe UTF-8 leggibili da un payload Protobuf."""
    out = []
    pos = 0
    n = len(buf)
    while pos < n:
        try:
            tag, next_pos = read_varint(buf, pos)
            wire = tag & 0x07
            if wire == 0:  # varint
                _, pos = read_varint(buf, next_pos)
            elif wire == 1:  # 64-bit
                pos = next_pos + 8
            elif wire == 2:  # length-delimited
                length, start = read_varint(buf, next_pos)
                end = start + length
                if length > 0 and end <= n:
                    chunk = buf[start:end]
                    try:
                        s = chunk.decode("utf-8")
                        if len(s) >= min_len and all(c.isprintable() or c in " \t" for c in s):
                            out.append(s.strip())
                        else:
                            out.extend(extract_proto_strings(chunk, min_len))
                    except UnicodeDecodeError:
                        out.extend(extract_proto_strings(chunk, min_len))
                    pos = end
                else:
                    pos = next_pos + 1
            elif wire == 5:  # 32-bit
                pos = next_pos + 4
            else:
                pos += 1
        except Exception:
            pos += 1
    return out


def extract_ascii_tokens(blob: bytes) -> list[str]:
    return [m.group(0).decode("utf-8", errors="ignore") for m in re.finditer(rb"[a-zA-Z0-9._:/-]{2,}", blob)]


def build_context(browser, logs: list[str]):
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
                if "dd detect" in body or "use DEVTOOL!" in body:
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
            context = build_context(browser, logs)

            captured_event_urls = []
            seen_ev_urls = set()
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

            for api_u, raw_b in live_api_payloads:
                strings = extract_proto_strings(raw_b, min_len=3)
                slugs = [s for s in strings if "-vs-" in s.lower()]
                matches_txt = [s for s in strings if " vs " in s.lower()]
                it_hits = sorted(set(s for s in strings if ITALIAN_TOKEN_REGEX.search(s)))
                logs.append(
                    f"[{ts()}] [PROTOBUF] Estratte {len(strings)} stringhe | "
                    f"partite_vs={len(matches_txt)} | slugs={len(slugs)} | it_hits={it_hits[:10]}"
                )
                logs.append(f"[{ts()}] [PROTOBUF:SAMPLE-VS] {matches_txt[:15]}")
                logs.append(f"[{ts()}] [PROTOBUF:SAMPLE-SLUGS] {slugs[:15]}")
                for sl in dict.fromkeys(slugs):
                    # Conserva gli slug unici trovati nel protobuf
                    if sl not in seen_ev_urls:
                        seen_ev_urls.add(sl)
                        captured_event_urls.append(sl)

            logs.append(f"[{ts()}] [TOTALE] Slug partite estratti da Protobuf: {len(captured_event_urls)}")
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
