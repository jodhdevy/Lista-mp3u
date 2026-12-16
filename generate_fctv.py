import json
import re
import traceback
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime
from urllib.parse import urljoin, urlparse
from zoneinfo import ZoneInfo
from playwright.sync_api import sync_playwright

ENTRY_URLS = [
    "https://nadia05bp.hjhf42ballooni4myqoterm.sbs/it/",
    "https://www.fctv33go.me/it",
]

DIRECT_LIVE_API = (
    "https://apis-data-defra10.tcpwe138stya.ru/"
    "sfvergcf6f6851a20b025d252eac70a75a6cc4e/api/match/live?sportType=0&language=8&stream=true"
)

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
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
    " (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)

HTTP_HEADERS = {
    "User-Agent": USER_AGENT,
    "Accept-Language": "it-IT,it;q=0.9,en;q=0.8",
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

ITALIAN_KEYWORDS = re.compile(
    r"\b(?:it|ita|italian|italiano|italiana|italy|italia|"
    r"sky\s*sport|dazn|rai\s*sport|rai\s*[123]|italia\s*1|canale\s*5|sportitalia|eurosport\s*[12])\b",
    re.I,
)

STREAM_URL_REGEX = re.compile(r"https?://[^\s\"'<>]+?\.(?:m3u8|mpd|ts)(?:\?[^\s\"'<>]*)?", re.I)


def clean(val) -> str:
    return re.sub(r"\s+", " ", str(val or "")).replace('"', "").replace(",", " ").strip()


def normalize_channel_key(name: str) -> str:
    txt = str(name or "").lower()
    txt = re.sub(r"\[[^\]]*\]|\([^\)]*\)", " ", txt)
    txt = re.sub(r"[^a-z0-9]+", " ", txt).strip()
    if not txt:
        return ""
    txt = re.sub(r"\brai\s*uno\b|\brai\s*1\b", "rai 1", txt)
    txt = re.sub(r"\brai\s*due\b|\brai\s*2\b", "rai 2", txt)
    txt = re.sub(r"\brai\s*tre\b|\brai\s*3\b", "rai 3", txt)
    txt = re.sub(r"\bcanale\s*5\b", "canale 5", txt)
    txt = re.sub(r"\bitalia\s*1\b", "italia 1", txt)
    txt = re.sub(r"\bsport\s+italia\b", "sportitalia", txt)
    txt = re.sub(r"\bzona\s+dazn\b", "dazn 1", txt)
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
            req = urllib.request.Request(xml_url, headers=HTTP_HEADERS)
            with urllib.request.urlopen(req, timeout=12) as resp:
                raw_xml = resp.read()
            root = ET.fromstring(raw_xml)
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
        except Exception:
            pass
    return logos, epg_ids


def resolve_meta(text_hint: str, logos_map: dict, epg_map: dict) -> tuple[str, str, str]:
    m_ch = re.search(
        r"\b(sky sport uno|sky sport calcio|sky sport max|sky sport arena|sky sport f1|"
        r"sky sport motogp|sky sport tennis|sky sport nba|sky sport|dazn 1|dazn|"
        r"eurosport 1|eurosport 2|rai sport|rai 1|rai 2|rai 3|italia 1|canale 5|tv8|nove|sportitalia)\b",
        text_hint or "",
        re.I,
    )
    ch_name = clean(m_ch.group(1)).upper() if m_ch else "DAZN 1"
    key = normalize_channel_key(ch_name)
    logo = logos_map.get(key) or logos_map.get("dazn 1", "")
    tvg_id = epg_map.get(key) or epg_map.get("dazn 1", "")
    return ch_name, logo, tvg_id


def fetch_direct_api(logs: list[str]) -> dict | list | None:
    """Chiama direttamente l'API JSON delle dirette con Origin/Referer del mirror."""
    hdrs = {
        "User-Agent": USER_AGENT,
        "Accept": "application/json, text/plain, */*",
        "Accept-Language": "it-IT,it;q=0.9",
        "Origin": "https://nadia05bp.hjhf42ballooni4myqoterm.sbs",
        "Referer": "https://nadia05bp.hjhf42ballooni4myqoterm.sbs/it/",
    }
    try:
        req = urllib.request.Request(DIRECT_LIVE_API, headers=hdrs)
        with urllib.request.urlopen(req, timeout=20) as resp:
            raw = resp.read().decode("utf-8", errors="ignore")
        logs.append(f"[API DIRECT] Status 200 | len={len(raw)} | snippet={clean(raw)[:300]}")
        return json.loads(raw)
    except Exception as e:
        logs.append(f"[API DIRECT] Errore: {type(e).__name__} - {e}")
        return None


def main():
    now_rome = datetime.now(ROME_TZ)
    logs = []
    errors = []
    results = []
    seen_streams = set()

    logos_map, epg_map = load_epg_and_logos(logs)

    # 1. Prova prima chiamata diretta all'API JSON intercettata
    api_payload = fetch_direct_api(logs)
    captured_api_responses = []
    if api_payload is not None:
        captured_api_responses.append((DIRECT_LIVE_API, api_payload))

    # 2. Avvia Playwright con blocco anti-redirect verso about:blank per catturare API e m3u8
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
                locale="it-IT",
                timezone_id="Europe/Rome",
                user_agent=USER_AGENT,
                viewport={"width": 1366, "height": 900},
                ignore_https_errors=True,
            )

            # Evita rilevamento headless e blocca redirect su about:blank
            context.add_init_script("""
                Object.defineProperty(navigator, 'webdriver', {get: () => undefined});
                window.chrome = { runtime: {} };
                const origAssign = window.location.assign.bind(window.location);
                const origReplace = window.location.replace.bind(window.location);
                window.location.assign = (u) => { if (!String(u).startsWith('about:')) origAssign(u); };
                window.location.replace = (u) => { if (!String(u).startsWith('about:')) origReplace(u); };
            """)

            page = context.new_page()

            # Blocca navigazioni verso about:blank
            page.route("about:blank*", lambda route: route.abort())

            def on_response(resp):
                u = resp.url
                if "/api/" in u or "match" in u or "stream" in u or "live" in u:
                    ct = resp.headers.get("content-type", "")
                    if "json" in ct or "/api/" in u:
                        try:
                            txt = resp.text()
                            logs.append(f"[API CAPTURED] {resp.status} {u} -> {clean(txt)[:260]}")
                            data = json.loads(txt)
                            captured_api_responses.append((u, data))
                        except Exception:
                            pass

            page.on("response", on_response)

            for entry in ENTRY_URLS:
                try:
                    logs.append(f"[PROBE] Apertura {entry} ...")
                    resp = page.goto(entry, wait_until="networkidle", timeout=35000)
                    page.wait_for_timeout(4000)
                    status = resp.status if resp else "NO_RESP"
                    title = clean(page.title())
                    html = page.content()
                    logs.append(f"[PROBE] status={status} | url={page.url} | title='{title}' | len={len(html)}")
                    if len(html) > 500 and page.url != "about:blank":
                        break
                except Exception as e:
                    logs.append(f"[PROBE] Eccezione {entry}: {type(e).__name__} - {e}")

            browser.close()
    except Exception:
        errors.append(traceback.format_exc())

    # 3. Analizza eventuali payload JSON raccolti per ispezionarne la struttura
    logs.append(f"[SUMMARY] Risposte API JSON raccolte: {len(captured_api_responses)}")
    for api_url, payload in captured_api_responses:
        items = []
        if isinstance(payload, list):
            items = payload
        elif isinstance(payload, dict):
            for k in ("data", "matches", "list", "items", "result", "records"):
                if isinstance(payload.get(k), list):
                    items = payload[k]
                    break
        logs.append(f"  * {api_url} -> elementi lista trovati: {len(items)}")
        if items and isinstance(items[0], dict):
            logs.append(f"    Chiavi primo elemento: {list(items[0].keys())}")
            logs.append(f"    Esempio primo elemento: {clean(json.dumps(items[0], ensure_ascii=False))[:350]}")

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
        out.append(item["url"])

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        f.write("\n".join(out) + "\n")

    dbg = [
        f"ORA SCANSIONE (IT): {now_rome.strftime('%Y-%m-%d %H:%M')}",
        f"LIVE ITALIANE TROVATE: {len(results)}",
        "--- LOG DETTAGLIATO ---",
        *logs,
    ]
    if errors:
        dbg += ["--- ERRORI ---", *errors]

    with open(DEBUG_FILE, "w", encoding="utf-8") as f:
        f.write("\n".join(dbg) + "\n")


if __name__ == "__main__":
    main()
