import json
import re
import traceback
from urllib.parse import urljoin
from playwright.sync_api import sync_playwright

DIRECTORY_URL = "https://daddylive.pk/"
FALLBACK_MIRROR = "https://dlhd.pk"
OUTPUT_FILE = "dlhd.m3u"
DEBUG_FILE = "debug_dlhd.txt"

ITALIAN_DOMESTIC = (
    "rai 1", "rai 2", "rai 3", "rai 4", "rai 5", "rai1", "rai2", "rai3",
    "rai sport", "rai news", "rai movie", "rai premium", "rai gulp", "rai yoyo",
    "canale 5", "italia 1", "italia 2", "rete 4", "la7", "la 7", "tv8", "nove",
    "mediaset", "iris", "boing", "cartoonito", "focus", "real time", "dmax",
    "giallo", "top crime", "cielo", "tgcom24", "twentyseven", "20 mediaset",
    "cine34", "la5", "sportitalia", "supertennis",
)

FOREIGN_MARKERS = {
    "uk", "spain", "es", "de", "germany", "france", "fr", "portugal", "pt",
    "usa", "us", "canada", "ca", "nl", "dutch", "poland", "pl", "turkey", "tr",
    "brazil", "br", "arabic", "ar", "latam", "mx", "argentina", "be", "belgium",
    "ch", "austria", "at", "greece", "gr", "romania", "ro", "bulgaria", "bg",
    "serbia", "croatia", "hungary", "czech", "sweden", "norway", "denmark",
}


def clean_str(val: str) -> str:
    return re.sub(r"\s+", " ", str(val or "")).replace('"', "").replace(",", " ").strip()


def is_italian(name: str, context: str = "") -> bool:
    name_low = name.lower()
    full_low = f"{name} {context}".lower()
    tokens = set(re.split(r"[\s\-_\[\]\(\)|:,/]+", name_low))

    if tokens & FOREIGN_MARKERS and not ({"italy", "italia", "italian", "it", "ita"} & tokens):
        return False

    if "🇮🇹" in full_low or {"italy", "italia", "italian", "it", "ita"} & tokens:
        return True

    return any(brand in name_low for brand in ITALIAN_DOMESTIC)


def extract_json_items(obj, base_url: str, results: list):
    if isinstance(obj, list):
        for item in obj:
            extract_json_items(item, base_url, results)
    elif isinstance(obj, dict):
        name = obj.get("name") or obj.get("title") or obj.get("channel_name")
        ch_id = obj.get("id") or obj.get("channel_id") or obj.get("stream_id")
        raw_url = str(obj.get("url") or obj.get("link") or obj.get("stream") or "")
        country = str(obj.get("country") or obj.get("category") or obj.get("group") or "")
        logo = str(obj.get("logo") or obj.get("image") or obj.get("icon") or "")

        if isinstance(name, str) and name.strip():
            final_url = ""
            if raw_url.startswith("http"):
                final_url = raw_url.strip()
            elif raw_url.startswith("/"):
                final_url = urljoin(base_url, raw_url)
            elif ch_id and str(ch_id).isdigit():
                final_url = f"{base_url.rstrip('/')}/stream/stream-{ch_id}.php"

            if final_url:
                results.append({
                    "name": clean_str(name),
                    "url": final_url,
                    "context": clean_str(country),
                    "logo": clean_str(logo),
                })

        for v in obj.values():
            if isinstance(v, (dict, list)):
                extract_json_items(v, base_url, results)


def main():
    raw_channels = []
    network_log = []
    errors = []
    active_mirror = FALLBACK_MIRROR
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

            # 1. Rileva il mirror attivo dalla directory daddylive.pk
            try:
                page.goto(DIRECTORY_URL, wait_until="domcontentloaded", timeout=25000)
                page.wait_for_timeout(2500)
                body_txt = page.inner_text("body")
                found_mirrors = re.findall(r"https?://[a-zA-Z0-9.-]+\.[a-z]{2,}", body_txt)
                for m in found_mirrors:
                    if "daddylive.pk" not in m.lower() and "google" not in m.lower():
                        active_mirror = m.rstrip("/")
                        break
            except Exception as e:
                errors.append(f"Directory fallback ({FALLBACK_MIRROR}): {e}")

            def on_response(resp):
                u = resp.url
                if any(u.lower().endswith(ext) for ext in (".png", ".jpg", ".jpeg", ".svg", ".css", ".woff2", ".ico", ".webp")):
                    return
                network_log.append(f"[{resp.status}] {u}")
                try:
                    ct = resp.headers.get("content-type", "").lower()
                    if "json" in ct or "api" in u.lower():
                        extract_json_items(resp.json(), active_mirror, raw_channels)
                except Exception:
                    pass

            page.on("response", on_response)

            def collect_dom_links(base: str):
                items = page.evaluate("""() => {
                    const out = [];
                    document.querySelectorAll('a[href]').forEach(a => {
                        const href = a.getAttribute('href') || '';
                        if (
                            href.includes('stream-') ||
                            href.includes('watch.php') ||
                            href.includes('/stream/') ||
                            href.includes('/player/') ||
                            href.includes('/channel/')
                        ) {
                            const text = (a.innerText || a.getAttribute('title') || '').trim();
                            const img = a.querySelector('img');
                            const logo = img ? (img.src || '') : '';
                            out.push({ href, text, logo });
                        }
                    });
                    return out;
                }""")
                for item in items:
                    full_url = urljoin(base + "/", item["href"])
                    name = item["text"].split("\n")[0].strip()
                    if full_url and name:
                        raw_channels.append({
                            "name": clean_str(name),
                            "url": full_url,
                            "context": "",
                            "logo": clean_str(item["logo"]),
                        })

            # 2. Scansiona home e pagina canali 24/7 del mirror attivo
            for path in ("/", "/24-7-channels.php"):
                target = urljoin(active_mirror + "/", path.lstrip("/"))
                try:
                    page.goto(target, wait_until="domcontentloaded", timeout=35000)
                    page.wait_for_timeout(4000)
                    page_title = page.title()
                    for _ in range(3):
                        collect_dom_links(active_mirror)
                        page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
                        page.wait_for_timeout(1000)
                except Exception as e:
                    errors.append(f"Errore su {target}: {e}")

            browser.close()
    except Exception:
        errors.append(traceback.format_exc())

    # Deduplica e filtra solo canali italiani
    all_unique = []
    seen_urls = set()
    for ch in raw_channels:
        if ch["url"] and ch["url"] not in seen_urls and ch["name"]:
            seen_urls.add(ch["url"])
            all_unique.append(ch)

    italian_only = [ch for ch in all_unique if is_italian(ch["name"], ch["context"])]
    italian_only.sort(key=lambda x: x["name"].lower())

    lines = ["#EXTM3U"]
    for ch in italian_only:
        display = ch["name"] if ch["name"].upper().startswith("[IT]") else f"[IT] {ch['name']}"
        lines.append(
            f'#EXTINF:-1 tvg-name="{display}" tvg-logo="{ch["logo"]}"'
            f' group-title="Italia",{display}'
        )
        lines.append(ch["url"])

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")

    with open(DEBUG_FILE, "w", encoding="utf-8") as f:
        f.write(f"MIRROR USATO: {active_mirror}\n")
        f.write(f"TITOLO PAGINA: {page_title}\n")
        f.write(f"CANALI TOTALI VISTI: {len(all_unique)}\n")
        f.write(f"CANALI ITALIANI SALVATI: {len(italian_only)}\n")
        if errors:
            f.write("--- ERRORI ---\n" + "\n".join(errors) + "\n\n")
        f.write("--- RICHIESTE INTERCETTATE ---\n" + "\n".join(network_log[:35]) + "\n")


if __name__ == "__main__":
    main()
