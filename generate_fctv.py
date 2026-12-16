import re
import traceback
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime
from urllib.parse import urlparse
from zoneinfo import ZoneInfo
from playwright.sync_api import sync_playwright

ENTRY_URLS = [
    "https://www.fctv33go.me/it",
    "https://nadia05bp.hjhf42ballooni4myqoterm.sbs/it/",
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
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
    " (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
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
    r"rai\s*(?:sport|[123])|italia\s*1|canale\s*5|eurosport\s*[12]\s*it|sportitalia|it|ita|italian[oa]?)$",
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
    elif re.search(r"\bSKY\b", lbl):
        ch_name = lbl if "SKY" in lbl else "SKY SPORT"
    elif re.search(r"\bRAI\b", lbl):
        ch_name = lbl
    elif re.search(r"\bEUROSPORT\b", lbl):
        ch_name = lbl
    else:
        ch_name = lbl or "DAZN 1"

    key = normalize_channel_key(ch_name)
    logo = logos_map.get(key) or logos_map.get("dazn 1", "")
    tvg_id = epg_map.get(key) or epg_map.get("dazn 1", "")
    return ch_name, logo, tvg_id


def extract_ascii_tokens(blob: bytes) -> list[str]:
    return [m.group(0).decode("utf-8", errors="ignore") for m in re.finditer(rb"[a-zA-Z0-9._:/-]{2,}", blob)]


def infer_sport_from_comp(comp_slug: str) -> str:
    c = comp_slug.lower()
    if "basketball" in c or "nba" in c or "euroleague" in c or "acb" in c:
        return "basketball"
    if "tennis" in c or "atp" in c or "wta" in c or "challenger" in c:
        return "tennis"
    if "ice-hockey" in c or "nhl" in c or "khl" in c or "hockey" in c:
        return "ice-hockey"
    if "volleyball" in c:
        return "volleyball"
    if "handball" in c:
        return "handball"
    if "snooker" in c:
        return "snooker"
    return "football"


def build_matches_from_blob(blob: bytes, player_origin: str, logs: list[str]) -> list[dict]:
    tokens = extract_ascii_tokens(blob)
    matches = []
    seen = set()

    for i, tok in enumerate(tokens):
        if re.fullmatch(r"[a-z0-9-]+-vs-[a-z0-9-]+", tok):
            comp_slug = ""
            if i + 1 < len(tokens) and re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)+", tokens[i + 1]):
                if not tokens[i + 1].endswith((".png", ".jpg", ".jpeg", ".svg", ".webp")):
                    comp_slug = tokens[i + 1]
            if comp_slug:
                sport = infer_sport_from_comp(comp_slug)
                ev_url = f"{player_origin}/it/{sport}/{comp_slug}/{tok}.html?icg=SVQ"
                if ev_url not in seen:
                    seen.add(ev_url)
                    matches.append({
                        "sport": sport,
                        "title": tok.replace("-", " ").title(),
                        "url": ev_url,
                    })

    logs.append(f"[PROTO] Eventi ricostruiti da slug '-vs-': {len(matches)}")
    for m in matches[:10]:
        logs.append(f"  * [{m['sport']}] {m['title']} -> {m['url']}")
    return matches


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
                viewport={"width": 1366, "height": 900},
                ignore_https_errors=True,
            )
            context.add_init_script("""
                Object.defineProperty(navigator, 'webdriver', {get: () => undefined});
                window.chrome = { runtime: {} };
                window.close = () => {};
            """)
            context.route(AD_DOMAINS_REGEX, lambda r: r.abort())

            player_origin = FALLBACK_PLAYER_ORIGIN
            live_blobs = []
            dom_matches = []

            def collect_dom_links(pg, label: str):
                try:
                    info = pg.evaluate("""() => {
                        const anchors = Array.from(document.querySelectorAll('a[href]')).map(a => ({
                            href: a.href,
                            text: (a.innerText || '').trim()
                        }));
                        const bodyTxt = (document.body && document.body.innerText || '').replace(/\s+/g, ' ').trim();
                        return {
                            title: document.title,
                            url: location.href,
                            anchorsCount: anchors.length,
                            sampleAnchors: anchors.slice(0, 15),
                            allAnchors: anchors,
                            bodySnippet: bodyTxt.slice(0, 350)
                        };
                    }""")
                    logs.append(
                        f"[DOM-{label}] url={info.get('url')} | title={info.get('title')} "
                        f"| anchors={info.get('anchorsCount')} | text={info.get('bodySnippet')}"
                    )
                    for item in info.get("sampleAnchors", [])[:8]:
                        logs.append(f"   link: {item.get('text')[:40]} -> {item.get('href')}")
                    for item in info.get("allAnchors", []):
                        h = item.get("href", "")
                        if ".html" in h and any(
                            sp in h for sp in ["/football/", "/basketball/", "/tennis/", "/ice-hockey/", "/volleyball/", "/handball/", "/motorsport/", "/snooker/"]
                        ):
                            slug = h.split("/")[-1].split(".")[0]
                            title = clean(item.get("text")) or slug.replace("-", " ").title()
                            dom_matches.append({"sport": "live", "title": title, "url": h})
                except Exception as e:
                    logs.append(f"[DOM-{label}] Errore ispezione: {type(e).__name__}")

            def attach_api_listener(pg, label="HOME"):
                def on_resp(resp):
                    u = resp.url
                    ct = resp.headers.get("content-type", "")
                    if any(k in u for k in ["/api/", "match", "live", "schedule", "proto"]) or "octet-stream" in ct or "protobuf" in ct:
                        try:
                            b = resp.body()
                            logs.append(f"[NET-{label}] {resp.status} ({len(b)} B) [{ct[:30]}] -> {u}")
                            if len(b) > 800:
                                live_blobs.append(b)
                        except Exception:
                            pass

                pg.on("response", on_resp)

            def on_popup_page(new_pg):
                attach_api_listener(new_pg, "POPUP")
                try:
                    new_pg.wait_for_load_state("domcontentloaded", timeout=8000)
                    new_pg.wait_for_timeout(5000)
                    u = new_pg.url
                    if u.startswith("http") and "fctv33go" not in u and not AD_DOMAINS_REGEX.search(u):
                        pu = urlparse(u)
                        nonlocal player_origin
                        player_origin = f"{pu.scheme}://{pu.netloc}"
                        logs.append(f"[POPUP] Dominio lungo attivo: {player_origin}")
                    collect_dom_links(new_pg, "POPUP")
                except Exception:
                    pass

            context.on("page", on_popup_page)

            for entry in ENTRY_URLS:
                if dom_matches or live_blobs:
                    break
                page = context.new_page()
                attach_api_listener(page, "HOME")
                logs.append(f"[HOME] Apertura {entry} ...")
                try:
                    page.goto(entry, wait_until="domcontentloaded", timeout=25000)
                    page.wait_for_timeout(5000)
                    # Simula interazione utente per innescare eventuale redirect/popunder
                    try:
                        page.mouse.click(680, 420)
                        page.wait_for_timeout(4500)
                    except Exception:
                        pass
                    if page.url.startswith("http") and "fctv33go" not in page.url and page.url != "about:blank":
                        pu = urlparse(page.url)
                        player_origin = f"{pu.scheme}://{pu.netloc}"
                    collect_dom_links(page, "HOME")
                except Exception as e:
                    logs.append(f"[HOME] Nota su {entry}: {type(e).__name__}")
                finally:
                    try:
                        page.close()
                    except Exception:
                        pass

            matches = list(dom_matches)
            for b in live_blobs:
                matches.extend(build_matches_from_blob(b, player_origin, logs))

            unique_matches = []
            seen_ev = set()
            for m in matches:
                if m["url"] not in seen_ev:
                    seen_ev.add(m["url"])
                    unique_matches.append(m)

            logs.append(f"[TOTALE] Eventi unici da scansionare: {len(unique_matches)}")

            for idx_m, m in enumerate(unique_matches[:50], 1):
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
                    ev_page.goto(m["url"], wait_until="domcontentloaded", timeout=25000)
                    ev_page.wait_for_timeout(4000)
                except Exception as e:
                    logs.append(f"[EVENTO {idx_m}] Errore {m['title']}: {type(e).__name__}")
                    ev_page.close()
                    continue

                visible_channels = []
                it_buttons = []
                if ev_page.url != "about:blank":
                    for el in ev_page.locator("button, a, div, span").all():
                        try:
                            if not el.is_visible(timeout=120):
                                continue
                            txt = clean(el.inner_text(timeout=120))
                            if not (2 <= len(txt) <= 22):
                                continue
                            if re.search(r"\b(?:DZ|DAZN|SKY|ESPN|MOVISTAR|RAI|EUROSPORT|TYR|TNT|BT|BEIN|CANAL)\b", txt, re.I):
                                if txt not in visible_channels:
                                    visible_channels.append(txt)
                            if ITALIAN_BTN_REGEX.match(txt):
                                it_buttons.append((el, txt))
                        except Exception:
                            continue

                api_it_hits = sorted(set(t for t in api_tokens if ITALIAN_TOKEN_REGEX.search(t)))

                if idx_m <= 12 or it_buttons or api_it_hits:
                    logs.append(
                        f"[EVENTO {idx_m}] {m['title']} | url={ev_page.url} "
                        f"| dom_canali={visible_channels} | dom_it={[b[1] for b in it_buttons]} "
                        f"| api_it={api_it_hits[:8]} | m3u8={len(captured_m3u8)}"
                    )

                for el, btn_label in it_buttons:
                    before = len(captured_m3u8)
                    try:
                        el.click(timeout=1500)
                        ev_page.wait_for_timeout(3000)
                    except Exception:
                        pass

                    new_streams = captured_m3u8[before:] or captured_m3u8
                    ch_label, logo_url, tvg_id = resolve_meta(btn_label, logos_map, epg_map)
                    for s_url in dict.fromkeys(new_streams):
                        if s_url in seen_streams:
                            continue
                        seen_streams.add(s_url)
                        full_title = clean(f"[IT] {m['title']} ({ch_label})")
                        results.append({
                            "name": full_title,
                            "url": s_url,
                            "logo": logo_url,
                            "tvg_id": tvg_id,
                            "channel": ch_label,
                            "referer": m["url"],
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
