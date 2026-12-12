import json
import re
import traceback
from urllib.parse import urljoin
from playwright.sync_api import sync_playwright

TARGET_URL = "https://iptv-web.app/IT/"
OUTPUT_FILE = "iptvweb.m3u"
DEBUG_FILE = "debug_iptvweb.txt"

PRIORITY_GROUPS = {
    "General": 0,
    "Sports": 1,
    "News": 2,
    "Entertainment": 3,
    "Movies": 4,
    "Series": 5,
    "Kids": 6,
    "Animation": 7,
    "Documentary": 8,
    "Music": 9,
}


def clean_str(val: str) -> str:
    return re.sub(r"\s+", " ", str(val or "")).replace('"', "").replace(",", " ").strip()


def extract_m3u8_from_text(text: str, default_group: str = "General") -> list:
    """Cerca oggetti canale o coppie nome + URL .m3u8 dentro HTML o bundle JS."""
    found = []
    obj_pattern = re.compile(
        r'\{[^{}]{0,600}?"(?:name|title)"\s*:\s*"([^"]+)"[^{}]{0,600}?"(?:url|stream|m3u8|src)"\s*:\s*"(https?://[^"]+\.m3u8[^"]*)"[^{}]{0,600}?\}',
        re.I,
    )
    for m in obj_pattern.finditer(text):
        raw_block = m.group(0)
        name = clean_str(m.group(1))
        url = m.group(2).strip()
        m_cat = re.search(r'"(?:category|categories|group)"\s*:\s*\[?\s*"([^"]+)"', raw_block, re.I)
        m_logo = re.search(r'"(?:logo|image|tvg_logo)"\s*:\s*"(https?://[^"]+)"', raw_block, re.I)
        group = clean_str(m_cat.group(1)).title() if m_cat else default_group
        logo = m_logo.group(1).strip() if m_logo else ""
        if name and url:
            found.append({
                "name": name,
                "url": url,
                "tvg_id": "",
                "logo": logo,
                "group": group or default_group,
            })

    rev_pattern = re.compile(
        r'\{[^{}]{0,600}?"(?:url|stream|m3u8|src)"\s*:\s*"(https?://[^"]+\.m3u8[^"]*)"[^{}]{0,600}?"(?:name|title)"\s*:\s*"([^"]+)"[^{}]{0,600}?\}',
        re.I,
    )
    for m in rev_pattern.finditer(text):
        raw_block = m.group(0)
        url = m.group(1).strip()
        name = clean_str(m.group(2))
        m_cat = re.search(r'"(?:category|categories|group)"\s*:\s*\[?\s*"([^"]+)"', raw_block, re.I)
        m_logo = re.search(r'"(?:logo|image|tvg_logo)"\s*:\s*"(https?://[^"]+)"', raw_block, re.I)
        group = clean_str(m_cat.group(1)).title() if m_cat else default_group
        logo = m_logo.group(1).strip() if m_logo else ""
        if name and url:
            found.append({
                "name": name,
                "url": url,
                "tvg_id": "",
                "logo": logo,
                "group": group or default_group,
            })

    return found


def group_sort_key(ch: dict) -> tuple:
    g = ch["group"]
    rank = 99 if g.lower() == "unknown" else PRIORITY_GROUPS.get(g, 50)
    return (rank, g.lower(), ch["name"].lower())


def main():
    channels = []
    js_chunks = []
    errors = []
    dom_sample = ""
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
                if "/_/" in u and u.endswith(".js"):
                    js_chunks.append(u)
                try:
                    ct = resp.headers.get("content-type", "").lower()
                    if "javascript" in ct or "html" in ct or "json" in ct:
                        txt = resp.text()
                        if ".m3u8" in txt:
                            channels.extend(extract_m3u8_from_text(txt))
                except Exception:
                    pass

            page.on("response", on_response)

            page.goto(TARGET_URL, wait_until="networkidle", timeout=45000)
            page.wait_for_timeout(2500)
            page_title = page.title()

            # 1. Controlla l'HTML completo della pagina
            html_content = page.content()
            if ".m3u8" in html_content:
                channels.extend(extract_m3u8_from_text(html_content))

            # 2. Espande tutte le categorie nel DOM (<details> e righe accordion "Categoria - N")
            page.evaluate("""() => {
                document.querySelectorAll('details').forEach(d => { d.open = true; });
                document.querySelectorAll('button, summary, [role="button"], div').forEach(el => {
                    const txt = (el.innerText || '').trim();
                    if (/^[A-Za-z &]+\\s*-\\s*\\d+$/.test(txt) && el.children.length <= 3) {
                        try { el.click(); } catch (e) {}
                    }
                });
            }""")
            page.wait_for_timeout(2000)

            # 3. Estrae i canali espansi nel DOM (link diretti o pagine interne /IT/...)
            dom_data = page.evaluate("""() => {
                const items = [];
                document.querySelectorAll('a[href], [data-url], [data-stream]').forEach(el => {
                    const href = el.getAttribute('href') || el.getAttribute('data-url') || el.getAttribute('data-stream') || '';
                    const text = (el.innerText || el.getAttribute('title') || '').trim();
                    const img = el.querySelector('img');
                    const logo = img ? (img.src || '') : '';
                    if (href && text && !href.startsWith('#') && !href.startsWith('javascript:')) {
                        let group = 'General';
                        let p = el.parentElement;
                        for (let i = 0; i < 6 && p; i++) {
                            const header = p.querySelector('summary, button, h2, h3, [class*="header"], [class*="title"]');
                            if (header) {
                                const m = (header.innerText || '').trim().match(/^([A-Za-z &]+)\\s*-\\s*\\d+$/);
                                if (m) {
                                    group = m[1].trim();
                                    break;
                                }
                            }
                            p = p.parentElement;
                        }
                        items.push({ href, text: text.split('\\n')[0].trim(), logo, group });
                    }
                });
                const mainEl = document.querySelector('main') || document.body;
                return { items, sample: mainEl.innerHTML.slice(0, 1200) };
            }""")

            dom_sample = dom_data.get("sample", "")
            internal_pages = []

            for item in dom_data.get("items", []):
                full_url = urljoin(TARGET_URL, item["href"])
                name = clean_str(item["text"])
                if not name:
                    continue
                if ".m3u8" in full_url:
                    channels.append({
                        "name": name,
                        "url": full_url,
                        "tvg_id": "",
                        "logo": clean_str(item["logo"]),
                        "group": clean_str(item["group"]) or "General",
                    })
                elif "/IT/" in full_url and full_url.rstrip("/") != TARGET_URL.rstrip("/"):
                    internal_pages.append({
                        "name": name,
                        "page_url": full_url,
                        "logo": clean_str(item["logo"]),
                        "group": clean_str(item["group"]) or "General",
                    })

            # 4. Se nel DOM ci sono pagine interne /IT/<canale>, risolve i loro .m3u8 in parallelo
            if not channels and internal_pages:
                resolved = page.evaluate("""async (pages) => {
                    const out = [];
                    const batchSize = 15;
                    for (let i = 0; i < pages.length; i += batchSize) {
                        const batch = pages.slice(i, i + batchSize);
                        const results = await Promise.all(batch.map(async (item) => {
                            try {
                                const r = await fetch(item.page_url);
                                const html = await r.text();
                                const m = html.match(/https?:\\/\\/[^"'\\s<>]+\\.m3u8[^"'\\s<>]*/i);
                                return m ? { ...item, stream_url: m[0] } : null;
                            } catch (e) {
                                return null;
                            }
                        }));
                        for (const res of results) {
                            if (res) out.push(res);
                        }
                    }
                    return out;
                }""", internal_pages)

                for r in resolved:
                    channels.append({
                        "name": r["name"],
                        "url": r["stream_url"],
                        "tvg_id": "",
                        "logo": r["logo"],
                        "group": r["group"],
                    })

            # 5. Ultimo fallback: scansiona i bundle JS /_/...js
            if not channels and js_chunks:
                js_extracted = page.evaluate("""async (urls) => {
                    const found = [];
                    for (const u of urls) {
                        try {
                            const r = await fetch(u);
                            const txt = await r.text();
                            if (txt.includes('.m3u8')) {
                                found.push(txt);
                            }
                        } catch (e) {}
                    }
                    return found;
                }""", list(dict.fromkeys(js_chunks)))
                for blob in js_extracted:
                    channels.extend(extract_m3u8_from_text(blob))

            browser.close()
    except Exception:
        errors.append(traceback.format_exc())

    unique = []
    seen_urls = set()
    for ch in channels:
        if ch["url"] and ch["url"] not in seen_urls and ch["name"]:
            seen_urls.add(ch["url"])
            unique.append(ch)

    unique.sort(key=group_sort_key)

    lines = ["#EXTM3U"]
    for ch in unique:
        display = ch["name"] if ch["name"].upper().startswith("[IT]") else f"[IT] {ch['name']}"
        lines.append(
            f'#EXTINF:-1 tvg-id="{ch["tvg_id"]}" tvg-name="{display}"'
            f' tvg-logo="{ch["logo"]}" group-title="{ch["group"]}",{display}'
        )
        lines.append(ch["url"])

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")

    with open(DEBUG_FILE, "w", encoding="utf-8") as f:
        f.write(f"TITOLO PAGINA: {page_title}\n")
        f.write(f"CANALI ITALIANI ESTRATTI: {len(unique)}\n")
        if errors:
            f.write("--- ERRORI ---\n" + "\n".join(errors) + "\n\n")
        f.write("--- ANTEPRIMA HTML MAIN ---\n" + dom_sample + "\n")


if __name__ == "__main__":
    main()
