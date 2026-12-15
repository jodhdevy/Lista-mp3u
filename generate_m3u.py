import json
import re
import traceback
from urllib.parse import parse_qsl, unquote, urlencode, urlsplit, urlunsplit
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


def inspect_json_meta(data) -> dict:
    meta = {"type": type(data).__name__}
    if isinstance(data, list):
        meta["len"] = len(data)
    elif isinstance(data, dict):
        meta["keys"] = list(data.keys())
        for k in ("total", "count", "pages", "last_page", "per_page", "limit", "offset", "page", "next", "next_page", "next_url"):
            if k in data:
                meta[k] = data[k]
        for sub in ("meta", "pagination", "paging"):
            if isinstance(data.get(sub), dict):
                meta[sub] = data[sub]
    return meta


def with_query_param(url: str, key: str, value: int) -> str:
    parts = urlsplit(url)
    qs = [(k, v) for k, v in parse_qsl(parts.query, keep_blank_values=True) if k.lower() != key.lower()]
    qs.append((key, str(value)))
    return urlunsplit((parts.scheme, parts.netloc, parts.path, urlencode(qs), parts.fragment))


def dedup(items: list) -> list:
    unique, seen = [], set()
    for ch in items:
        key = (ch["name"].lower(), ch["url"])
        if key not in seen:
            seen.add(key)
            unique.append(ch)
    return unique


def main():
    channels, logs, errors, captured_urls = [], [], [], []
    json_info = []

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True, args=["--no-sandbox", "--disable-dev-shm-usage"])
            page = browser.new_page(locale="it-IT", viewport={"width": 1280, "height": 900})

            def on_resp(res):
                if is_it_url(res.url):
                    captured_urls.append(res.url)
                    before = len(channels)
                    try:
                        data = json.loads(res.text())
                        if not json_info:
                            json_info.append(json.dumps(inspect_json_meta(data), ensure_ascii=False))
                        parse_json(data, channels)
                        logs.append(f"[{res.status}] (+{len(channels) - before}) {res.url}")
                    except Exception as e:
                        logs.append(f"[{res.status}] {res.url}")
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

            for _ in range(8):
                prev_count = len(channels)
                page.evaluate("""() => {
                    window.scrollTo(0, document.body.scrollHeight);
                    document.querySelectorAll('*').forEach(el => {
                        if (el.scrollHeight > el.clientHeight + 50) {
                            el.scrollTop = el.scrollHeight;
                        }
                    });
                }""")
                page.keyboard.press("End")
                page.wait_for_timeout(1200)
                if len(channels) == prev_count and _ >= 2:
                    break

            base_url = captured_urls[0] if captured_urls else "/live/catalog/live/channels.json?region=IT&language=it&sort=trending&filter%5Bgroup%5D=Italy"
            if not channels:
                raw = page.evaluate("async (u) => (await fetch(u)).text()", base_url)
                if raw:
                    data = json.loads(raw)
                    json_info.append(json.dumps(inspect_json_meta(data), ensure_ascii=False))
                    parse_json(data, channels)
                    logs.append(f"[FETCH] (+{len(channels)}) {base_url}")

            batch_size = len(dedup(channels))
            if batch_size > 0:
                for param, start, step in (("offset", batch_size, batch_size), ("page", 2, 1), ("skip", batch_size, batch_size)):
                    cur = start
                    got_any_for_param = False
                    while True:
                        next_url = with_query_param(base_url, param, cur)
                        if next_url in captured_urls:
                            cur += step
                            continue
                        raw = page.evaluate(
                            "async (u) => { const r = await fetch(u); return r.ok ? await r.text() : ''; }",
                            next_url,
                        )
                        if not raw:
                            break
                        before_u = len(dedup(channels))
                        batch = []
                        parse_json(json.loads(raw), batch)
                        channels.extend(batch)
                        added_u = len(dedup(channels)) - before_u
                        logs.append(f"[PAG-{param}={cur}] (+{added_u} nuovi) {next_url}")
                        if added_u <= 0:
                            break
                        got_any_for_param = True
                        cur += step
                    if got_any_for_param:
                        break

            browser.close()
    except Exception:
        errors.append(traceback.format_exc())

    unique = dedup(channels)

    nl = chr(10)
    m3u = ["#EXTM3U"]
    for ch in unique:
        n, lg = clean(ch["name"]), clean(ch["logo"])
        m3u.append(f'#EXTINF:-1 tvg-name="{n}" tvg-logo="{lg}" group-title="Italy",{n}')
        m3u.append(ch["url"])

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        f.write(nl.join(m3u) + nl)

    dbg = [f"CANALI ITALIANI ESTRATTI: {len(unique)}"]
    if json_info:
        dbg += ["--- STRUTTURA JSON ---"] + json_info
    dbg += ["--- ENDPOINT ---"] + logs
    if errors:
        dbg += ["--- ERRORI ---"] + errors
    with open(DEBUG_FILE, "w", encoding="utf-8") as f:
        f.write(nl.join(dbg) + nl)


if __name__ == "__main__":
    main()
