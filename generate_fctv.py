import json
import re
import traceback
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime
from urllib.parse import urljoin
from zoneinfo import ZoneInfo
from bs4 import BeautifulSoup
from playwright.sync_api import sync_playwright

TARGET_URL = "https://www.fctv33go.me/it"
OUTPUT_FILE = "fctv.m3u"
DEBUG_FILE = "debug_fctv.txt"
GROUP_NAME = "FCTV Live IT"
ONLY_TODAY = True

OPEN_EPG_URLS = [
    "https://www.open-epg.com/files/italy1.xml",
    "https://www.open-epg.com/files/italy2.xml",
    "https://www.open-epg.com/files/italy3.xml",
    "https://www.open-epg.com/files/italy4.xml",
]

ROME_TZ = ZoneInfo("Europe/Rome")

HTTP_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
        " (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    ),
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

NON_ITALIAN_KEYWORDS = re.compile(
    r"\b(?:en|eng|english|es|esp|spanish|español|fr|fra|french|français|"
    r"de|ger|german|deutsch|pt|por|portuguese|br|brazil|ar|arabic|tr|turkish|pl|polish|nl|dutch|ru|russian)\b",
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


def load_epg_and_logos() -> tuple[dict, dict]:
    logos = dict(DEFAULT_LOGOS)
    epg_ids = {}
    for xml_url in OPEN_EPG_URLS:
        try:
            req = urllib.request.Request(xml_url, headers=HTTP_HEADERS)
            with urllib.request.urlopen(req, timeout=15) as resp:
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


def is_italian_stream(label: str, url: str = "") -> bool:
    blob = f"{label} {url}"
    if ITALIAN_KEYWORDS.search(blob):
        return True
    if NON_ITALIAN_KEYWORDS.search(blob):
        return False
    return False


def extract_event_links(html: str, base_url: str, today_rome: datetime) -> list[dict]:
    soup = BeautifulSoup(html, "html.parser")
    events = []
    seen_urls = set()
    today_str_it = today_rome.strftime("%d/%m")
    today_iso = today_rome.strftime("%Y-%m-%d")

    for a in soup.find_all("a", href=True):
        href = a["href"].strip()
        if not href or href.startswith("#") or href.startswith("javascript:"):
            continue
        full_url = urljoin(base_url, href)
        if full_url in seen_urls:
            continue

        # Prende il contesto del blocco/riga partita
        parent = a.find_parent(["tr", "li", "article", "div"]) or a
        ctx_text = clean(parent.get_text(" ", strip=True))
        link_text = clean(a.get_text(" ", strip=True))

        # Filtra link plausibili di match/dirette
        is_match_link = bool(
            re.search(r"/(?:match|event|live|watch|stream|game|partita|diretta)/", full_url, re.I)
            or re.search(r"\b\d{1,2}[:.]\d{2}\b", ctx_text)
        )
        if not is_match_link or len(ctx_text) < 6:
            continue

        # Verifica data se presente nel blocco
        if ONLY_TODAY:
            m_iso = re.search(r"\b(20\d{2}-\d{2}-\d{2})\b", ctx_text)
            if m_iso and m_iso.group(1) != today_iso:
                continue
            m_dm = re.search(r"\b(\d{1,2})/(\d{1,2})\b", ctx_text)
            if m_dm:
                dm_norm = f"{int(m_dm.group(1)):02d}/{int(m_dm.group(2)):02d}"
                if dm_norm != today_str_it:
                    continue

        m_time = re.search(r"\b(\d{1,2})[:.](\d{2})\b", ctx_text)
        time_str = f"{int(m_time.group(1)):02d}:{int(m_time.group(2)):02d}" if m_time else ""

        title = link_text if len(link_text) >= 6 else ctx_text[:110]
        title = re.sub(r"^\d{1,2}[:.]\d{2}\s*", "", title).strip()
        if not title:
            continue

        seen_urls.add(full_url)
        events.append({
            "time": time_str,
            "title": title,
            "context": ctx_text,
            "page_url": full_url,
        })

    return events


def main():
    now_rome = datetime.now(ROME_TZ)
    logos_map, epg_map = load_epg_and_logos()

    results = []
    seen_streams = set()
    logs = []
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
                locale="it-IT",
                timezone_id="Europe/Rome",
                user_agent=HTTP_HEADERS["User-Agent"],
                viewport={"width": 1280, "height": 900},
            )
            page = context.new_page()

            api_payloads = []

            def on_response(resp):
                u = resp.url
                ct = (resp.headers.get("content-type") or "").lower()
                if "json" in ct or any(k in u.lower() for k in ("api", "match", "live", "stream", "schedule")):
                    try:
                        txt = resp.text()
                        if txt and len(txt) < 2_000_000:
                            api_payloads.append((u, txt))
                    except Exception:
                        pass

            page.on("response", on_response)
            page.goto(TARGET_URL, wait_until="domcontentloaded", timeout=45000)
            page.wait_for_timeout(4500)

            # Scroll per caricare eventuali liste lazy-loaded
            for _ in range(5):
                page.evaluate("window.scrollBy(0, document.body.scrollHeight)")
                page.wait_for_timeout(1000)

            home_html = page.content()
            candidate_events = extract_event_links(home_html, page.url, now_rome)
            logs.append(f"Home URL finale: {page.url} | Eventi candidati trovati: {len(candidate_events)} | Payload intercettati: {len(api_payloads)}")

            # Ispeziona ciascun evento per cercare link/flussi italiani
            for ev in candidate_events[:60]:
                ev_page = context.new_page()
                captured_m3u8 = []

                def on_ev_req(req, bucket=captured_m3u8):
                    ru = req.url
                    if STREAM_URL_REGEX.search(ru):
                        bucket.append(ru)

                ev_page.on("request", on_ev_req)
                try:
                    ev_page.goto(ev["page_url"], wait_until="domcontentloaded", timeout=25000)
                    ev_page.wait_for_timeout(2500)
                    ev_html = ev_page.content()
                except Exception:
                    ev_page.close()
                    continue

                soup_ev = BeautifulSoup(ev_html, "html.parser")
                it_buttons = []
                for el in soup_ev.find_all(["a", "button", "li", "span", "div"]):
                    txt_el = clean(el.get_text(" ", strip=True))
                    if 2 <= len(txt_el) <= 60 and is_italian_stream(txt_el):
                        it_buttons.append((el, txt_el))

                # Se nella pagina evento sono presenti pulsanti/link lingua IT, prova a cliccarli per catturare lo stream
                for idx in range(min(len(it_buttons), 4)):
                    _, btn_label = it_buttons[idx]
                    try:
                        loc = ev_page.get_by_text(btn_label, exact=False).first
                        if loc.is_visible(timeout=1000):
                            loc.click(timeout=1500)
                            ev_page.wait_for_timeout(2000)
                    except Exception:
                        pass

                # Estrae eventuali URL stream diretti dall'HTML + richieste intercettate
                raw_streams = set(captured_m3u8)
                for m_s in STREAM_URL_REGEX.finditer(ev_page.content()):
                    raw_streams.add(m_s.group(0))

                # Se non ci sono .m3u8 diretti ma l'evento/pulsante è italiano, salva il link player
                has_it_tag = bool(it_buttons) or is_italian_stream(ev["context"], ev["page_url"])

                if raw_streams and has_it_tag:
                    for idx_s, s_url in enumerate(sorted(raw_streams), 1):
                        if s_url in seen_streams:
                            continue
                        seen_streams.add(s_url)
                        hint = it_buttons[0][1] if it_buttons else ev["context"]
                        ch_label, logo_url, tvg_id = resolve_meta(hint, logos_map, epg_map)
                        prefix = f"{ev['time']} " if ev["time"] else ""
                        suffix = f" [Link {idx_s}]" if len(raw_streams) > 1 else ""
                        full_title = clean(f"[IT] {prefix}{ev['title']} ({ch_label}){suffix}")
                        results.append({
                            "time": ev["time"] or "99:99",
                            "name": full_title,
                            "url": s_url,
                            "logo": logo_url,
                            "tvg_id": tvg_id,
                            "channel": ch_label,
                        })
                elif has_it_tag:
                    p_url = ev["page_url"]
                    if p_url not in seen_streams:
                        seen_streams.add(p_url)
                        hint = it_buttons[0][1] if it_buttons else ev["context"]
                        ch_label, logo_url, tvg_id = resolve_meta(hint, logos_map, epg_map)
                        prefix = f"{ev['time']} " if ev["time"] else ""
                        full_title = clean(f"[IT] {prefix}{ev['title']} ({ch_label})")
                        results.append({
                            "time": ev["time"] or "99:99",
                            "name": full_title,
                            "url": p_url,
                            "logo": logo_url,
                            "tvg_id": tvg_id,
                            "channel": ch_label,
                        })

                ev_page.close()

            browser.close()
    except Exception:
        errors.append(traceback.format_exc())

    results.sort(key=lambda x: (x["time"], x["name"].lower()))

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
        "--- LOG ---",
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
