import os
import re
import traceback
from urllib.parse import urlparse, quote
from playwright.sync_api import sync_playwright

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
    parts = [p for p in path.split("/") if p]
    if len(parts) >= 2 and parts[-1].isdigit():
        slug = parts[-2]
    else:
        slug = parts[-1] if parts else ""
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
            '/privacy', '/terms', '/about', '/faq', '/login', '/register',
            '/disclaimer', '/donate'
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
            if (/^\\/live-tv\\/italia\\/\\d+$/.test(pathLow)) return;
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

            const isChannelPattern = (
                /^\\/live-tv\\/[^/]+\\/\\d+$/.test(pathLow) ||
                pathLow.includes('/channel/') ||
                pathLow.includes('/watch/') ||
                pathLow.includes('/stream/')
            );

            if (!isChannelPattern && !img) return;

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


def go_to_next_page(page, next_page_num: int) -> bool:
    clicked_num = page.evaluate("""(targetNum) => {
        const targetStr = String(targetNum);
        const candidates = Array.from(document.querySelectorAll('a, button, li'));
        for (const el of candidates) {
            const raw = el.innerText ? el.innerText : (el.textContent ? el.textContent : '');
            const txt = raw.trim();
            if (txt === targetStr) {
                const cls = el.className ? el.className.toString().toLowerCase() : '';
                if (el.disabled || el.getAttribute('aria-disabled') === 'true' || cls.includes('disabled')) {
                    continue;
                }
                const clickable = (el.tagName === 'A' || el.tagName === 'BUTTON') ? el : el.querySelector('a, button');
                if (clickable) {
                    clickable.scrollIntoView({ block: 'center' });
                    clickable.click();
                    return true;
                }
            }
        }
        return false;
    }""", next_page_num)

    if clicked_num:
        page.wait_for_timeout(2000)
        return True

    clicked_next = page.evaluate("""() => {
        const candidates = Array.from(document.querySelectorAll('a, button, li'));
        for (const el of candidates) {
            const raw = el.innerText ? el.innerText : (el.textContent ? el.textContent : '');
            const txt = raw.trim();
            if (txt === '»' || txt === 'Next' || txt === '›') {
                const cls = el.className ? el.className.toString().toLowerCase() : '';
                if (
                    el.disabled ||
                    el.getAttribute('aria-disabled') === 'true' ||
                    cls.includes('disabled') ||
                    cls.includes('pointer-events-none')
                ) {
                    return false;
                }
                const clickable = (el.tagName === 'A' || el.tagName === 'BUTTON') ? el : el.querySelector('a, button');
                if (clickable) {
                    clickable.scrollIntoView({ block: 'center' });
                    clickable.click();
                    return true;
                }
            }
        }
        return false;
    }""")

    if clicked_next:
        page.wait_for_timeout(2000)
        return True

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
            page.wait_for_timeout(2200)

            seen_urls = set()
            page_num = 1
            max_pages = 25

            while page_num <= max_pages:
                page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
                page.wait_for_timeout(700)

                raw_items = extract_channels_from_dom(page)
                page_urls = {item["href"] for item in raw_items}
                new_count = 0

                for item in raw_items:
                    href = item["href"]
                    if href in seen_urls:
                        continue
                    seen_urls.add(href)
                    new_count += 1

                    name = clean_channel_name(item["lines"], href)
                    logo = clean_str(item["logo"])
                    channels.append({
                        "name": name,
                        "url": href,
                        "logo": logo,
                    })

                debug_logs.append(f"Pagina {page_num}: trovati {len(raw_items)} elementi ({new_count} nuovi)")

                if page_num > 1 and new_count == 0:
                    break

                next_num = page_num + 1
                if not go_to_next_page(page, next_num):
                    break

                # Se il primo click ha chiuso un overlay pubblicitario senza cambiare pagina, riprova una volta
                after_items = extract_channels_from_dom(page)
                after_urls = {item["href"] for item in after_items}
                if after_urls == page_urls:
                    if not go_to_next_page(page, next_num):
                        break

                page_num = next_num

            channels.sort(key=lambda x: x["name"].lower())
            debug_logs.append(f"\nCanali totali estratti: {len(channels)}")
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
            f.write("--- ERRORI ---\n")
            f.write("\n".join(errors) + "\n")


if __name__ == "__main__":
    main()
