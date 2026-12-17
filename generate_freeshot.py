import re
from urllib.parse import urljoin
from playwright.sync_api import sync_playwright

BASE_URL = "https://freeshot.live/live-tv/italia"
MAX_PAGES = 10
OUTPUT_M3U = "freeshot.m3u"
DEBUG_FILE = "debug_freeshot.txt"

HTTP_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
        " (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "it-IT,it;q=0.9,en;q=0.8",
}


def sanitize(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "").replace('"', "").replace(",", " ")).strip()


def main():
    api_logs = []
    channels = []
    seen_urls = set()
    player_probes = []
    pages_scanned = 0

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
            user_agent=HTTP_HEADERS["User-Agent"],
            viewport={"width": 1280, "height": 900},
            timezone_id="Europe/Rome",
            locale="it-IT",
        )
        page = context.new_page()

        def on_response(resp):
            u = resp.url
            low = u.lower()
            if any(k in low for k in (".m3u8", ".mpd", "/api/", "channels", "stream", "embed")):
                if not any(low.endswith(ext) for ext in (".js", ".css", ".png", ".jpg", ".svg", ".woff2", ".ico")):
                    api_logs.append(f"[{resp.status}] {u}")

        page.on("response", on_response)

        # 1. Scansiona tutte le pagine (?page=1, ?page=2, ?page=3...)
        for page_num in range(1, MAX_PAGES + 1):
            url = BASE_URL if page_num == 1 else f"{BASE_URL}?page={page_num}"
            try:
                resp = page.goto(url, wait_until="domcontentloaded", timeout=30000)
                if not resp or resp.status >= 400:
                    break
                page.wait_for_timeout(3500)
                pages_scanned += 1
            except Exception as e:
                api_logs.append(f"ERRORE pagina {page_num}: {e}")
                break

            items = page.evaluate("""() => {
                const out = [];
                document.querySelectorAll('a[href]').forEach(el => {
                    if (el.closest('nav, header, footer')) return;
                    const href = el.getAttribute('href') || '';
                    if (/\\?page=\\d+/i.test(href)) return;
                    const img = el.querySelector('img');
                    const logo = img ? (img.getAttribute('src') || img.getAttribute('data-src') || '') : '';
                    const alt = img ? (img.getAttribute('alt') || '') : '';
                    const text = (el.textContent || el.getAttribute('title') || alt || '').trim().replace(/\\s+/g, ' ');
                    if (href && text && text.length >= 2) {
                        out.push({ text, href, logo });
                    }
                });
                return out;
            }""")

            added_this_page = 0
            for it in items:
                full_url = urljoin(BASE_URL, it["href"])
                if "freeshot.live" not in full_url:
                    continue
                if full_url.rstrip("/") == BASE_URL.rstrip("/"):
                    continue
                if full_url.lower() in seen_urls:
                    continue
                seen_urls.add(full_url.lower())
                logo_url = urljoin(BASE_URL, it["logo"]) if it["logo"] else ""
                channels.append({
                    "name": sanitize(it["text"]),
                    "url": full_url,
                    "logo": logo_url,
                })
                added_this_page += 1

            # Se una pagina non aggiunge nessun nuovo canale, ci fermiamo
            if added_this_page == 0:
                break

        # 2. Test rapido sui primi 3 canali per intercettare .m3u8 / iframe
        for ch in channels[:3]:
            found_m3u8 = []
            found_iframes = []

            def probe_resp(r):
                ru = r.url
                if ".m3u8" in ru.lower() or ".mpd" in ru.lower():
                    found_m3u8.append(f"[{r.status}] {ru}")

            page.on("response", probe_resp)
            try:
                page.goto(ch["url"], wait_until="domcontentloaded", timeout=25000)
                page.wait_for_timeout(5000)
                found_iframes = page.evaluate("""() => {
                    return Array.from(document.querySelectorAll('iframe[src]'))
                        .map(f => f.getAttribute('src') || '')
                        .filter(Boolean);
                }""")
            except Exception as e:
                found_m3u8.append(f"ERRORE: {e}")
            finally:
                page.remove_listener("response", probe_resp)

            player_probes.append({
                "name": ch["name"],
                "url": ch["url"],
                "m3u8": found_m3u8,
                "iframes": found_iframes,
            })

        browser.close()

    # Scrittura M3U
    m3u_lines = ["#EXTM3U"]
    for idx, ch in enumerate(channels, start=1):
        name = ch["name"]
        logo = ch["logo"]
        m3u_lines.append(
            f'#EXTINF:-1 tvg-id="freeshot-{idx}" tvg-name="{name}" tvg-logo="{logo}" group-title="Freeshot Italia",{name}'
        )
        m3u_lines.append(ch["url"])

    with open(OUTPUT_M3U, "w", encoding="utf-8") as f:
        f.write("\n".join(m3u_lines) + "\n")

    # Scrittura debug
    with open(DEBUG_FILE, "w", encoding="utf-8") as f:
        f.write(f"BASE_URL: {BASE_URL}\n")
        f.write(f"PAGINE SCANSIONATE: {pages_scanned}\n")
        f.write(f"CANALI UNICI TROVATI: {len(channels)}\n\n")
        f.write("=== RISPOSTE RETE (pagine lista) ===\n")
        for line in api_logs[:50]:
            f.write(line + "\n")

        f.write("\n=== TEST PLAYER (primi 3 canali) ===\n")
        for pr in player_probes:
            f.write(f"\n[{pr['name']}] -> {pr['url']}\n")
            f.write(f"  IFRAME: {pr['iframes']}\n")
            f.write(f"  STREAM: {pr['m3u8']}\n")

        f.write("\n=== LISTA CANALI ===\n")
        for ch in channels:
            f.write(f"- {ch['name']} -> {ch['url']} [LOGO: {ch['logo'] or 'NO'}]\n")


if __name__ == "__main__":
    main()
