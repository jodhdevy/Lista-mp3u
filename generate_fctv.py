import re
import traceback
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime
from urllib.parse import urljoin
from zoneinfo import ZoneInfo
from playwright.sync_api import sync_playwright

BASE_URL = "https://nadia05bp.hjhf42ballooni4myqoterm.sbs/it/"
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


def launch_stealth_browser(p):
    """Usa Google Chrome reale con --headless=new per evitare il redirect anti-bot su about:blank."""
    launch_args = [
        "--headless=new",
        "--no-sandbox",
        "--disable-dev-shm-usage",
        "--disable-blink-features=AutomationControlled",
        "--disable-infobars",
        "--window-size=1366,900",
    ]
    try:
        return p.chromium.launch(channel="chrome", headless=False, args=launch_args)
    except Exception:
        return p.chromium.launch(headless=True, args=launch_args)


def main():
    now_rome = datetime.now(ROME_TZ)
    logs = []
    errors = []
    results = []
    seen_streams = set()

    logos_map, epg_map = load_epg_and_logos()

    try:
        with sync_playwright() as p:
            browser = launch_stealth_browser(p)
            context = browser.new_context(
                locale="it-IT",
                timezone_id="Europe/Rome",
                user_agent=USER_AGENT,
                viewport={"width": 1366, "height": 900},
                ignore_https_errors=True,
            )
            context.add_init_script("""
                Object.defineProperty(navigator, 'webdriver', {get: () => undefined});
                Object.defineProperty(navigator, 'languages', {get: () => ['it-IT', 'it', 'en-US', 'en']});
                Object.defineProperty(navigator, 'plugins', {get: () => [1, 2, 3, 4, 5]});
                window.chrome = { runtime: {}, loadTimes: () => {}, csi: () => {} };
            """)
            context.route(AD_DOMAINS_REGEX, lambda r: r.abort())

            page = context.new_page()
            logs.append(f"[HOME] Apertura {BASE_URL} ...")
            resp = page.goto(BASE_URL, wait_until="domcontentloaded", timeout=35000)
            page.wait_for_timeout(5000)

            # Se c'è un tab "Live" / "In diretta", prova a cliccarlo
            for tab_txt in ("Live", "In diretta"):
                try:
                    tab = page.get_by_text(tab_txt, exact=True).first
                    if tab.is_visible(timeout=1000):
                        tab.click(timeout=1500)
                        page.wait_for_timeout(2500)
                        break
                except Exception:
                    pass

            html_len = len(page.content())
            logs.append(
                f"[HOME] status={resp.status if resp else 'NO'} | final_url={page.url} | title='{clean(page.title())}' | html_len={html_len}"
            )

            # Estrae direttamente tutti i link degli eventi dalla pagina
            raw_links = page.evaluate("""
                () => Array.from(document.querySelectorAll('a[href]')).map(a => ({
                    href: a.getAttribute('href') || '',
                    text: (a.innerText || '').trim()
                }))
            """)

            event_links = []
            seen_urls = set()
            for item in raw_links:
                href = item["href"]
                txt = clean(item["text"])
                if not href or href.startswith(("#", "javascript:")):
                    continue
                full_url = urljoin(page.url if page.url.startswith("http") else BASE_URL, href)
                # I link partita hanno il formato /it/<sport>/<torneo>/<match>.html
                if re.search(r"/it/[a-z-]+/[a-z0-9-]+/[a-z0-9-]+\.html", full_url, re.I):
                    if full_url not in seen_urls:
                        seen_urls.add(full_url)
                        slug_title = full_url.split("/")[-1].split(".html")[0].replace("-", " ").title()
                        title = txt if (4 <= len(txt) <= 80 and "vs" in txt.lower()) else slug_title
                        event_links.append((title, full_url))

            logs.append(f"[HOME] Link totali nel DOM: {len(raw_links)} | Link eventi trovati: {len(event_links)}")
            for t, u in event_links[:15]:
                logs.append(f"  * {t} -> {u}")

            page.close()

            # Apre i singoli eventi trovati e cerca canali italiani (es. DZ IT, SKY, DAZN)
            for idx_m, (title, ev_url) in enumerate(event_links[:50], 1):
                ev_page = context.new_page()
                captured_m3u8 = []

                def on_req(req, b_m3u=captured_m3u8):
                    if STREAM_URL_REGEX.search(req.url):
                        b_m3u.append(req.url)

                ev_page.on("request", on_req)

                try:
                    ev_page.goto(ev_url, wait_until="domcontentloaded", timeout=25000)
                    ev_page.wait_for_timeout(3500)
                except Exception as e:
                    logs.append(f"[EVENTO {idx_m}] Errore apertura {title}: {type(e).__name__}")
                    ev_page.close()
                    continue

                all_btns = ev_page.locator("button, a, div, span").all()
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
                        f"[EVENTO {idx_m}] {title} | canali={visible_channels} | italiani={[b[1] for b in it_buttons]}"
                    )

                for el, btn_label in it_buttons:
                    before_count = len(captured_m3u8)
                    try:
                        el.click(timeout=1500)
                        ev_page.wait_for_timeout(3000)
                    except Exception:
                        pass

                    new_streams = captured_m3u8[before_count:] or captured_m3u8
                    try:
                        for m_s in STREAM_URL_REGEX.finditer(ev_page.content()):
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
