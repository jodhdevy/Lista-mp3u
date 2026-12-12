import json
import re
import traceback
from urllib.parse import urljoin
from playwright.sync_api import sync_playwright

BASE_URL = "https://ntvs.cx"
CHANNELS_URL = "https://ntvs.cx/channels"
OUTPUT_FILE = "ntvs.m3u"
DEBUG_FILE = "debug_ntvs.txt"

ITALIAN_BRANDS = (
    "rai 1", "rai 2", "rai 3", "rai 4", "rai 5", "rai1", "rai2", "rai3",
    "rai sport", "rai news", "rai movie", "rai premium", "rai gulp", "rai yoyo",
    "canale 5", "italia 1", "italia 2", "rete 4", "la7", "la 7", "tv8", "nove",
    "mediaset", "sky sport", "sky cinema", "sky uno", "sky tg24", "sky tg 24",
    "sky calcio", "sky atlantic", "sky serie", "sky arte", "sky investigation",
    "dazn", "iris", "boing", "cartoonito", "focus", "real time", "dmax",
    "giallo", "top crime", "cielo", "tgcom24", "twentyseven", "20 mediaset",
    "cine34", "la5", "sportitalia", "supertennis", "eurosport 1 it", "eurosport 2 it",
)


def clean_str(val: str) -> str:
    return re.sub(r"\s+", " ", str(val or "")).replace('"', "").replace(",", " ").strip()


def is_italian(name: str, context_text: str = "") -> bool:
    full = f"{name} {context_text}".lower()
    if "🇮🇹" in full or "italy" in full or "italian" in full or "italia" in full:
        return True
    if any(brand in full for brand in ITALIAN_BRANDS):
        return True
    tokens = re.split(r"[\s\-_\[\]\(\)|:,/]+", full)
    return any(t in ("it", "ita") for t in tokens)


def extract_json_channels(obj, results: list):
    if isinstance(obj, list):
        for item in obj:
            extract_json_channels(item, results)
    elif isinstance(obj, dict):
        name = obj.get("name") or obj.get("title") or obj.get("channel_name")
        slug = obj.get("slug") or obj.get("channel_slug")
        ch_id = obj.get("id") or obj.get("channel_id")
        raw_url = obj.get("url") or obj.get("link") or obj.get("stream") or obj.get("m3u8")
        country = str(obj.get("country") or obj.get("code") or obj.get("category") or obj.get("group") or "")
        logo = str(obj.get("logo") or obj.get("image") or obj.get("icon") or "")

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
                    "context": clean_str(country),
                    "logo": clean_str(logo),
                })

        for v in obj.values():
            if isinstance(v, (dict, list)):
                extract_json_channels(v, results)


def main():
    raw_channels = []
    network_urls = []
    json_samples = []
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
                if any(u.lower().endswith(ext) for ext in (".png", ".jpg", ".jpeg", ".svg", ".css", ".woff2", ".ico", ".webp")):
                    return
                network_urls.append(f"[{resp.status}] {u}")
                try:
                    ct = resp.headers.get("content-type", "").lower()
                    if "json" in ct or "api" in u.lower():
                        data = resp.json()
                        json_samples.append(f"URL: {u}\nDATA: {json.dumps(data)[:600]}\n")
                        extract_json_channels(data, raw_channels)
                except Exception:
                    pass

            page.on("response", on_response)

            def collect_dom():
                items = page.evaluate("""() => {
                    const out = [];
                    document.querySelectorAll('a[href*="/channel/"]').forEach(a => {
                        const href = a.getAttribute('href') || '';
                        let card = a;
                        for (let i = 0; i < 3; i++) {
                            if (card.parentElement && card.parentElement.querySelectorAll('a[href*="/channel/"]').length === 1) {
                                card = card.parentElement;
                            } else {
                                break;
                            }
                        }
                        const linkText = (a.innerText || a.getAttribute('title') || '').trim();
                        const cardText = (card.innerText || '').trim();
                        const img = card.querySelector('img');
                        const logo = img ? (img.src || '') : '';
                        const flagAlt = img ? (img.getAttribute('alt') || '') : '';
                        out.push({ href, linkText, cardText, logo, flagAlt });
                    });
                    return out;
                }""")

                for item in items:
                    full_url = urljoin(BASE_URL, item["href"])
                    lines_text = [l.strip() for l in item["cardText"].splitlines() if l.strip()]
                    name = item["linkText"].split("\n")[0].strip() if item["linkText"] else (lines_text[0] if lines_text else "")
                    if not name:
                        parts = [seg for seg in item["href"].split("/") if seg]
                        if len(parts) >= 2:
                            name = parts[-2].replace("-", " ").title()
                    ctx = f"{item['cardText']} {item['flagAlt']}"
                    raw_channels.append({
                        "name": clean_str(name),
                        "url": full_url,
                        "context": clean_str(ctx),
                        "logo": clean_str(item["logo"]),
                    })

            page.goto(CHANNELS_URL, wait_until="domcontentloaded", timeout=40000)
            page.wait_for_timeout(4000)
            page_title = page.title()

            # 1. Prova a selezionare filtro paese "Italy" se presente nella pagina
            try:
                selects = page.locator("select")
                for i in range(selects.count()):
                    sel = selects.nth(i)
                    if "Italy" in sel.inner_text():
                        sel.select_option(label="Italy")
                        page.wait_for_timeout(2500)
                        break
                else:
                    italy_btn = page.locator("button, [role='button'], [role='tab']").filter(
                        has_text=re.compile(r"^(Italy|Italia|IT)$", re.I)
                    ).first
                    if italy_btn.count() > 0:
                        italy_btn.click(timeout=2000)
                        page.wait_for_timeout(2500)
            except Exception as e:
                errors.append(f"Filtro paese: {e}")

            # 2. Scorre e raccoglie eventuali pagine successive
            for _ in range(6):
                collect_dom()
                page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
                page.wait_for_timeout(1200)
                next_btn = page.locator("button, a").filter(
                    has_text=re.compile(r"^(Next|Load More|Show More|Carica altri|>)$", re.I)
                ).first
                if next_btn.count() > 0 and next_btn.is_enabled():
                    try:
                        next_btn.click(timeout=2000)
                        page.wait_for_timeout(2000)
                    except Exception:
                        break

            # 3. Usa la barra di ricerca interna per forzare il caricamento dei canali italiani
            search_box = page.locator(
                "input[type='search'], input[placeholder*='search' i], input[placeholder*='cerca' i], input[type='text']"
            ).first
            if search_box.count() > 0:
                for query in ("Italy", "Italia", "Sky", "Rai", "Canale", "DAZN"):
                    try:
                        search_box.fill("")
                        search_box.fill(query)
                        page.wait_for_timeout(2000)
                        collect_dom()
                    except Exception as e:
                        errors.append(f"Ricerca '{query}': {e}")

            browser.close()
    except Exception:
        errors.append(traceback.format_exc())

    # Deduplica e filtra SOLO i canali italiani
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
        f.write(f"TITOLO PAGINA: {page_title}\n")
        f.write(f"CANALI TOTALI VISTI: {len(all_unique)}\n")
        f.write(f"CANALI ITALIANI SALVATI: {len(italian_only)}\n")
        if errors:
            f.write("--- ERRORI ---\n" + "\n".join(errors) + "\n\n")
        f.write("--- CAMPIONE CANALI VISTI (PRIMI 15) ---\n")
        for c in all_unique[:15]:
            f.write(f"- {c['name']} | ctx: {c['context'][:80]} -> {c['url']}\n")
        f.write("\n--- RICHIESTE INTERCETTATE ---\n" + "\n".join(network_urls[:35]) + "\n\n")
        f.write("--- CAMPIONI JSON ---\n" + "\n".join(json_samples[:5]) + "\n")


if __name__ == "__main__":
    main()
