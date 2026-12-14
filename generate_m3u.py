import json
import re
import traceback
from urllib.parse import unquote
from playwright.sync_api import sync_playwright

TARGET_URL = "https://geil.to/#/channels"
OUTPUT_FILE = "italia.m3u"
DEBUG_FILE = "debug.txt"


def clean(val) -> str:
    return re.sub(r"\s+", " ", str(val or "")).replace('"', "").replace(",", " ").strip()


def is_it_url(url: str) -> bool:
    u = unquote(url).lower()
    return "channels.json" in u and ("filter[group]=italy" in u or "group=italy" in u)


def is_it_group(val) -> bool:
    if not val:
        return True
    g = str(val).strip().lower()
    return g in ("italy", "italia", "it", "ita") or "italy" in g or "italia" in g


def get_urls(obj: dict) -> list:
    out = []
    for k in ("url", "stream", "stream_url", "link", "m3u8", "hls", "src", "source", "play_url", "file"):
        v = obj.get(k)
        if isinstance(v, str) and v.startswith("http"):
            out.append(v.strip())
    for k in ("streams", "sources", "links", "urls", "servers"):
        v = obj.get(k)
        if isinstance(v, list):
            for e in v:
                if isinstance(e, str) and e.startswith("http"):
                    out.append(e.strip())
                elif isinstance(e, dict):
                    for sk in ("url", "stream", "stream_url", "link", "m3u8", "hls", "src", "source", "file"):
                        sv = e.get(sk)
                        if isinstance(sv, str) and sv.startswith("http"):
                            out.append(sv.strip())
                            break
    return out


def parse_json(obj, results):
    if isinstance(obj, list):
        for item in obj:
            parse_json(item, results)
    elif isinstance(obj, dict):
        grp = obj.get("country") or obj.get("group") or obj.get("group_title") or obj.get("category")
        if grp and not is_it_group(grp):
            return
        name = obj.get("name") or obj.get("title") or obj.get("channel") or obj.get("label")
        logo = obj.get("logo") or obj.get("poster") or obj.get("image") or obj.get("icon") or ""
        if isinstance(name, str) and name.strip():
            urls = get_urls(obj)
            for i, u in enumerate(urls, 1):
                label = name.strip() if len(urls) == 1 else f"{name.strip()} [Link {i}]"
                results.append({"name": label, "url": u, "logo": logo if isinstance(logo, str) else ""})
        for v in obj.values():
            if isinstance(v, (dict, list)):
                parse_json(v, results)


def main():
    channels, logs, errors = [], [], []
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True, args=["--no-sandbox", "--disable-dev-shm-usage"])
            page = browser.new_page(locale="it-IT", viewport={"width": 1280, "height": 900})

            def on_resp(res):
                if is_it_url(res.url):
                    logs.append(f"[{res.status}] {res.url}")
                    try:
                        parse_json(json.loads(res.text()), channels)
                    except Exception as e:
                        errors.append(f"JSON parse: {e}")

            page.on("response", on_resp)
            page.goto(TARGET_URL, wait_until="domcontentloaded", timeout=45000)
            page.wait_for_timeout(4000)

            selects = page.locator("select")
            for i in range(selects.count()):
                sel = selects.nth(i)
                if "Italy" in sel.inner_text():
                    sel.select_option(label="Italy")
                    page.wait_for_timeout(3000)
                    break

            for _ in range(3):
                page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
                page.wait_for_timeout(800)

            if not channels:
                raw = page.evaluate(
                    "async () => (await fetch('/live/catalog/live/channels.json?region=IT&language=it&sort=trending&filter%5Bgroup%5D=Italy')).text()"
                )
                if raw:
                    parse_json(json.loads(raw), channels)

            browser.close()
    except Exception:
        errors.append(traceback.format_exc())

    unique, seen = [], set()
    for ch in channels:
        key = (ch["name"].lower(), ch["url"])
        if key not in seen:
            seen.add(key)
            unique.append(ch)

    nl = chr(10)
    m3u = ["#EXTM3U"]
    for ch in unique:
        n, lg = clean(ch["name"]), clean(ch["logo"])
        m3u.append(f'#EXTINF:-1 tvg-name="{n}" tvg-logo="{lg}" group-title="Italy",{n}')
        m3u.append(ch["url"])

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        f.write(nl.join(m3u) + nl)

    dbg = [f"CANALI ITALIANI ESTRATTI: {len(unique)}", "--- ENDPOINT ---"] + logs
    if errors:
        dbg += ["--- ERRORI ---"] + errors
    with open(DEBUG_FILE, "w", encoding="utf-8") as f:
        f.write(nl.join(dbg) + nl)


if __name__ == "__main__":
    main()
