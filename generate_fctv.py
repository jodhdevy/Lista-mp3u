import re
import traceback
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime
from urllib.parse import urljoin, urlparse
from zoneinfo import ZoneInfo
from bs4 import BeautifulSoup
from playwright.sync_api import sync_playwright

ENTRY_URLS = [
    "https://nadia05bp.hjhf42ballooni4myqoterm.sbs/it/",
    "https://www.fctv33go.me/it",
    "https://fctv33go.me/it",
]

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


def load_epg_and_logos(logs: list[str]) -> tuple[dict, dict]:
    logos = dict(DEFAULT_LOGOS)
    epg_ids = {}
    ok_sources = 0
    for xml_url in OPEN_EPG_URLS:
        try:
            req = urllib.request.Request(xml_url, headers=HTTP_HEADERS)
            with urllib.request.urlopen(req, timeout=15) as resp:
                raw_xml = resp.read()
            root = ET.fromstring(raw_xml)
            ok_sources += 1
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
        except Exception as e:
            logs.append(f"[EPG] Errore {xml_url}: {type(e).__name__} - {e}")
    logs.append(f"[EPG] Sorgenti OK: {ok_sources}/{len(OPEN_EPG_URLS)} | Canali mappati: {len(epg_ids)}")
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


def extract_event_links(html: str, active_url: str, today_rome: datetime, logs: list[str]) -> list[dict]:
    soup = BeautifulSoup(html, "html.parser")
    events = []
    seen_urls = set()
    active_host = urlparse(active_url).netloc
    today_str_it = today_rome.strftime("%d/%m")
    today_iso = today_rome.strftime("%Y-%m-%d")
    today_us = f"{today_rome.month}/{today_rome.day}"

    all_anchors = soup.find_all("a", href=True)
    logs.append(f"[DOM] Tag <a> totali nella homepage: {len(all_anchors)}")

    sample_hrefs = []
    for a in all_anchors:
        href = a["href"].strip()
        if not href or href.startswith("#") or href.startswith("javascript:"):
            continue
        full_url = urljoin(active_url, href)
        if len(sample_hrefs) < 15:
            sample_hrefs.append(f"{clean(a.get_text(' ', strip=True))[:45]} -> {full_url}")

        if full_url in seen_urls:
            continue

        parsed = urlparse(full_url)
        if parsed.netloc and active_host and parsed.netloc != active_host:
            continue
        if parsed.path.rstrip("/") in ("", "/it", "/en", "/es", "/fr", "/de"):
            continue

        parent = a.find_parent(["tr", "li", "article", "div"]) or a
        ctx_text = clean(parent.get_text(" ", strip=True))
        link_text = clean(a.get_text(" ", strip=True))

        # Pattern specifico come /it/basketball/eurocup-basketball-2303516/turk-telekom-vs-reyer-venezia.html?icg=SVQ
        is_match_link = bool(
            full_url.lower().endswith(".html")
            or ".html?" in full_url.lower()
            or re.search(r"/(?:match|event|live|watch|stream|game|partita|diretta|football|soccer|basket|basketball|tennis|f1|motogp)/", full_url, re.I)
            or re.search(r"\b\d{1,2}[:.]\d{2}\b", ctx_text)
            or " vs " in ctx_text.lower()
            or " contro " in ctx_text.lower()
            or " - " in link_text
        )
        if not is_match_link or len(ctx_text) < 6:
            continue

        if ONLY_TODAY:
            m_iso = re.search(r"\b(20\d{2}-\d{2}-\d{2})\b", ctx_text)
            if m_iso and m_iso.group(1) != today_iso:
                continue
            m_dm = re.search(r"\b(\d{1,2})/(\d{1,2})(?:/20\d{2})?\b", ctx_text)
            if m_dm:
                p1, p2 = int(m_dm.group(1)), int(m_dm.group(2))
                dm_it = f"{p1:02d}/{p2:02d}"
                dm_us = f"{p1}/{p2}"
                if dm_it != today_str_it and dm_us != today_us:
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

    if sample_hrefs:
        logs.append("[DOM] Primi 15 link trovati sulla pagina:")
        for s in sample_hrefs:
            logs.append(f"    * {s}")

    return events


def main():
    now_rome = datetime.now(ROME_TZ)
    logs = []
    errors = []

    logos_map, epg_map = load_epg_and_logos(logs)

    results = []
    seen_streams = set()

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
            # Nasconde navigator.webdriver ai controlli antibot base
            context.add_init_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")
            page = context.new_page()

            net_failures = []
            page.on("requestfailed", lambda req: net_failures.append(f"{req.url} -> {req.failure}"))

            loaded = False
            for entry in ENTRY_URLS:
                try:
                    logs.append(f"[PROBE] Apertura {entry} ...")
                    resp = page.goto(entry, wait_until="domcontentloaded", timeout=35000)
                    page.wait_for_timeout(5000)
                    status = resp.status if resp else "NO_RESP"
                    headers = resp.headers if resp else {}
                    cf_ray = headers.get("cf-ray", "-")
                    server_hdr = headers.get("server", "-")
                    title = clean(page.title())
                    html = page.content()
                    body_txt = clean(BeautifulSoup(html, "html.parser").get_text(" ", strip=True))[:220]
                    logs.append(
                        f"[PROBE] Risultato: status={status} | server={server_hdr} | cf-ray={cf_ray} "
                        f"| final_url={page.url} | title='{title}' | html_len={len(html)}"
                    )
                    logs.append(f"[PROBE] Anteprima testo visibile: {body_txt}")
                    if len(html) > 300 and "just a moment" not in title.lower() and "attention required" not in title.lower():
                        loaded = True
                        break
                    else:
                        logs.append(f"[PROBE] Snippet HTML bloccato/corto: {clean(html)[:450]}")
                except Exception as e:
                    logs.append(f"[PROBE] Eccezione su {entry}: {type(e).__name__} - {e}")

            if net_failures:
                logs.append(f"[NET] Richieste fallite ({len(net_failures)}): " + " | ".join(net_failures[:8]))

            if not loaded:
                raise RuntimeError("Nessun mirror FCTV raggiungibile")

            for _ in range(5):
                page.evaluate("window.scrollBy(0, document.body.scrollHeight)")
                page.wait_for_timeout(1000)

            active_url = page.url
            home_html = page.content()
            candidate_events = extract_event_links(home_html, active_url, now_rome, logs)
            logs.append(f"[SCAN] Mirror attivo: {active_url} | Eventi candidati trovati: {len(candidate_events)}")

            for idx_ev, ev in enumerate(candidate_events[:60], 1):
                ev_page = context.new_page()
                captured_m3u8 = []
                iframes_found = []

                def on_ev_req(req, bucket=captured_m3u8):
                    ru = req.url
                    if STREAM_URL_REGEX.search(ru):
                        bucket.append(ru)

                ev_page.on("request", on_ev_req)
                try:
                    ev_page.goto(ev["page_url"], wait_until="domcontentloaded", timeout=25000)
                    ev_page.wait_for_timeout(3000)
                    ev_html = ev_page.content()
                except Exception as e:
                    logs.append(f"[EVENTO {idx_ev}] Errore apertura {ev['page_url']}: {type(e).__name__}")
                    ev_page.close()
                    continue

                soup_ev = BeautifulSoup(ev_html, "html.parser")
                for ifr in soup_ev.find_all("iframe", src=True):
                    iframes_found.append(ifr["src"])

                it_buttons = []
                all_player_btns = []
                for el in soup_ev.find_all(["a", "button", "li", "span", "div"]):
                    txt_el = clean(el.get_text(" ", strip=True))
                    if 2 <= len(txt_el) <= 60:
                        if any(k in txt_el.lower() for k in ("link", "server", "player", "stream", "hd", "it", "ita", "sky", "dazn")):
                            all_player_btns.append(txt_el)
                        if is_italian_stream(txt_el):
                            it_buttons.append((el, txt_el))

                for idx in range(min(len(it_buttons), 4)):
                    _, btn_label = it_buttons[idx]
                    try:
                        loc = ev_page.get_by_text(btn_label, exact=False).first
                        if loc.is_visible(timeout=1000):
                            loc.click(timeout=1500)
                            ev_page.wait_for_timeout(2000)
                    except Exception:
                        pass

                raw_streams = set(captured_m3u8)
                for m_s in STREAM_URL_REGEX.finditer(ev_page.content()):
                    raw_streams.add(m_s.group(0))

                # Controlla anche dentro eventuali iframe
                for frame in ev_page.frames:
                    try:
                        f_html = frame.content()
                        for m_s in STREAM_URL_REGEX.finditer(f_html):
                            raw_streams.add(m_s.group(0))
                    except Exception:
                        pass

                has_it_tag = bool(it_buttons) or is_italian_stream(ev["context"], ev["page_url"])

                if idx_ev <= 10:
                    logs.append(
                        f"[EVENTO {idx_ev}] '{ev['title']}' | it_tag={has_it_tag} "
                        f"| it_btns={[b[1] for b in it_buttons[:4]]} | iframes={iframes_found[:3]} "
                        f"| streams={len(raw_streams)}"
                    )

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
                            "referer": ev_page.url,
                        })
                elif has_it_tag:
                    p_url = ev_page.url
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
                            "referer": active_url,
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
