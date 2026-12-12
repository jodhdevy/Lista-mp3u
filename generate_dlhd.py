import json
import re
import traceback
from urllib.parse import urljoin
from playwright.sync_api import sync_playwright

EMBED_DOMAIN = "https://thedaddy.li"
SCRAPE_MIRRORS = [
    "https://thedaddy.li",
    "https://dlhd.pk",
    "https://dlhd.st",
    "https://thedaddy.pk",
]
PLAYER_VARIANTS = [
    ("V1", "stream"),
    ("V2", "cast"),
    ("V3", "watch"),
    ("V4", "plus"),
]
OUTPUT_FILE = "dlhd.m3u"
DEBUG_FILE = "debug_dlhd.txt"

ITALIAN_DOMESTIC = (
    "rai 1", "rai 2", "rai 3", "rai 4", "rai 5", "rai1", "rai2", "rai3",
    "rai sport", "rai news", "rai movie", "rai premium", "rai gulp", "rai yoyo",
    "canale 5", "italia 1", "italia 2", "rete 4", "la7", "la 7", "tv8", "nove",
    "mediaset", "20 mediaset", "twentyseven", "cine34", "la5", "iris",
    "boing", "cartoonito", "focus", "real time", "dmax", "giallo",
    "top crime", "cielo", "tgcom24", "sportitalia", "supertennis",
    "sky sport uno", "sky sport calcio", "sky sport 24", "sky sport f1",
    "sky sport motogp", "sky sport arena", "sky sport max", "sky sport tennis",
    "sky cinema", "sky uno", "sky atlantic", "sky tg24", "dazn zona",
)

FOREIGN_MARKERS = {
    "uk", "spain", "es", "de", "germany", "bundesliga", "france", "fr",
    "portugal", "pt", "usa", "us", "canada", "ca", "nl", "dutch",
    "poland", "pl", "turkey", "tr", "brazil", "br", "arabic", "ar",
    "latam", "mx", "argentina", "be", "belgium", "ch", "austria", "at",
    "greece", "gr", "romania", "ro", "bulgaria", "bg", "serbia",
    "croatia", "hungary", "czech", "sweden", "norway", "denmark",
}


def clean_str(val: str) -> str:
    txt = re.sub(r"\(ID\s*\d+\)", "", str(val or ""), flags=re.I)
    return re.sub(r"\s+", " ", txt).replace('"', "").replace(",", " ").strip()


def is_italian(name: str) -> bool:
    low = name.lower()
    tokens = set(re.split(r"[\s\-_\[\]\(\)|:,/]+", low))
    has_it = bool({"italy", "italia", "italian", "it", "ita"} & tokens) or "🇮🇹" in low

    if tokens & FOREIGN_MARKERS and not has_it:
        return False
    if has_it:
        return True
    return any(brand in low for brand in ITALIAN_DOMESTIC)


def extract_id(href: str, text: str = "") -> str:
    m = re.search(r"stream-(\d+)", href)
    if m:
        return m.group(1)
    m_txt = re.search(r"\bID\s*[:#-]?\s*(\d+)\b", text, re.I)
    return m_txt.group(1) if m_txt else ""


def extract_json_channels(obj, found: dict):
    if isinstance(obj, list):
        for item in obj:
            extract_json_channels(item, found)
    elif isinstance(obj, dict):
        name = obj.get("name") or obj.get("title") or obj.get("channel_name")
        ch_id = str(obj.get("id") or obj.get("channel_id") or obj.get("stream_id") or "")
        raw_url = str(obj.get("url") or obj.get("link") or obj.get("stream") or "")
        if not ch_id.isdigit():
            ch_id = extract_id(raw_url, str(name or ""))
        if isinstance(name, str) and name.strip() and ch_id.isdigit():
            found[ch_id] = clean_str(name)
        for v in obj.values():
            if isinstance(v, (dict, list)):
                extract_json_channels(v, found)


def main():
    channels_by_id = {}
    errors = []
    used_mirror = "Nessuno"
    page_title = "N/A"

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
                user_agent=(
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
                    " (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
                ),
                viewport={"width": 1280, "height": 900},
            )
            page = context.new_page()

            def on_response(resp):
                try:
                    ct = resp.headers.get("content-type", "").lower()
                    if "json" in ct or "api" in resp.url.lower():
                        extract_json_channels(resp.json(), channels_by_id)
                except Exception:
                    pass

            page.on("response", on_response)

            for mirror in SCRAPE_MIRRORS:
                before = len(channels_by_id)
                for path in ("/24-7-channels.php", "/"):
                    target = urljoin(mirror + "/", path.lstrip("/"))
                    try:
                        resp = page.goto(target, wait_until="domcontentloaded", timeout=25000)
                        if not resp or resp.status >= 400:
                            continue
                        page.wait_for_timeout(3500)
                        page_title = page.title()

                        links = page.evaluate("""() => {
                            const out = [];
                            document.querySelectorAll('a[href]').forEach(a => {
                                const href = a.getAttribute('href') || '';
                                const text = (a.innerText || a.getAttribute('title') || '').trim();
                                if (href.includes('stream-') || /\\bID\\s*\\d+/i.test(text)) {
                                    out.push({ href, text });
                                }
                            });
                            return out;
                        }""")

                        for item in links:
                            ch_id = extract_id(item["href"], item["text"])
                            name = clean_str(item["text"].split("\n")[0])
                            if ch_id and name:
                                channels_by_id[ch_id] = name
                    except Exception as e:
                        errors.append(f"{target}: {e}")

                if len(channels_by_id) > before:
                    used_mirror = mirror
                    break

            browser.close()
    except Exception:
        errors.append(traceback.format_exc())

    italian_items = [
        (ch_id, name)
        for ch_id, name in channels_by_id.items()
        if is_italian(name)
    ]
    italian_items.sort(key=lambda x: x[1].lower())

    lines = ["#EXTM3U"]
    base = EMBED_DOMAIN.rstrip("/")

    for ch_id, name in italian_items:
        base_label = name if name.upper().startswith("[IT]") else f"[IT] {name}"
        for player_label, folder in PLAYER_VARIANTS:
            full_name = f"{base_label} [{player_label}]"
            stream_url = f"{base}/{folder}/stream-{ch_id}.php"
            lines.append(f'#EXTINF:-1 tvg-name="{full_name}" group-title="Italia",{full_name}')
            lines.append(stream_url)

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")

    with open(DEBUG_FILE, "w", encoding="utf-8") as f:
        f.write(f"MIRROR USATO: {used_mirror}\n")
        f.write(f"TITOLO PAGINA: {page_title}\n")
        f.write(f"CANALI TOTALI RILEVATI: {len(channels_by_id)}\n")
        f.write(f"CANALI ITALIANI: {len(italian_items)} (x4 link = {len(italian_items) * 4} righe)\n")
        if errors:
            f.write("--- LOG ---\n" + "\n".join(errors[:15]) + "\n")


if __name__ == "__main__":
    main()
