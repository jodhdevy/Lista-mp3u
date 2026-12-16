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


def parse_protobuf_strings(blob: bytes) -> list[str]:
    out = []
    n = len(blob)
    i = 0

    def read_varint(pos: int):
        val = 0
        shift = 0
        while pos < n:
            b = blob[pos]
            pos += 1
            val |= (b & 0x7F) << shift
            if not (b & 0x80):
                return val, pos
            shift += 7
            if shift > 63:
                return None, pos
        return None, pos

    while i < n:
        tag, next_i = read_varint(i)
        if tag is None:
            i += 1
            continue
        wire_type = tag & 0x07
        if wire_type == 0:
            _, i = read_varint(next_i)
        elif wire_type == 1:
            i = next_i + 8
        elif wire_type == 5:
            i = next_i + 4
        elif wire_type == 2:
            length, data_start = read_varint(next_i)
            if length is not None and 0 < length <= (n - data_start):
                chunk = blob[data_start:data_start + length]
                nested = parse_protobuf_strings(chunk)
                if nested:
                    out.extend(nested)
                else:
                    try:
                        s = chunk.decode("utf-8")
                        if len(s) >= 2 and all(c.isprintable() or c in "\t\n\r" for c in s):
                            out.append(s.strip())
                    except UnicodeDecodeError:
                        pass
                i = data_start + length
            else:
                i = next_i
        else:
            i += 1
    return out


def extract_matches_from_blobs(blobs: list[bytes], player_origin: str, logs: list[str]) -> list[dict]:
    matches = []
    seen = set()
    sports = {
        "football", "soccer", "basketball", "tennis", "volleyball", "handball",
        "ice-hockey", "baseball", "american-football", "motorsport",
        "boxing", "mma", "snooker", "table-tennis",
    }

    for blob in blobs:
        strings = parse_protobuf_strings(blob)
        if len(strings) < 10:
            strings = [m.group(0).decode("utf-8", errors="ignore") for m in re.finditer(rb"[a-zA-Z0-9._:/-]{3,}", blob)]
        logs.append(f"[PROTO] Analisi blob {len(blob)} bytes -> {len(strings)} token (sample: {strings[:20]})")

        for idx, tok in enumerate(strings):
            if tok in sports and idx + 2 < len(strings):
                comp_slug = strings[idx + 1]
                match_slug = strings[idx + 2]
                if re.fullmatch(r"[a-z0-9-]+-\d+", comp_slug) and re.fullmatch(r"[a-z0-9-]+", match_slug):
                    page_url = f"{player_origin}/it/{tok}/{comp_slug}/{match_slug}.html?icg=SVQ"
                    if page_url not in seen:
                        seen.add(page_url)
                        title = match_slug.replace("-", " ").title()
                        matches.append({
                            "sport": tok,
                            "competition": comp_slug,
                            "title": title,
                            "page_url": page_url,
                        })

    logs.append(f"[PROTO] Totale partite live ricostruite su {player_origin}: {len(matches)}")
    return matches


def inspect_player_page(player_page, title: str, ref_url: str, logos_map: dict, epg_map: dict, seen_streams: set, logs: list[str], idx_m: int) -> list[dict]:
    extracted = []
    captured_m3u8 = []

    def on_req(req, b_m3u=captured_m3u8):
        if STREAM_URL_REGEX.search(req.url):
            b_m3u.append(req.url)

    player_page.on("request", on_req)
    try:
        player_page.wait_for_load_state("domcontentloaded", timeout=20000)
        player_page.wait_for_timeout(3500)
    except Exception:
        pass

    all_btns = player_page.locator("button, a, div, span").all()
    visible_channels = []
    it_buttons = []

    for el in all_btns:
        try:
            if not el.is_visible(timeout=150):
                continue
            txt = clean(el.inner_text(timeout=150))
            if not (2 <= len(txt) <= 22):
                continue
            if re.search(r"\b(?:DZ|DAZN|SKY|ESPN|MOVISTAR|RAI|EUROSPORT|TYR|TNT|BT|BEIN|CANAL)\b", txt, re.I):
                if txt not in visible_channels:
                    visible_channels.append(txt)
            if ITALIAN_BTN_REGEX.match(txt):
                it_buttons.append((el, txt))
        except Exception:
            continue

    if idx_m <= 12 or it_buttons:
        logs.append(
            f"[MATCH {idx_m}] {title} | url={player_page.url} | canali={visible_channels} | italiani={[b[1] for b in it_buttons]}"
        )

    for el, btn_label in it_buttons:
        before_count = len(captured_m3u8)
        try:
            el.click(timeout=1500)
            player_page.wait_for_timeout(3000)
        except Exception:
            pass

        new_streams = captured_m3u8[before_count:] or captured_m3u8
        try:
            for m_s in STREAM_URL_REGEX.finditer(player_page.content()):
                if m_s.group(0) not in new_streams:
                    new_streams.append(m_s.group(0))
        except Exception:
            pass

        ch_label, logo_url, tvg_id = resolve_meta(btn_label, logos_map, epg_map)
        for s_url in dict.fromkeys(new_streams):
            if s_url in seen_streams:
                continue
            seen_streams.add(s_url)
            full_title = clean(f"[IT] {title} ({ch_label})")
            extracted.append({
                "name": full_title,
                "url": s_url,
                "logo": logo_url,
                "tvg_id": tvg_id,
                "channel": ch_label,
                "referer": ref_url,
            })

    return extracted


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
                viewport={"width": 1280, "height": 900},
                ignore_https_errors=True,
            )
            context.add_init_script("""
                Object.defineProperty(navigator, 'webdriver', {get: () => undefined});
                window.chrome = { runtime: {} };
            """)
            context.route(AD_DOMAINS_REGEX, lambda r: r.abort())

            player_origin = FALLBACK_PLAYER_ORIGIN
            captured_live_blobs = []

            def attach_listeners(pg):
                def on_resp(resp):
                    u = resp.url
                    if "/api/match/live" in u and resp.status == 200:
                        try:
                            body = resp.body()
                            if len(body) > 200:
                                captured_live_blobs.append(body)
                                logs.append(f"[NET] Catturato /api/match/live ({len(body)} bytes) da {u}")
                        except Exception:
                            pass

                pg.on("response", on_resp)

            def on_new_page(new_pg):
                attach_listeners(new_pg)
                try:
                    new_pg.wait_for_load_state("domcontentloaded", timeout=10000)
                    u = new_pg.url
                    if u.startswith("http") and "fctv33go" not in u and not AD_DOMAINS_REGEX.search(u):
                        pu = urlparse(u)
                        nonlocal player_origin
                        player_origin = f"{pu.scheme}://{pu.netloc}"
                        logs.append(f"[POPUP] Rilevato dominio lungo attivo: {player_origin}")
                except Exception:
                    pass

            context.on("page", on_new_page)

            # 1. Apre gli entry URL nel browser per far scattare la chiamata firmata /api/match/live
            for entry in ENTRY_URLS:
                if captured_live_blobs:
                    break
                pg = context.new_page()
                attach_listeners(pg)
                try:
                    logs.append(f"[ENTRY] Apertura {entry} ...")
                    pg.goto(entry, wait_until="domcontentloaded", timeout=25000)
                    pg.wait_for_timeout(5000)
                    if pg.url.startswith("http") and "fctv33go" not in pg.url and pg.url != "about:blank":
                        pu = urlparse(pg.url)
                        player_origin = f"{pu.scheme}://{pu.netloc}"
                        logs.append(f"[ENTRY] Dominio lungo attivo: {player_origin}")
                except Exception as e:
                    logs.append(f"[ENTRY] Nota su {entry}: {type(e).__name__}")
                finally:
                    try:
                        pg.close()
                    except Exception:
                        pass

            # 2. Ricostruisce gli URL delle partite dal payload binario catturato
            matches = extract_matches_from_blobs(captured_live_blobs, player_origin, logs)

            # 3. Apre ciascun match, segue eventuali popup verso il player e clicca DZ IT / canali italiani
            for idx_m, m in enumerate(matches[:50], 1):
                match_page = context.new_page()
                popups_opened = []
                match_page.on("popup", lambda pop, b=popups_opened: b.append(pop))

                try:
                    match_page.goto(m["page_url"], wait_until="domcontentloaded", timeout=25000)
                    match_page.wait_for_timeout(3000)
                except Exception as e:
                    logs.append(f"[MATCH {idx_m}] Errore apertura {m['title']}: {type(e).__name__}")
                    match_page.close()
                    continue

                target_page = match_page
                for pop in popups_opened:
                    try:
                        pop.wait_for_load_state("domcontentloaded", timeout=10000)
                        if pop.url.startswith("http") and not AD_DOMAINS_REGEX.search(pop.url):
                            target_page = pop
                            logs.append(f"[MATCH {idx_m}] Seguita scheda popup player -> {pop.url}")
                            break
                    except Exception:
                        pass

                found = inspect_player_page(
                    target_page, m["title"], target_page.url, logos_map, epg_map, seen_streams, logs, idx_m
                )
                results.extend(found)

                for pop in popups_opened:
                    try:
                        pop.close()
                    except Exception:
                        pass
                try:
                    match_page.close()
                except Exception:
                    pass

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
