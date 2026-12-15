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


def extract_stream_id(url: str) -> str:
    m = re.search(r"/play/(\d+)", url)
    if m:
        return f"play:{m.group(1)}"
    return url.strip().rstrip("/").lower()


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
        grp = (
            obj.get("country")
            or obj.get("group")
            or obj.get("group_title")
            or obj.get("groupTitle")
            or obj.get("category")
        )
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


def extract_total(data) -> int | None:
    if not isinstance(data, dict):
        return None
    containers = [data]
    for sub in ("meta", "pagination", "paging"):
        if isinstance(data.get(sub), dict):
            containers.append(data[sub])
    for c in containers:
        for k in ("total", "totalCount", "total_count", "count", "totalItems", "total_items"):
            v = c.get(k)
            if isinstance(v, int) and v > 0:
                return v
            if isinstance(v, str) and v.isdigit() and int(v) > 0:
                return int(v)
    return None


def get_query_param(url: str, key: str) -> str:
    for k, v in parse_qsl(urlsplit(url).query, keep_blank_values=True):
        if k.lower() == key.lower():
            return v
    return ""


def with_query_param(url: str, key: str, value: str) -> str:
    parts = urlsplit(url)
    qs = [(k, v) for k, v in parse_qsl(parts.query, keep_blank_values=True) if k.lower() != key.lower()]
    qs.append((key, str(value)))
    return urlunsplit((parts.scheme, parts.netloc, parts.path, urlencode(qs), parts.fragment))


def main():
    unique = []
    seen_urls = set()
    seen_stream_ids = set()
    seen_name_urls = set()

    raw_count = 0
    duplicates_log = []
    logs, errors = [], []
    captured_urls = []
    processed_urls = set()
    fetched_cursors = set()
    pending_cursors = []

    api_total = None
    no_more_data = False

    def add_channels(batch: list, source_tag: str) -> tuple[int, int]:
        nonlocal raw_count
        added = 0
        dups = 0
        for ch in batch:
            raw_count += 1
            n = clean(ch["name"])
            u = ch["url"].strip()
            sid = extract_stream_id(u)
            key_nu = (n.lower(), u.lower())

            if u.lower() in seen_urls or sid in seen_stream_ids or key_nu in seen_name_urls:
                dups += 1
                if len(duplicates_log) < 50:
                    duplicates_log.append(f"[{source_tag}] {n} -> {u}")
                continue

            seen_urls.add(u.lower())
            seen_stream_ids.add(sid)
            seen_name_urls.add(key_nu)
            unique.append({"name": n, "url": u, "logo": clean(ch["logo"])})
            added += 1
        return added, dups

    def process_payload(status_label: str, url: str, raw_text: str):
        nonlocal api_total, no_more_data
        norm_url = url.strip()
        if norm_url in processed_urls:
            return
        processed_urls.add(norm_url)

        cur = get_query_param(norm_url, "cursor")
        if cur:
            fetched_cursors.add(str(cur))

        data = json.loads(raw_text)
        tot = extract_total(data)
        if tot and (api_total is None or tot > api_total):
            api_total = tot

        batch = []
        parse_json(data, batch)
        added, dups = add_channels(batch, status_label)

        nxt = data.get("nextCursor") if isinstance(data, dict) else None
        logs.append(
            f"[{status_label}] (+{added} nuovi, {dups} doppioni, totale={len(unique)}, nextCursor={nxt}) {norm_url}"
        )

        if len(batch) == 0 or added == 0:
            no_more_data = True
            pending_cursors.clear()
            return

        if api_total is not None and len(unique) >= api_total:
            no_more_data = True
            pending_cursors.clear()
            return

        if nxt is not None and str(nxt).strip() != "":
            nxt_s = str(nxt).strip()
            if nxt_s not in fetched_cursors and nxt_s not in pending_cursors:
                pending_cursors.append(nxt_s)
        else:
            no_more_data = True

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True, args=["--no-sandbox", "--disable-dev-shm-usage"])
            page = browser.new_page(locale="it-IT", viewport={"width": 1280, "height": 900})

            def on_resp(res):
                if is_it_url(res.url):
                    captured_urls.append(res.url)
                    try:
                        process_payload(str(res.status), res.url, res.text())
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

            # Scorre fino a fine pagina o finché non si raggiunge il totale
            idle_scrolls = 0
            for _ in range(30):
                if no_more_data or (api_total is not None and len(unique) >= api_total):
                    break
                before_scroll = len(unique)
                at_bottom = page.evaluate("""() => {
                    window.scrollTo(0, document.body.scrollHeight);
                    let bottomReached = (window.innerHeight + window.scrollY) >= (document.body.scrollHeight - 10);
                    document.querySelectorAll('*').forEach(el => {
                        if (el.scrollHeight > el.clientHeight + 20) {
                            el.scrollTop = el.scrollHeight;
                            if (el.scrollTop + el.clientHeight < el.scrollHeight - 10) {
                                bottomReached = false;
                            }
                        }
                    });
                    return bottomReached;
                }""")
                page.keyboard.press("End")
                page.wait_for_timeout(1200)

                if len(unique) == before_scroll:
                    idle_scrolls += 1
                    if at_bottom and idle_scrolls >= 2:
                        break
                else:
                    idle_scrolls = 0

            base_url = (
                captured_urls[0]
                if captured_urls
                else "/live/catalog/live/channels.json?region=IT&language=it&sort=trending&filter%5Bgroup%5D=Italy"
            )
            if not unique:
                raw = page.evaluate("async (u) => (await fetch(u)).text()", base_url)
                if raw:
                    process_payload("FETCH", base_url, raw)

            # Continua con i cursori finché ci sono nuovi canali, fino al totale o a fine catalogo
            steps = 0
            while pending_cursors and not no_more_data and steps < 30:
                if api_total is not None and len(unique) >= api_total:
                    break
                cur = pending_cursors.pop(0)
                if cur in fetched_cursors:
                    continue
                steps += 1
                next_url = with_query_param(base_url, "cursor", cur)
                raw = page.evaluate(
                    "async (u) => { const r = await fetch(u); return r.ok ? await r.text() : ''; }",
                    next_url,
                )
                if not raw:
                    break
                process_payload(f"CURSOR={cur}", next_url, raw)

            browser.close()
    except Exception:
        errors.append(traceback.format_exc())

    nl = chr(10)
    m3u = ["#EXTM3U"]
    for ch in unique:
        n, lg = ch["name"], ch["logo"]
        m3u.append(f'#EXTINF:-1 tvg-name="{n}" tvg-logo="{lg}" group-title="Italy",{n}')
        m3u.append(ch["url"])

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        f.write(nl.join(m3u) + nl)

    dbg = [
        f"CANALI ITALIANI UNICI ESTRATTI: {len(unique)}",
        f"TOTALE GREZZO LETTO: {raw_count} | DOPPIONI RIMOSSI: {raw_count - len(unique)}",
    ]
    if api_total is not None:
        dbg.append(f"TOTALE DICHIARATO DAL SITO/API: {api_total}")
    dbg += ["--- ENDPOINT ---"] + logs
    dbg += ["--- DOPPIONI RIMOSSI (primi 50) ---"] + (duplicates_log if duplicates_log else ["Nessun doppione trovato"])
    if errors:
        dbg += ["--- ERRORI ---"] + errors

    with open(DEBUG_FILE, "w", encoding="utf-8") as f:
        f.write(nl.join(dbg) + nl)


if __name__ == "__main__":
    main()
