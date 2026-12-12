import json
import re
import traceback
from urllib.parse import urljoin
from playwright.sync_api import sync_playwright

BASE_URL = "https://ntvs.cx"
SAMPLE_CHANNEL = "https://ntvs.cx/channel/phoenix/877"
OUTPUT_FILE = "ntvs.m3u"
DEBUG_FILE = "debug_ntvs.txt"

ITALIAN_KEYWORDS = (
    "italy", "italian", "italia", "[it]", "(it)", "🇮🇹",
    "rai 1", "rai 2", "rai 3", "rai 4", "rai 5", "rai1", "rai2", "rai3",
    "rai sport", "rai news", "rai movie", "rai premium",
    "canale 5", "italia 1", "italia 2", "rete 4", "la7", "tv8", "nove",
    "mediaset", "sky sport", "sky cinema", "sky uno", "sky tg24",
    "sky calcio", "sky atlantic", "dazn", "iris", "boing", "cartoonito",
    "focus", "real time", "dmax", "giallo", "top crime", "cielo", "tgcom24",
)


def is_italian(name: str, group: str = "") -> bool:
    text = f"{name} {group}".lower()
    if any(k in text for k in ITALIAN_KEYWORDS):
        return True
    tokens = re.split(r"[\s\-_\[\]\(\)|:,/]+", text)
    return any(t in ("it", "ita") for t in tokens)


def clean_str(val: str) -> str:
    return re.sub(r"\s+", " ", str(val or "")).replace('"', "").replace(",", " ").strip()


def extract_json_channels(obj, results: list):
    if isinstance(obj, list):
        for item in obj:
            extract_json_channels(item, results)
    elif isinstance(obj, dict):
        name = obj.get("name") or obj.get("title") or obj.get("channel_name")
        slug = obj.get("slug") or obj.get("channel_slug")
        ch_id = obj.get("id") or obj.get("channel_id")
        raw_url = obj.get("url") or obj.get("link") or obj.get("stream") or obj.get("m3u8")
        group = obj.get("country") or obj.get("category") or obj.get("group") or ""
        logo = obj.get("logo") or obj.get("image") or obj.get("icon") or ""

        if isinstance(name, str) and name.strip():
            final_url = ""
            if isinstance(raw_url, str) and raw_url.startswith("http"):
                final_url = raw_url.strip()
            elif slug and ch_id:
                final_url = f"{BASE_URL}/channel/{slug}/{ch_id}"
            elif ch_id and str(ch_id).isdigit():
                final_url = f"{BASE_URL}/channel/stream/{ch_id}"

            if final_url:
                results.append({
                    "name": clean_str(name),
                    "url": final_url,
                    "group": clean_str(group),
                    "logo": clean_str(logo),
                })

        for v in obj.values():
            if isinstance(v, (dict, list)):
                extract_json_channels(v, results)


def main():
    channels = []
    network_urls = []
    errors = []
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
                u = resp.url
                if any(u.lower().endswith(ext) for ext in (".png", ".jpg", ".svg", ".css", ".woff2", ".ico")):
                    return
                network_urls.append(f"[{resp.status}] {u}")
                try:
                    ct = resp.headers.get("content-type", "").lower()
                    if "json" in ct or "api" in u.lower():
                        data = resp.json()
                        extract_json_channels(data, channels)
                except Exception:
                    pass

            page.on("response", on_response)

            # 1. Scansiona la home e l'eventuale pagina /channels
            for path in ("/", "/channels"):
                target = urljoin(BASE_URL, path)
                try:
                    page.goto(target, wait_until="domcontentloaded", timeout=35000)
                    page.wait_for_timeout(4000)
                    for _ in range(3):
                        page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
                        page.wait_for_timeout(1000)

                    page_title = page.title()
                    dom_links = page.evaluate("""() => {
                        const out = [];
                        document.querySelectorAll('a[href]').forEach(a => {
                            const href = a.getAttribute('href') || '';
                            if (href.includes('/channel/')) {
                                const text = (a.innerText || a.getAttribute('title') || '').trim();
                                const img = a.querySelector('img');
                                const logo = img ? (img.src || '') : '';
                                out.push({ href, text, logo });
                            }
                        });
                        return out;
                    }""")

                    for item in dom_links:
                        full_url = urljoin(BASE_URL, item["href"])
                        raw_name = item["text"].split("\n")[0].strip()
                        if not raw_name:
                            slug_part = item["href"].rstrip("/").split("/")[-2]
                            raw_name = slug_part.replace("-", " ").title()
                        channels.append({
                            "name": clean_str(raw_name),
                            "url": full_url,
                            "group": "",
                            "logo": clean_str(item["logo"]),
                        })
                except Exception as e:
                    errors.append(f"Errore su {target}: {e}")

            # 2. Visita il canale di esempio per rilevare iframe/stream nel log
            try:
                page.goto(SAMPLE_CHANNEL, wait_until="domcontentloaded", timeout=25000)
                page.wait_for_timeout(3000)
            except Exception as e:
                errors.append(f"Errore su {SAMPLE_CHANNEL}: {e}")

            browser.close()
    except Exception:
        errors.append(traceback.format_exc())

    # Assicura che il canale richiesto sia sempre presente
    channels.append({
        "name": "Phoenix (877)",
        "url": SAMPLE_CHANNEL,
        "group": "",
        "logo": "",
    })

    # Deduplica e classifica (Italia al primo posto)
    unique = []
    seen_urls = set()
    for ch in channels:
        if ch["url"] not in seen_urls and ch["name"]:
            seen_urls.add(ch["url"])
            ita = is_italian(ch["name"], ch["group"])
            ch["is_it"] = ita
            ch["final_group"] = "Italia" if ita else (ch["group"] or "Canali")
            unique.append(ch)

    unique.sort(key=lambda x: (0 if x["is_it"] else 1, x["name"].lower()))

    lines = ["#EXTM3U"]
    for ch in unique:
        prefix = "[IT] " if ch["is_it"] and not ch["name"].upper().startswith("[IT]") else ""
        display = f"{prefix}{ch['name']}"
        lines.append(
            f'#EXTINF:-1 tvg-name="{display}" tvg-logo="{ch["logo"]}"'
            f' group-title="{ch["final_group"]}",{display}'
        )
        lines.append(ch["url"])

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")

    with open(DEBUG_FILE, "w", encoding="utf-8") as f:
        f.write(f"TITOLO PAGINA: {page_title}\n")
        f.write(f"CANALI ESTRATTI: {len(unique)}\n")
        if errors:
            f.write("--- ERRORI ---\n" + "\n".join(errors) + "\n\n")
        f.write("--- RICHIESTE INTERCETTATE ---\n" + "\n".join(network_urls[:40]) + "\n")


if __name__ == "__main__":
    main()
