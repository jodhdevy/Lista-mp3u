import re
import time
import traceback
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime
from zoneinfo import ZoneInfo
from playwright.sync_api import sync_playwright

HOME_URLS = [
    "https://fctv33go.me/",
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
            with urllib.request.urlopen(req, timeout=12) as resp:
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
            logs.append(f"[{ts()}] [EPG] ERR {xml_url}: {type(e).__name__}: {e}")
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


def extract_ascii_tokens(blob: bytes) -> list[str]:
    return [m.group(0).decode("utf-8", errors="ignore") for m in re.finditer(rb"[a-zA-Z0-9._:/-]{2,}", blob)]


def attach_page_telemetry(page, tag: str, logs: list[str], capture_net: bool = True):
    page.on("close", lambda: logs.append(f"[{ts()}] [{tag}:EVENT] Pagina CHIUSA (url={page.url})"))
    page.on("crash", lambda: logs.append(f"[{ts()}] [{tag}:EVENT] Pagina CRASHATA (url={page.url})"))
    page.on("pageerror", lambda err: logs.append(f"[{ts()}] [{tag}:JS-ERR] {short(err, 300)}"))
    page.on(
        "console",
        lambda msg: logs.append(f"[{ts()}] [{tag}:CONSOLE:{msg.type}] {short(msg.text, 250)}")
        if msg.type in ("error", "warning")
        else None,
    )
    if capture_net:
        page.on(
            "requestfailed",
            lambda req: logs.append(
                f"[{ts()}] [{tag}:REQ-FAIL] {req.resource_type} {req.url} -> {req.failure}"
            )
            if not AD_DOMAINS_REGEX.search(req.url)
            else None,
        )


def build_context(browser, logs: list[str]):
    ctx = browser.new_context(
        locale="it-IT",
        timezone_id="Europe/Rome",
        user_agent=USER_AGENT,
        viewport={"width": 1366, "height": 768},
        ignore_https_errors=True,
    )
    ctx.add_init_script("""
        Object.defineProperty(navigator, 'webdriver', {get: () => undefined});
        Object.defineProperty(navigator, 'languages', {get: () => ['it-IT', 'it', 'en-US', 'en']});
        Object.defineProperty(navigator, 'plugins', {get: () => [1, 2, 3, 4, 5]});
        window.chrome = { runtime: {} };
        window.close = () => { console.warn('[BLOCKED] window.close() intercettato'); };
    """)
    ctx.route(
        AD_DOMAINS_REGEX,
        lambda r: (logs.append(f"[{ts()}] [AD-BLOCK] Bloccato {r.request.url[:110]}"), r.abort()),
    )
    return ctx


def main():
    t0 = time.monotonic()
    now_rome = datetime.now(ROME_TZ)
    logs = []
    errors = []
    results = []
    seen_streams = set()

    logs.append(f"[{ts()}] [INIT] Avvio scansione FCTV (UA={USER_AGENT})")
    logos_map, epg_map = load_epg_and_logos(logs)

    try:
        with sync_playwright() as p:
            logs.append(f"[{ts()}] [BROWSER] Avvio Chromium headless...")
            browser = p.chromium.launch(
                headless=True,
                args=[
                    "--no-sandbox",
                    "--disable-dev-shm-usage",
                    "--disable-gpu",
                    "--disable-blink-features=AutomationControlled",
                    "--disable-features=IsolateOrigins,site-per-process",
                ],
            )
            logs.append(f"[{ts()}] [BROWSER] Versione Chromium: {browser.version}")
            context = build_context(browser, logs)

            captured_event_urls = []
            seen_ev_urls = set()

            def on_new_page(new_pg):
                logs.append(f"[{ts()}] [POPUP] Nuova scheda rilevata (url iniziale={new_pg.url})")
                attach_page_telemetry(new_pg, "POPUP", logs, capture_net=False)
                try:
                    new_pg.wait_for_load_state("domcontentloaded", timeout=8000)
                    new_pg.wait_for_timeout(1200)
                    u = new_pg.url
                    logs.append(f"[{ts()}] [POPUP] URL dopo load: {u}")
                    if u.startswith("http") and ".html" in u and not AD_DOMAINS_REGEX.search(u):
                        if u not in seen_ev_urls:
                            seen_ev_urls.add(u)
                            captured_event_urls.append(u)
                            logs.append(f"[{ts()}] [POPUP-MATCH] Catturato URL partita: {u}")
                except Exception as e:
                    logs.append(f"[{ts()}] [POPUP] Eccezione: {type(e).__name__}: {short(e, 200)}")
                finally:
                    try:
                        if not new_pg.is_closed():
                            new_pg.close()
                    except Exception:
                        pass

            context.on("page", on_new_page)

            opened = False
            home_page = None
            for h_url in HOME_URLS:
                logs.append(f"[{ts()}] [HOME] Tentativo apertura {h_url} (browser.is_connected={browser.is_connected()})")
                try:
                    if not browser.is_connected():
                        logs.append(f"[{ts()}] [BROWSER] Riconnessione/riavvio Chromium...")
                        browser = p.chromium.launch(
                            headless=True,
                            args=[
                                "--no-sandbox",
                                "--disable-dev-shm-usage",
                                "--disable-gpu",
                                "--disable-blink-features=AutomationControlled",
                            ],
                        )
                        context = build_context(browser, logs)
                        context.on("page", on_new_page)

                    home_page = context.new_page()
                    attach_page_telemetry(home_page, "HOME", logs, capture_net=True)

                    def on_home_resp(resp):
                        u = resp.url
                        rt = resp.request.resource_type
                        ct = resp.headers.get("content-type", "")
                        if rt in ("document", "xhr", "fetch") or "/api/" in u:
                            try:
                                b = resp.body()
                                preview = ""
                                if "json" in ct or "text" in ct or "/api/" in u:
                                    preview = f" | body={short(b.decode('utf-8', errors='replace'), 220)}"
                                logs.append(
                                    f"[{ts()}] [HOME:NET] {resp.status} [{rt}] ({len(b)} B) ct={ct} -> {u}{preview}"
                                )
                                for tok in extract_ascii_tokens(b):
                                    if ".html" in tok and tok.startswith("http"):
                                        if tok not in seen_ev_urls:
                                            seen_ev_urls.add(tok)
                                            captured_event_urls.append(tok)
                                            logs.append(f"[{ts()}] [HOME:API-URL] Trovato link partita: {tok}")
                            except Exception as e:
                                logs.append(f"[{ts()}] [HOME:NET] {resp.status} [{rt}] -> {u} (body err: {type(e).__name__})")

                    home_page.on("response", on_home_resp)

                    nav_resp = home_page.goto(h_url, wait_until="commit", timeout=25000)
                    logs.append(
                        f"[{ts()}] [HOME] goto(commit) status={nav_resp.status if nav_resp else 'None'} "
                        f"url={home_page.url} is_closed={home_page.is_closed()}"
                    )
                    home_page.wait_for_timeout(6500)

                    if home_page.is_closed():
                        logs.append(f"[{ts()}] [HOME] Pagina risultata chiusa dopo attesa su {h_url}")
                        continue

                    title = home_page.title()
                    cur_u = home_page.url
                    dom_stats = home_page.evaluate("""() => ({
                        readyState: document.readyState,
                        aCount: document.querySelectorAll('a').length,
                        btnCount: document.querySelectorAll('button').length,
                        iframeCount: document.querySelectorAll('iframe').length,
                        bodyLen: (document.body && document.body.innerText) ? document.body.innerText.length : 0,
                        textSample: (document.body && document.body.innerText) ? document.body.innerText.slice(0, 500) : '',
                        htmlSample: document.documentElement ? document.documentElement.outerHTML.slice(0, 600) : ''
                    })""")
                    logs.append(
                        f"[{ts()}] [HOME:DOM] url={cur_u} | title='{title}' | ready={dom_stats['readyState']} "
                        f"| a={dom_stats['aCount']} btn={dom_stats['btnCount']} iframe={dom_stats['iframeCount']} "
                        f"textLen={dom_stats['bodyLen']}"
                    )
                    logs.append(f"[{ts()}] [HOME:TEXT] {short(dom_stats['textSample'], 500)}")
                    logs.append(f"[{ts()}] [HOME:HTML] {short(dom_stats['htmlSample'], 600)}")

                    if cur_u.startswith("http") and cur_u != "about:blank":
                        opened = True
                        break
                except Exception as e:
                    logs.append(f"[{ts()}] [HOME:EXC] Errore su {h_url}: {type(e).__name__}: {e}")
                    logs.append(traceback.format_exc().strip())
                    try:
                        if home_page and not home_page.is_closed():
                            home_page.close()
                    except Exception:
                        pass

            if opened and home_page and not home_page.is_closed():
                try:
                    lang_btn = home_page.locator("text=/English|Español|Português|Français|Deutsch/i").first
                    if lang_btn.is_visible(timeout=1200):
                        lbl_before = clean(lang_btn.inner_text())
                        lang_btn.click(timeout=1500)
                        home_page.wait_for_timeout(1000)
                        it_opt = home_page.locator("text=/^Italiano$/i").first
                        if it_opt.is_visible(timeout=1200):
                            it_opt.click(timeout=1500)
                            home_page.wait_for_timeout(2000)
                            logs.append(f"[{ts()}] [HOME:LANG] Cambiata lingua da '{lbl_before}' a 'Italiano'")
                        else:
                            logs.append(f"[{ts()}] [HOME:LANG] Menu aperto ('{lbl_before}') ma opzione 'Italiano' non visibile")
                    else:
                        logs.append(f"[{ts()}] [HOME:LANG] Pulsante lingua non trovato/non visibile")
                except Exception as e:
                    logs.append(f"[{ts()}] [HOME:LANG] Errore cambio lingua: {type(e).__name__}: {short(e, 180)}")

                try:
                    hrefs = home_page.eval_on_selector_all("a[href]", "els => els.map(e => e.href)")
                    logs.append(f"[{ts()}] [HOME:LINKS] Totale <a href> trovati: {len(hrefs)} | Primi 15: {hrefs[:15]}")
                    for h in hrefs:
                        if isinstance(h, str) and ".html" in h and h.startswith("http") and not AD_DOMAINS_REGEX.search(h):
                            if h not in seen_ev_urls:
                                seen_ev_urls.add(h)
                                captured_event_urls.append(h)
                except Exception as e:
                    logs.append(f"[{ts()}] [HOME:LINKS] Errore estrazione href: {type(e).__name__}: {e}")

                clicked_rows = set()
                for scroll_step in range(14):
                    if home_page.is_closed():
                        logs.append(f"[{ts()}] [SCROLL {scroll_step}] Interrotto: home_page chiusa")
                        break
                    vs_nodes = home_page.locator("text=/^VS$/i").all()
                    logs.append(
                        f"[{ts()}] [SCROLL {scroll_step}] Elementi 'VS' visibili: {len(vs_nodes)} "
                        f"| URL partite finora: {len(captured_event_urls)}"
                    )
                    for n_i, node in enumerate(vs_nodes):
                        try:
                            if not node.is_visible(timeout=150):
                                continue
                            box = node.bounding_box()
                            if not box:
                                continue
                            row_key = round(box["y"] / 25) + scroll_step * 100
                            if row_key in clicked_rows:
                                continue
                            clicked_rows.add(row_key)
                            logs.append(
                                f"[{ts()}] [CLICK-VS] step={scroll_step} idx={n_i} pos=({int(box['x'])},{int(box['y'])})"
                            )
                            node.click(timeout=1500)
                            home_page.wait_for_timeout(1500)
                        except Exception as e:
                            logs.append(f"[{ts()}] [CLICK-VS:ERR] step={scroll_step} idx={n_i}: {type(e).__name__}: {short(e, 150)}")
                            continue

                    home_page.mouse.wheel(0, 750)
                    home_page.wait_for_timeout(1200)
                    if len(captured_event_urls) >= 45:
                        break

                try:
                    if not home_page.is_closed():
                        home_page.close()
                except Exception:
                    pass

            logs.append(f"[{ts()}] [TOTALE] URL partite reali raccolti: {len(captured_event_urls)}")
            for u_i, u_val in enumerate(captured_event_urls, 1):
                logs.append(f"    #{u_i}: {u_val}")

            for idx_m, ev_url in enumerate(captured_event_urls[:50], 1):
                ev_page = context.new_page()
                attach_page_telemetry(ev_page, f"EV{idx_m}", logs, capture_net=False)
                captured_m3u8 = []
                api_tokens = []
                all_media_candidates = []

                def on_ev_req(req, b_m3u=captured_m3u8, b_cand=all_media_candidates):
                    u = req.url
                    if STREAM_URL_REGEX.search(u):
                        b_m3u.append(u)
                    if any(k in u.lower() for k in ("m3u8", "mpd", "stream", "live", "hls", "playlist", "chunk", "token")):
                        if not AD_DOMAINS_REGEX.search(u) and u not in b_cand:
                            b_cand.append(u)

                def on_ev_resp(resp, b_tok=api_tokens, b_m3u=captured_m3u8):
                    if "/api/" in resp.url and resp.status == 200:
                        try:
                            toks = extract_ascii_tokens(resp.body())
                            b_tok.extend(toks)
                            for t in toks:
                                if STREAM_URL_REGEX.search(t):
                                    b_m3u.append(t)
                        except Exception:
                            pass

                ev_page.on("request", on_ev_req)
                ev_page.on("response", on_ev_resp)

                try:
                    ev_page.goto(ev_url, wait_until="domcontentloaded", timeout=25000)
                    ev_page.wait_for_timeout(4500)
                except Exception as e:
                    logs.append(f"[{ts()}] [EVENTO {idx_m}] Errore apertura {ev_url}: {type(e).__name__}: {short(e, 180)}")
                    try:
                        if not ev_page.is_closed():
                            ev_page.close()
                    except Exception:
                        pass
                    continue

                if ev_page.is_closed():
                    logs.append(f"[{ts()}] [EVENTO {idx_m}] Scheda chiusa dal sito su {ev_url}")
                    continue

                slug_part = ev_url.split("/")[-1].split(".")[0]
                slug_part = re.sub(r"-\d+$", "", slug_part)
                match_title = clean(slug_part.replace("-", " ").title())
                try:
                    dom_t = clean(ev_page.title())
                    if dom_t and "FCTV" not in dom_t.upper() and len(dom_t) > 4:
                        match_title = dom_t.split("|")[0].strip()
                except Exception:
                    pass

                iframes = []
                try:
                    iframes = ev_page.eval_on_selector_all("iframe", "els => els.map(e => e.src)")
                except Exception:
                    pass

                visible_channels = []
                it_buttons = []
                for el in ev_page.locator("button, a, div, span").all():
                    try:
                        if not el.is_visible(timeout=120):
                            continue
                        txt = clean(el.inner_text(timeout=120))
                        if not (2 <= len(txt) <= 22):
                            continue
                        if re.search(r"\b(?:DZ|DAZN|SKY|ESPN|MOVISTAR|RAI|ITALIA\s*1|MEDIASET\s*1|CANALE\s*5|EUROSPORT|TYR|TNT|BT|BEIN|CANAL|IT|ITA)\b", txt, re.I):
                            if txt not in visible_channels:
                                visible_channels.append(txt)
                        if ITALIAN_BTN_REGEX.match(txt):
                            it_buttons.append((el, txt))
                    except Exception:
                        continue

                api_it_hits = sorted(set(t for t in api_tokens if ITALIAN_TOKEN_REGEX.search(t)))

                logs.append(
                    f"[{ts()}] [EVENTO {idx_m}] '{match_title}' | url={ev_url} "
                    f"| dom_canali={visible_channels} | dom_it={[b[1] for b in it_buttons]} "
                    f"| api_it={api_it_hits[:8]} | iframes={iframes} | m3u8={len(captured_m3u8)}"
                )

                for el, btn_label in it_buttons:
                    before = len(captured_m3u8)
                    try:
                        logs.append(f"[{ts()}] [EVENTO {idx_m}:CLICK-IT] Click su '{btn_label}'...")
                        el.click(timeout=1500)
                        ev_page.wait_for_timeout(3500)
                    except Exception as e:
                        logs.append(f"[{ts()}] [EVENTO {idx_m}:CLICK-ERR] '{btn_label}': {type(e).__name__}: {short(e, 160)}")

                    iframes_after = []
                    try:
                        iframes_after = ev_page.eval_on_selector_all("iframe", "els => els.map(e => e.src)")
                    except Exception:
                        pass

                    new_streams = captured_m3u8[before:] or captured_m3u8
                    logs.append(
                        f"[{ts()}] [EVENTO {idx_m}:POST-CLICK] '{btn_label}' -> nuovi_m3u8={len(new_streams)} "
                        f"| candidati_media={all_media_candidates[:6]} | iframes_after={iframes_after}"
                    )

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
