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
    channels = []
    seen_urls = set()
    pages_scanned = 0
    errors = []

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

        # 1. Scansiona tutte le pagine (?page=1, ?page=2, ...)
        for page_num in range(1, MAX_PAGES + 1):
            url = BASE_URL if page_num == 1 else f"{BASE_URL}?page={page_num}"
            try:
                resp = page.goto(url, wait_until="domcontentloaded", timeout=30000)
                if not resp or resp.status >= 400:
                    break
                page.wait_for_timeout(3000)
                pages_scanned += 1
            except Exception as e:
                errors.append(f"Errore pagina {page_num}: {e}")
                break

            items = page.evaluate("""() => {
                const out = [];
                document.querySelectorAll('a[href]').forEach(el => {
                    if (el.closest('nav, header, footer')) return;
                    const href = el.getAttribute('href') || '';
                    if (!href.includes('/live-tv/')) return;
                    if (/\\?page=\\d+/i.test(href)) return;
                    const img = el.querySelector('img');
                    const logo = img ? (img.getAttribute('src') || img.getAttribute('data-src') || '') : '';
                    const alt = img ? (img.getAttribute('alt') || '') : '';
                    const text = (el.textContent || el.getAttribute('title') || alt || '').trim().replace(/\\s+/g, ' ');
                    if (text && text.length >= 2) {
                        out.push({ text, href, logo });
                    }
                });
                return out;
            }""")

            added_this_page = 0
            for it in items:
                full_url = urljoin(BASE_URL, it["href"])
                if "freeshot.live/live-tv/" not in full_url:
                    continue
                if full_url.rstrip("/") == BASE_URL.rstrip("/"):
                    continue
                if not re.search(r"/\d+$", full_url.rstrip("/")):
                    continue
                if full_url.lower() in seen_urls:
                    continue
                seen_urls.add(full_url.lower())
                logo_url = urljoin(BASE_URL, it["logo"]) if it["logo"] else ""
                channels.append({
                    "name": sanitize(it["text"]),
                    "page_url": full_url,
                    "embed_url": "",
                    "stream_url": "",
                    "logo": logo_url,
                })
                added_this_page += 1

            if added_this_page == 0:
                break

        # 2. Per ogni canale estrae l'iframe embed (e l'eventuale .m3u8 se caricato subito)
        for ch in channels:
            m3u8_found = []

            def on_resp(r):
                ru = r.url
                if (".m3u8" in ru.lower() or ".mpd" in ru.lower()) and r.status < 400:
                    m3u8_found.append(ru)

            page.on("response", on_resp)
            try:
                page.goto(ch["page_url"], wait_until="domcontentloaded", timeout=25000)
                page.wait_for_timeout(3000)

                embed_url = page.evaluate("""() => {
                    const frames = Array.from(document.querySelectorAll('iframe[src]'))
                        .map(f => f.getAttribute('src') || '');
                    const match = frames.find(s => s.includes('freeshot.live/embed/'));
                    return match || '';
                }""")

                if embed_url:
                    ch["embed_url"] = embed_url
                if m3u8_found:
                    ch["stream_url"] = m3u8_found[0]
            except Exception as e:
                errors.append(f"{ch['name']}: {e}")
            finally:
                page.remove_listener("response", on_resp)

        browser.close()

    # 3. Scrittura M3U
    m3u_lines = ["#EXTM3U"]
    for idx, ch in enumerate(channels, start=1):
        final_url = ch["stream_url"] or ch["embed_url"] or ch["page_url"]
        name = ch["name"]
        logo = ch["logo"]
        m3u_lines.append(
            f'#EXTINF:-1 tvg-id="freeshot-{idx}" tvg-name="{name}" tvg-logo="{logo}" group-title="Freeshot Italia",{name}'
        )
        m3u_lines.append(final_url)

    with open(OUTPUT_M3U, "w", encoding="utf-8") as f:
        f.write("\n".join(m3u_lines) + "\n")

    # 4. Scrittura debug
    with_embed = sum(1 for c in channels if c["embed_url"])
    with_m3u8 = sum(1 for c in channels if c["stream_url"])

    with open(DEBUG_FILE, "w", encoding="utf-8") as f:
        f.write(f"BASE_URL: {BASE_URL}\n")
        f.write(f"PAGINE SCANSIONATE: {pages_scanned}\n")
        f.write(f"CANALI ITALIANI UNICI: {len(channels)}\n")
        f.write(f"CON EMBED URL: {with_embed} | CON M3U8 DIRETTO: {with_m3u8}\n\n")
        for ch in channels:
            f.write(
                f"- {ch['name']} | EMBED: {ch['embed_url'] or 'NO'} | STREAM: {ch['stream_url'] or 'NO'} | PAGE: {ch['page_url']}\n"
            )
        if errors:
            f.write("\n=== ERRORI ===\n" + "\n".join(errors) + "\n")


if __name__ == "__main__":
    main()
