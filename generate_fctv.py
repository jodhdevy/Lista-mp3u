import re
import traceback
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime
from urllib.parse import urlparse
from zoneinfo import ZoneInfo
from playwright.sync_api import sync_playwright

HOME_URLS = [
    "https://fctv33go.me/",
    "https://www.fctv33go.me/",
]
FALLBACK_PLAYER_ORIGIN = "https://nadia05bp.hjhf42ballooni4myqoterm.sbs"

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
    "Mozilla/5.0 (Linux; Android 14; SM-S938B) AppleWebKit/537.36"
    " (KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36"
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
    r"rai\s*(?:sport|[123])|italia\s*1|canale\s*5|tv\s*8|nove|eurosport\s*[12]\s*it|sportitalia|it|ita|italian[oa]?)$",
    re.I,
)

ITALIAN_TOKEN_REGEX = re.compile(
    r"\b(?:dz\s*it|dazn|sky\s*sport|rai\s*sport|rai\s*[123]|italia\s*1|canale\s*5|eurosport\s*[12]\s*it|sportitalia)\b",
    re.I,
)

STREAM_URL_REGEX = re.compile(r"https?://[^\s\"'<>]+?\.(?:m3u8|mpd|ts)(?:\?[^\s\"'<>]*)?", re.I)

AD_DOMAINS_REGEX = re.compile(
    r"luugy\.com|yandex\.ru|ukankingwithea\.com|google\.com/ServiceLogin|facebook\.com/login|doubleclick\.net",
    re.I,
)


def clean(val) -> str:
    return re.sub(r"\s+", " ", str(val or "")).replace('"', "").replace(",", " ").strip()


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
    txt = re.sub(r"\bitalia\s*1\b", "italia 1", txt)
    txt = re.sub(r"\bsport\s+italia\b", "sportitalia", txt)
    txt = re.sub(r"\bsky\s+sports?\b", "sky sport", txt)
    txt = re.sub(r"\beurosport\s*1\b", "eurosport 1", txt)
    txt = re.sub(r"\beurosport\s*2\b", "eurosport 2", txt)
    drop = {"it", "ita", "italy", "italia", "italian", "italiano", "hd", "fhd", "uhd", "4k", "sd", "tv"}
    return " ".join(t for t in txt.split() if t not in drop)


def load_epg_and_logos() -> tuple[dict, dict]:
    logos = dict(DEFAULT_LOGOS)
    epg_ids = {}
    for xml_url in OPEN_EPG_URLS:
        try:
            req = urllib.request.Request(xml_url, headers={"User-Agent": USER_AGENT})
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


def resolve_meta(btn_label: str, logos_map: dict, epg_map: dict) -> tuple[str, str, str]:
    lbl = clean(btn_label).upper()
    if re.search(r"\bDZ\s*IT\b|\bDAZN\b", lbl):
        ch_name = "DAZN 1"
    elif re.search(r"\bITALIA\s*1\b", lbl):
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


def main():
    now_rome = datetime.now(ROME_TZ)
    logs = []
    errors = []
    results = []
    seen_streams = set()

    logos_map, epg_map = load_epg_and_logos()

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
                viewport={"width": 412, "height": 915},
                is_mobile=True,
                has_touch=True,
                ignore_https_errors=True,
            )
            context.add_init_script("""
                Object.defineProperty(navigator, 'webdriver', {get: () => undefined});
                window.close = () => {};
            """)
            context.route(AD_DOMAINS_REGEX, lambda r: r.abort())

            captured_event_urls = []
            seen_ev_urls = set()

            def on_new_page(new_pg):
                try:
                    new_pg.wait_for_load_state("domcontentloaded", timeout=8000)
                    new_pg.wait_for_timeout(1500)
                    u = new_pg.url
                    if u.startswith("http") and ".html" in u and not AD_DOMAINS_REGEX.search(u):
                        if u not in seen_ev_urls:
                            seen_ev_urls.add(u)
                            captured_event_urls.append(u)
                            logs.append(f"[POPUP-MATCH] Catturato URL partita: {u}")
                except Exception:
                    pass
                finally:
                    try:
                        new_pg.close()
                    except Exception:
                        pass

            context.on("page", on_new_page)

            home_page = context.new_page()

            def on_home_resp(resp):
                u = resp.url
                if "/api/" in u and "common/params" not in u:
                    try:
                        b = resp.body()
                        logs.append(f"[API-HOME] {resp.status} ({len(b)} B) -> {u}")
                        for tok in extract_ascii_tokens(b):
                            if ".html" in tok and tok.startswith("http"):
                                if tok not in seen_ev_urls:
                                    seen_ev_urls.add(tok)
                                    captured_event_urls.append(tok)
                    except Exception:
                        pass

            home_page.on("response", on_home_resp)

            opened = False
            for h_url in HOME_URLS:
                logs.append(f"[HOME] Apertura {h_url} ...")
                try:
                    home_page.goto(h_url, wait_until="domcontentloaded", timeout=25000)
                    home_page.wait_for_timeout(6000)
                    title = home_page.title()
                    cur_u = home_page.url
                    logs.append(f"[HOME] Caricato url={cur_u} | title={title}")
                    if cur_u.startswith("http") and cur_u != "about:blank":
                        opened = True
                        break
                except Exception as e:
                    logs.append(f"[HOME] Errore su {h_url}: {type(e).__name__}")

            if opened:
                try:
                    lang_btn = home_page.locator("text=/English|Español|Português|Français|Deutsch/i").first
                    if lang_btn.is_visible(timeout=1000):
                        lang_btn.click(timeout=1500)
                        home_page.wait_for_timeout(1000)
                        it_opt = home_page.locator("text=/^Italiano$/i").first
                        if it_opt.is_visible(timeout=1000):
                            it_opt.click(timeout=1500)
                            home_page.wait_for_timeout(2000)
                            logs.append("[HOME] Lingua impostata su Italiano")
                except Exception:
                    pass

                clicked_rows = set()
                for scroll_step in range(14):
                    vs_nodes = home_page.locator("text=/^VS$/i").all()
                    logs.append(f"[SCROLL {scroll_step}] Elementi 'VS' visibili: {len(vs_nodes)}")
                    for node in vs_nodes:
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
                            node.click(timeout=1500)
                            home_page.wait_for_timeout(1800)
                        except Exception:
                            continue

                    home_page.mouse.wheel(0, 750)
                    home_page.wait_for_timeout(1500)
                    if len(captured_event_urls) >= 45:
                        break

            home_page.close()

            logs.append(f"[TOTALE] URL partite reali raccolti: {len(captured_event_urls)}")

            for idx_m, ev_url in enumerate(captured_event_urls[:50], 1):
                ev_page = context.new_page()
                captured_m3u8 = []
                api_tokens = []

                def on_ev_req(req, b_m3u=captured_m3u8):
                    if STREAM_URL_REGEX.search(req.url):
                        b_m3u.append(req.url)

                def on_ev_resp(resp, b_tok=api_tokens):
                    if "/api/" in resp.url and resp.status == 200:
                        try:
                            toks = extract_ascii_tokens(resp.body())
                            b_tok.extend(toks)
                            for t in toks:
                                if STREAM_URL_REGEX.search(t):
                                    captured_m3u8.append(t)
                        except Exception:
                            pass

                ev_page.on("request", on_ev_req)
                ev_page.on("response", on_ev_resp)

                try:
                    ev_page.goto(ev_url, wait_until="domcontentloaded", timeout=25000)
                    ev_page.wait_for_timeout(4500)
                except Exception as e:
                    logs.append(f"[EVENTO {idx_m}] Errore apertura {ev_url}: {type(e).__name__}")
                    ev_page.close()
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

                visible_channels = []
                it_buttons = []
                for el in ev_page.locator("button, a, div, span").all():
                    try:
                        if not el.is_visible(timeout=120):
                            continue
                        txt = clean(el.inner_text(timeout=120))
                        if not (2 <= len(txt) <= 22):
                            continue
                        if re.search(r"\b(?:DZ|DAZN|SKY|ESPN|MOVISTAR|RAI|ITALIA\s*1|CANALE\s*5|EUROSPORT|TYR|TNT|BT|BEIN|CANAL)\b", txt, re.I):
                            if txt not in visible_channels:
                                visible_channels.append(txt)
                        if ITALIAN_BTN_REGEX.match(txt):
                            it_buttons.append((el, txt))
                    except Exception:
                        continue

                api_it_hits = sorted(set(t for t in api_tokens if ITALIAN_TOKEN_REGEX.search(t)))

                if idx_m <= 15 or it_buttons or api_it_hits:
                    logs.append(
                        f"[EVENTO {idx_m}] {match_title} | dom_canali={visible_channels} "
                        f"| dom_it={[b[1] for b in it_buttons]} | api_it={api_it_hits[:6]} | m3u8={len(captured_m3u8)}"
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

                ev_page.close()

            browser.close()
    except Exception:
        errors.append(traceback.format_exc())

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
        f"ORA SCANSIONE (IT): {now_rome.strftime('%Y-%m-%d %H:%M')}",
        f"LIVE ITALIANE TROVATE: {len(results)}",
        "--- LOG DETTAGLIATO ---",
        *logs,
        "--- EVENTI ESTRATTI ---",
        *[f"  - {r['name']} | Canale: {r['channel']} | EPG: {r['tvg_id'] or 'NO'} -> {r['url']}" for r in results],
    ]
    if errors:
        dbg += ["--- ERRORI ---", *errors]

    with open(DEBUG_FILE, "w", encoding="utf-8") as f:
        f.write("\n".join(dbg) + "\n")


if __name__ == "__main__":
    main()
