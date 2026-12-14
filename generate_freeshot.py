import os
import re
import traceback
from urllib.parse import urljoin, urlparse, quote
from playwright.sync_api import sync_playwright

# Rimane vuoto nel repository pubblico per non esporre il tuo dominio EasyProxy.
# Opzionale: puoi impostarlo come GitHub Secret privato chiamato EASYPROXY_URL.
EASYPROXY_URL = os.environ.get("EASYPROXY_URL", "").strip()

TARGET_URL = "https://freeshot.live/live-tv/italia"
OUTPUT_FILE = "freeshot.m3u"
DEBUG_FILE = "debug_freeshot.txt"

DEFAULT_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
    " (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)

NOISE_LABELS = {
    "live", "hd", "fhd", "4k", "sd", "italia", "italy", "it",
    "watch", "watch now", "guarda", "diretta", "live tv", "tv",
}


def clean_str(val: str) -> str:
    return re.sub(r"\s+", " ", str(val or "")).replace('"', "").replace(",", " ").strip()


def name_from_slug(url: str) -> str:
    path = urlparse(url).path.rstrip("/")
    slug = path.split("/")[-1] if path else ""
    slug = re.sub(r"[-_]+", " ", slug).strip()
    return slug.title() if slug else "Canale Italia"


def clean_channel_name(lines: list, href: str) -> str:
    candidates = []
    for line in lines:
        cleaned = clean_str(line)
        if not cleaned:
            continue
        if cleaned.lower() in NOISE_LABELS:
            continue
        if re.match(r"^\d+\s*(viewers?|spettatori)?$", cleaned.lower()):
            continue
        candidates.append(cleaned)

    if candidates:
        return candidates[0]
    return name_from_slug(href)


def format_output_url(channel_page_url: str) -> str:
    proxy_base = EASYPROXY_URL.rstrip("/")
    if not proxy_base:
        return channel_page_url
    return f"{proxy_base}/extractor/video?host=freeshot&d={quote(channel_page_url, safe='')}"


def extract_channels_from_dom(page) -> list:
    return page.evaluate("""() => {
        const results = [];
        const seen = new Set();
        const excludedPaths = new Set([
            '/', '/live-tv', '/live-tv/italia', '/sports', '/schedule',
            '/events', '/matches', '/channels', '/contact', '/dmca',
            '/privacy', '/terms', '/about', '/faq', '/login', '/register'
        ]);

        document.querySelectorAll('a[href]').forEach(a => {
            const attrHref = a.getAttribute('href');
            const rawHref = attrHref ? attrHref.trim() : '';
            if (!rawHref) return;
            if (rawHref === '#') return;
            if (rawHref.startsWith('javascript:')) return;
            if (rawHref.startsWith('mailto:')) return;

            let parsed;
            try {
                parsed = new URL(rawHref, window.location.origin);
            } catch (e) {
                return;
            }

            if (parsed.origin !== window.location.origin) return;

            let path = parsed.pathname.replace(/\\/+$/, '');
            if (!path) path = '/';
            const pathLow = path.toLowerCase();

            if (excludedPaths.has(pathLow)) return;
            if (pathLow.startsWith('/live-tv/') && pathLow.split('/').length <= 3 && !pathLow.startsWith('/live-tv/italia/')) {
                return;
            }

            const img = a.querySelector('img');
            let logo = '';
            if (img) {
                const s1 = img.getAttribute('src');
                const s2 = img.getAttribute('data-src');
                const s3 = img.getAttribute('data-lazy-src');
                const chosen = s1 ? s1 : (s2 ? s2 : (s3 ? s3 : ''));
                if (chosen && !chosen.startsWith('data:')) {
                    try {
                        logo = new URL(chosen, window.location.origin).href;
                    } catch (e) {
                        logo = chosen;
                    }
                }
            }

            const isItaliaSubpath = pathLow.startsWith('/live-tv/italia/') && pathLow.length > '/live-tv/italia/'.length;
            const isChannelPattern = (
                pathLow.includes('/channel/') ||
                pathLow.includes('/watch/') ||
                pathLow.includes('/stream/') ||
                pathLow.includes('/play/')
            );

            if (!isItaliaSubpath && !isChannelPattern && !img) return;

            const cleanHref = parsed.origin + path + parsed.search;
            if (seen.has(cleanHref)) return;
            seen.add(cleanHref);

            const rawText = a.innerText ? a.innerText.trim() : '';
            const titleAttr = a.getAttribute('title') ? a.getAttribute('title').trim() : '';
            const altAttr = (img && img.getAttribute('alt')) ? img.getAttribute('alt').trim() : '';

            const lines = rawText ? rawText.split('\\n').map(s => s.trim()).filter(Boolean) : [];
            if (titleAttr) lines.push(titleAttr);
            if (altAttr) lines.push(altAttr);

            results.push({
                href: cleanHref,
                lines: lines,
                logo: logo
            });
        });

        return results;
    }""")


def click_load_more_if_present(page) -> bool:
    try:
        btn = page.locator(
            "button:has-text('Load More'), button:has-text('Show More'), button:has-text('Carica')"
        ).first
        if btn.count() > 0 and btn.is_visible():
            btn.click(timeout=1500)
            page.wait_for_timeout(1200)
            return True
    except Exception:
        pass
    return False


def main():
    channels = []
    debug_logs = []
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
                user_agent=DEFAULT_UA,
                viewport={"width": 1280, "height": 900},
            )
            context.add_init_script(
                "Object.defineProperty(navigator, 'webdriver', {get: () => undefined});"
            )

            page = context.new_page()

            def close_popup(popup):
                if popup != page:
                    try:
                        popup.close()
                    except Exception:
                        pass

            context.on("page", close_popup)

            page.route(
                "**/*",
                lambda route: route.abort()
                if route.request.resource_type in ("image", "font", "media")
                else route.continue_(),
            )

            resp = page.goto(TARGET_URL, wait_until="domcontentloaded", timeout=35000)
            status = resp.status if resp else "N/A"
            debug_logs.append(f"URL: {TARGET_URL} | HTTP Status: {status}")
            page.wait_for_timeout(2500)

            for _ in range(5):
                page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
                page.wait_for_timeout(700)
                if not click_load_more_if_present(page):
                    continue

            raw_items = extract_channels_from_dom(page)
            seen_urls = set()

            for item in raw_items:
                href = item["href"]
                if href in seen_urls:
                    continue
                seen_urls.add(href)

                name = clean_channel_name(item["lines"], href)
                logo = clean_str(item["logo"])
                channels.append({
                    "name": name,
                    "url": href,
                    "logo": logo,
                })

            channels.sort(key=lambda x: x["name"].lower())
            debug_logs.append(f"Canali estratti: {len(channels)}")
            for ch in channels:
                debug_logs.append(f"  [OK] {ch['name']} -> {ch['url']}")

            browser.close()
    except Exception:
        errors.append(traceback.format_exc())

    lines = ["#EXTM3U"]
    for ch in channels:
        display = ch["name"] if ch["name"].upper().startswith("[IT]") else f"[IT] {ch['name']}"
        out_url = format_output_url(ch["url"])
        lines.append(
            f'#EXTINF:-1 tvg-name="{display}" tvg-logo="{ch["logo"]}" group-title="Freeshot Italia",{display}'
        )
        lines.append(out_url)

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")

    with open(DEBUG_FILE, "w", encoding="utf-8") as f:
        f.write(f"CANALI ESTRATTI: {len(channels)}\n\n")
        f.write("--- LOG ESTRAZIONE ---\n")
        f.write("\n".join(debug_logs) + "\n\n")
        if errors:
            f.
