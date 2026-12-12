import json
import re
import traceback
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


def parse_m3u_text(text: str, results: list):
    lines = [l.strip() for l in text.splitlines() if l.strip()]
    meta = None
    for line in lines:
        if line.startswith("#EXTINF"):
            meta = line
        elif line.startswith("http") and meta:
            name = meta.split(",")[-1].strip() if "," in meta else "Canale IT"
            m_id = re.search(r'tvg-id="([^"]*)"', meta)
            m_logo = re.search(r'tvg-logo="([^"]*)"', meta)
            m_group = re.search(r'group-title="([^"]*)"', meta)
            group = (m_group.group(1) if m_group and m_group.group(1).strip() else "General").split(";")[0].strip()
            results.append({
                "name": clean_str(name),
                "url": line.strip(),
                "tvg_id": clean_str(m_id.group(1) if m_id else ""),
                "logo": clean_str(m_logo.group(1) if m_logo else ""),
                "group": clean_str(group) or "General",
            })
            meta = None


def parse_json_data(obj, results: list):
    if isinstance(obj, list):
        for item in obj:
            parse_json_data(item, results)
    elif isinstance(obj, dict):
        country = str(obj.get("country") or obj.get("code") or "").upper()
        if country and country not in ("IT", "ITA", "ITALY"):
            return
        name = obj.get("name") or obj.get("title") or obj.get("channel")
        url = obj.get("url") or obj.get("stream") or obj.get("m3u8") or obj.get("link")
        if isinstance(name, str) and isinstance(url, str) and url.startswith("http"):
            cats = obj.get("categories") or obj.get("category") or obj.get("group") or "General"
            if isinstance(cats, list):
                group = str(cats[0]) if cats else "General"
            else:
                group = str(cats)
            results.append({
                "name": clean_str(name),
                "url": url.strip(),
                "tvg_id": clean_str(obj.get("tvg_id") or obj.get("id") or ""),
                "logo": clean_str(obj.get("logo") or obj.get("image") or ""),
                "group": clean_str(group.title()) or "General",
            })
        for v in obj.values():
            if isinstance(v, (dict, list)):
                parse_json_data(v, results)


def group_sort_key(ch: dict) -> tuple:
    g = ch["group"]
    if g.lower() == "unknown":
        rank = 99
    else:
        rank = PRIORITY_GROUPS.get(g, 50)
    return (rank, g.lower(), ch["name"].lower())


def main():
    channels = []
    network_log = []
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
                if any(u.lower().endswith(e) for e in (".png", ".jpg", ".jpeg", ".svg", ".css", ".woff2", ".ico", ".webp")):
                    return
                network_log.append(f"[{resp.status}] {u}")
                try:
                    ct = resp.headers.get("content-type", "").lower()
                    if ".m3u" in u.lower() or "mpegurl" in ct or "text/plain" in ct:
                        txt = resp.text()
                        if "#EXTM3U" in txt:
                            parse_m3u_text(txt, channels)
                    elif "json" in ct or "api" in u.lower():
                        parse_json_data(resp.json(), channels)
                except Exception:
                    pass

            page.on("response", on_response)

            try:
                page.goto(TARGET_URL, wait_until="networkidle", timeout=45000)
                page.wait_for_timeout(3000)
                page_title = page.title()

                # Espande tutte le categorie con "+" nel caso i dati vengano caricati al clic
                page.evaluate("""() => {
                    document.querySelectorAll('button, [role="button"], div').forEach(el => {
                        const t = (el.innerText || '').trim();
                        if (t === '+') el.click();
                    });
                }""")
                page.wait_for_timeout(3000)
            except Exception as e:
                errors.append(f"Navigazione: {e}")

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
        f.write("--- RICHIESTE INTERCETTATE ---\n" + "\n".join(network_log[:40]) + "\n")


if __name__ == "__main__":
    main()
