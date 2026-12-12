import json
import re
import traceback
from urllib.parse import urlencode, urljoin
import urllib.request
import uuid
from playwright.sync_api import sync_playwright

TARGET_URL = "https://pluto.tv/it/watch/live-tv/"
BOOT_URL = "https://boot.pluto.tv/v4/start"
CHANNELS_API = "https://service-channels.clusters.pluto.tv/v2/guide/channels"
CATEGORIES_API = "https://service-channels.clusters.pluto.tv/v2/guide/categories"

OUTPUT_FILE = "pluto.m3u"
DEBUG_FILE = "debug_pluto.txt"

ITALIAN_IP_HEADER = "151.38.100.22"
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
    " (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)


def clean_str(val: str) -> str:
    return re.sub(r"\s+", " ", str(val or "")).replace('"', "").replace(",", " ").strip()


def base_headers(token: str = "") -> dict:
    headers = {
        "User-Agent": USER_AGENT,
        "Accept": "application/json, text/plain, */*",
        "Accept-Language": "it-IT,it;q=0.9",
        "Origin": "https://pluto.tv",
        "Referer": "https://pluto.tv/",
        "X-Forwarded-For": ITALIAN_IP_HEADER,
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return headers


def http_get_json(url: str, token: str = "") -> dict:
    req = urllib.request.Request(url, headers=base_headers(token))
    with urllib.request.urlopen(req, timeout=25) as resp:
        return json.loads(resp.read().decode("utf-8", errors="ignore"))


def extract_logo(ch: dict) -> str:
    images = ch.get("images") or []
    preferred = ("colorLogoPNG", "logo", "solidLogoPNG", "featuredImage")
    for p_type in preferred:
        for img in images:
            if isinstance(img, dict) and img.get("type") == p_type and img.get("url"):
                return clean_str(img["url"])
    for img in images:
        if isinstance(img, dict) and img.get("url"):
            return clean_str(img["url"])
    return ""


def build_hls_url(ch: dict, stitcher_base: str, session_token: str) -> str:
    stitched = ch.get("stitched") or {}
    stream_url = ""

    for u_obj in stitched.get("urls") or []:
        if isinstance(u_obj, dict) and u_obj.get("type") == "hls" and u_obj.get("url"):
            stream_url = u_obj["url"].strip()
            break

    if not stream_url:
        path = stitched.get("path") or ""
        if path:
            base = stitcher_base.rstrip("/") or "https://cfd-v4-service-channel-stitcher-use1-1.prd.pluto.tv"
            stream_url = urljoin(base + "/", path.lstrip("/"))

    if stream_url and session_token and "jwt=" not in stream_url:
        sep = "&" if "?" in stream_url else "?"
        stream_url = f"{stream_url}{sep}jwt={session_token}"

    return stream_url


def parse_channels_payload(
    channels_data: dict,
    categories_data: dict,
    stitcher_base: str,
    session_token: str,
) -> list:
    cat_map = {}
    raw_cats = categories_data.get("data") if isinstance(categories_data, dict) else categories_data
    if isinstance(raw_cats, list):
        for c in raw_cats:
            if isinstance(c, dict) and c.get("_id") and c.get("name"):
                cat_map[str(c["_id"])] = clean_str(c["name"])

    raw_list = channels_data.get("data") if isinstance(channels_data, dict) else channels_data
    if not isinstance(raw_list, list):
        return []

    parsed = []
    for ch in raw_list:
        if not isinstance(ch, dict):
            continue
        name = clean_str(ch.get("name") or "")
        if not name:
            continue

        hls_url = build_hls_url(ch, stitcher_base, session_token)
        if not hls_url:
            continue

        category = clean_str(ch.get("category") or "")
        if not category:
            cat_ids = ch.get("categoryIDs") or []
            if cat_ids and str(cat_ids[0]) in cat_map:
                category = cat_map[str(cat_ids[0])]
        if not category:
            category = "Pluto TV"

        parsed.append({
            "name": name,
            "number": int(ch.get("number") or 9999),
            "tvg_id": clean_str(ch.get("slug") or ch.get("_id") or ""),
            "logo": extract_logo(ch),
            "group": category,
            "url": hls_url,
        })

    return parsed


def fetch_via_api(debug_notes: list) -> list:
    device_id = str(uuid.uuid4())
    sid = str(uuid.uuid4())
    params = urlencode({
        "appName": "web",
        "appVersion": "8.0.0-111b2b9dc00bd0bea9030b30662159ed9e7c8bc6",
        "deviceVersion": "131.0.0",
        "deviceModel": "web",
        "deviceMake": "chrome",
        "deviceType": "web",
        "clientID": device_id,
        "clientModelNumber": "1.0.0",
        "sid": sid,
        "serverSideAds": "false",
        "drmCapabilities": "widevine:L3",
    })

    boot_data = http_get_json(f"{BOOT_URL}?{params}")
    session_token = boot_data.get("sessionToken") or ""
    servers = boot_data.get("servers") or {}
    stitcher_base = servers.get("stitcher") or "https://cfd-v4-service-channel-stitcher-use1-1.prd.pluto.tv"
    session_info = boot_data.get("session") or {}
    debug_notes.append(
        f"API Boot OK | Paese rilevato: {session_info.get('countryCode', 'N/A')} | Stitcher: {stitcher_base}"
    )

    ch_params = urlencode({"channelIds": "", "offset": 0, "limit": 1000, "sort": "number:asc"})
    channels_data = http_get_json(f"{CHANNELS_API}?{ch_params}", token=session_token)

    try:
        cat_params = urlencode({"offset": 0, "limit": 1000})
        categories_data = http_get_json(f"{CATEGORIES_API}?{cat_params}", token=session_token)
    except Exception:
        categories_data = {}

    return parse_channels_payload(channels_data, categories_data, stitcher_base, session_token)


def fetch_via_playwright(debug_notes: list) -> list:
    captured = {"boot": {}, "channels": {}, "categories": {}}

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
            locale="it-IT",
            timezone_id="Europe/Rome",
            user_agent=USER_AGENT,
            extra_http_headers={
                "X-Forwarded-For": ITALIAN_IP_HEADER,
                "Accept-Language": "it-IT,it;q=0.9",
            },
            viewport={"width": 1280, "height": 900},
        )
        page = context.new_page()

        def on_response(resp):
            u = resp.url
            try:
                if "boot.pluto.tv" in u and resp.status == 200:
                    captured["boot"] = resp.json()
                elif "/guide/channels" in u and resp.status == 200:
                    captured["channels"] = resp.json()
                elif "/guide/categories" in u and resp.status == 200:
                    captured["categories"] = resp.json()
            except Exception:
                pass

        page.on("response", on_response)
        page.goto(TARGET_URL, wait_until="domcontentloaded", timeout=45000)
        page.wait_for_timeout(6000)
        browser.close()

    boot_data = captured["boot"]
    session_token = boot_data.get("sessionToken") or ""
    servers = boot_data.get("servers") or {}
    stitcher_base = servers.get("stitcher") or "https://cfd-v4-service-channel-stitcher-use1-1.prd.pluto.tv"
    debug_notes.append(f"Fallback Playwright completato | Canali JSON intercettati: {bool(captured['channels'])}")

    return parse_channels_payload(
        captured["channels"],
        captured["categories"],
        stitcher_base,
        session_token,
    )


def main():
    channels = []
    debug_notes = []

    try:
        channels = fetch_via_api(debug_notes)
    except Exception as e:
        debug_notes.append(f"API diretta non riuscita ({e}), avvio fallback Playwright...")
        try:
            channels = fetch_via_playwright(debug_notes)
        except Exception:
            debug_notes.append(traceback.format_exc())

    # Rimuove eventuali duplicati mantenendo l'ordine per categoria e numero canale
    unique = []
    seen = set()
    for ch in channels:
        key = (ch["name"].lower(), ch["tvg_id"])
        if key not in seen:
            seen.add(key)
            unique.append(ch)

    unique.sort(key=lambda x: (x["group"].lower(), x["number"], x["name"].lower()))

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
        f.write(f"SORGENTE: {TARGET_URL}\n")
        f.write(f"CANALI PLUTO IT ESTRATTI: {len(unique)}\n")
        for note in debug_notes:
            f.write(f"{note}\n")
        f.write("\nPRIMI 10 CANALI:\n")
        for ch in unique[:10]:
            f.write(f"- [{ch['group']}] {ch['name']} -> {ch['url'][:90]}...\n")


if __name__ == "__main__":
    main()
