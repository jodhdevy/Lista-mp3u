import re
import traceback
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime
from zoneinfo import ZoneInfo
from playwright.sync_api import sync_playwright

OUTPUT_FILE = "rai_mediaset.m3u"
DEBUG_FILE = "debug_rai_mediaset.txt"

OPEN_EPG_URLS = [
    "https://www.open-epg.com/files/italy1.xml",
    "https://www.open-epg.com/files/italy2.xml",
    "https://www.open-epg.com/files/italy3.xml",
    "https://www.open-epg.com/files/italy4.xml",
]

ROME_TZ = ZoneInfo("Europe/Rome")

HTTP_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
        " (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "it-IT,it;q=0.9",
}

RAI_CHANNELS = [
    ("Rai 1", "https://www.raiplay.it/dirette/rai1", "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/rai-1-it.png"),
    ("Rai 2", "https://www.raiplay.it/dirette/rai2", "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/rai-2-it.png"),
    ("Rai 3", "https://www.raiplay.it/dirette/rai3", "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/rai-3-it.png"),
    ("Rai 4", "https://www.raiplay.it/dirette/rai4", "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/rai-4-it.png"),
    ("Rai 5", "https://www.raiplay.it/dirette/rai5", "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/rai-5-it.png"),
    ("Rai Movie", "https://www.raiplay.it/dirette/raimovie", "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/rai-movie-it.png"),
    ("Rai Premium", "https://www.raiplay.it/dirette/raipremium", "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/rai-premium-it.png"),
    ("Rai Gulp", "https://www.raiplay.it/dirette/raigulp", "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/rai-gulp-it.png"),
    ("Rai Yoyo", "https://www.raiplay.it/dirette/raiyoyo", "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/rai-yoyo-it.png"),
    ("Rai News 24", "https://www.raiplay.it/dirette/rainews24", "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/rai-news-24-it.png"),
    ("Rai Storia", "https://www.raiplay.it/dirette/raistoria", "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/rai-storia-it.png"),
    ("Rai Scuola", "https://www.raiplay.it/dirette/raiscuola", "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/rai-scuola-it.png"),
    ("Rai Sport", "https://www.raiplay.it/dirette/raisport", "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/rai-sport-it.png"),
]

MEDIASET_CHANNELS = [
    ("Canale 5", "https://mediasetinfinity.mediaset.it/diretta/canale5_cC5", "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/canale-5-it.png"),
    ("Italia 1", "https://mediasetinfinity.mediaset.it/diretta/italia1_cI1", "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/italia-1-it.png"),
    ("Rete 4", "https://mediasetinfinity.mediaset.it/diretta/rete4_cR4", "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/rete-4-it.png"),
    ("20 Mediaset", "https://mediasetinfinity.mediaset.it/diretta/20mediaset_cLB", "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/20-mediaset-it.png"),
    ("Iris", "https://mediasetinfinity.mediaset.it/diretta/iris_cKI", "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/iris-it.png"),
    ("La5", "https://mediasetinfinity.mediaset.it/diretta/la5_cKA", "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/la5-it.png"),
    ("Cine34", "https://mediasetinfinity.mediaset.it/diretta/cine34_cB6", "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/cine34-it.png"),
    ("Focus", "https://mediasetinfinity.mediaset.it/diretta/focus_cFU", "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/focus-it.png"),
    ("Top Crime", "https://mediasetinfinity.mediaset.it/diretta/topcrime_cLT", "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/top-crime-it.png"),
    ("Mediaset Extra", "https://mediasetinfinity.mediaset.it/diretta/mediasetextra_cKQ", "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/mediaset-extra-it.png"),
    ("Italia 2", "https://mediasetinfinity.mediaset.it/diretta/italia2_cI2", "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/italia-2-it.png"),
    ("TgCom24", "https://mediasetinfinity.mediaset.it/diretta/tgcom24_cKF", "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/tgcom24-it.png"),
    ("Boing", "https://mediasetinfinity.mediaset.it/diretta/boing_cKB", "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/boing-it.png"),
    ("Cartoonito", "https://mediasetinfinity.mediaset.it/diretta/cartoonito_cLA", "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/cartoonito-it.png"),
]


def normalize_key(name: str) -> str:
    txt = re.sub(r"[^a-z0-9]+", " ", str(name or "").lower()).strip()
    txt = re.sub(r"\brai\s*uno\b", "rai 1", txt)
    txt = re.sub(r"\brai\s*due\b", "rai 2", txt)
    txt = re.sub(r"\brai\s*tre\b", "rai 3", txt)
    drop = {"it", "ita", "italy", "italia", "hd", "fhd", "uhd", "4k", "sd", "tv"}
    return " ".join(t for t in txt.split() if t not in drop)


def load_epg_and_logos() -> tuple[dict, dict]:
    logos, epg_ids = {}, {}
    for xml_url in OPEN_EPG_URLS:
        try:
            req = urllib.request.Request(xml_url, headers=HTTP_HEADERS)
            with urllib.request.urlopen(req, timeout=15) as resp:
                root = ET.fromstring(resp.read())
            for ch_el in root.findall(".//channel"):
                ch_id = (ch_el.get("id") or "").strip()
                icon_el = ch_el.find("icon")
                src = (icon_el.get("src") or "").strip() if icon_el is not None else ""
                for disp_el in ch_el.findall("display-name"):
                    k = normalize_key(disp_el.text or "")
                    if not k:
                        continue
                    if src.startswith("http"):
                        logos[k] = src
                    if ch_id and k not in epg_ids:
                        epg_ids[k] = ch_id
        except Exception:
            pass
    return logos, epg_ids


def pick_best_master_url(urls: list[str]) -> tuple[str, str]:
    """Seleziona il master manifest alla massima qualita' disponibile."""
    if not urls:
        return "", ""

    # Priorita' a master playlist HLS (.m3u8) rispetto a sub-playlist a singolo bitrate o .mpd
    def score(u: str) -> tuple:
        low = u.lower()
        is_m3u8 = 1 if ".m3u8" in low else 0
        is_master = 1 if any(k in low for k in ("master", "index", "playlist", "relinker")) else 0
        not_chunk = 0 if any(k in low for k in ("chunklist", "segment", "audio", "sub")) else 1
        return (is_m3u8, is_master, not_chunk, -len(u))

    best = sorted(set(urls), key=score, reverse=True)[0]
    fmt = "HLS" if ".m3u8" in best.lower() else ("DASH" if ".mpd" in best.lower() else "RELINKER")
    return best, fmt


def inspect_hls_max_res(url: str, referer: str) -> str:
    """Legge il master .m3u8 e verifica la risoluzione massima e se e' presente DRM."""
    try:
        hdrs = dict(HTTP_HEADERS)
        hdrs["Referer"] = referer
        req = urllib.request.Request(url, headers=hdrs)
        with urllib.request.urlopen(req, timeout=12) as resp:
            body = resp.read().decode("utf-8", errors="ignore")
        if "SAMPLE-AES" in body or "edef8ba9-79d6-4ace-a3c8-27dcd51d21ed" in body.lower():
            return "DRM_PROTECTED"
        resolutions = re.findall(r"RESOLUTION=(\d+x\d+)", body)
        if resolutions:
            best_res = max(resolutions, key=lambda r: int(r.split("x")[0]) * int(r.split("x")[1]))
            return best_res
        return "HLS_OK"
    except Exception:
        return "UNKNOWN"


def capture_channel_stream(context, name: str, page_url: str, referer: str) -> tuple[str, str]:
    page = context.new_page()
    captured = []
    has_drm_license = False

    def on_request(req):
        nonlocal has_drm_license
        u = req.url
        low = u.lower()
        if any(k in low for k in ("widevine", "license", "drm", "clearkey", "fairplay")):
            has_drm_license = True
        if any(ext in low for ext in (".m3u8", ".mpd", "relinker/relinkerservlet.htm")):
            captured.append(u)

    page.on("request", on_request)
    try:
        page.goto(page_url, wait_until="domcontentloaded", timeout=35000)
        page.wait_for_timeout(4500)

        # Chiude eventuale banner cookie se blocca l'autoplay
        for btn_text in ("Accetta", "Accetta tutto", "Continua"):
            try:
                loc = page.get_by_role("button", name=re.compile(btn_text, re.I)).first
                if loc.is_visible(timeout=800):
                    loc.click(timeout=1000)
                    page.wait_for_timeout(2000)
                    break
            except Exception:
                pass

        # Cerca anche eventuali URL manifest nel sorgente pagina
        html = page.content()
        for m in re.finditer(r"https?://[^\s\"'<>]+?\.(?:m3u8|mpd)(?:\?[^\s\"'<>]*)?", html, re.I):
            captured.append(m.group(0))
    except Exception:
        pass
    finally:
        page.close()

    best_url, fmt = pick_best_master_url(captured)
    if not best_url:
        return "", "NO_STREAM"

    status = inspect_hls_max_res(best_url, referer)
    if has_drm_license or status == "DRM_PROTECTED":
        return best_url, f"{fmt} [DRM]"
    return best_url, f"{fmt} [{status}]"


def main():
    now_rome = datetime.now(ROME_TZ)
    logos_map, epg_map = load_epg_and_logos()

    entries = []
    debug_lines = [f"SCANSIONE RAI + MEDIASET (IT): {now_rome.strftime('%Y-%m-%d %H:%M')}"]

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(
                headless=True,
                args=[
                    "--no-sandbox",
                    "--disable-dev-shm-usage",
                    "--autoplay-policy=no-user-gesture-required",
                ],
            )
            context = browser.new_context(
                locale="it-IT",
                timezone_id="Europe/Rome",
                user_agent=HTTP_HEADERS["User-Agent"],
                viewport={"width": 1280, "height": 800},
            )

            # 1. RaiPlay
            debug_lines.append("--- RAIPLAY ---")
            for ch_name, ch_url, fallback_logo in RAI_CHANNELS:
                stream_url, info = capture_channel_stream(context, ch_name, ch_url, "https://www.raiplay.it/")
                k = normalize_key(ch_name)
                logo = logos_map.get(k, fallback_logo)
                tvg_id = epg_map.get(k, "")
                debug_lines.append(f"  - {ch_name}: {info} | EPG: {tvg_id or 'NO'} -> {stream_url or 'N/D'}")
                if stream_url:
                    entries.append({
                        "group": "RaiPlay HD",
                        "name": ch_name,
                        "url": stream_url,
                        "logo": logo,
                        "tvg_id": tvg_id,
                        "referer": "https://www.raiplay.it/",
                    })

            # 2. Mediaset Infinity
            debug_lines.append("--- MEDIASET INFINITY ---")
            for ch_name, ch_url, fallback_logo in MEDIASET_CHANNELS:
                stream_url, info = capture_channel_stream(
                    context, ch_name, ch_url, "https://mediasetinfinity.mediaset.it/"
                )
                k = normalize_key(ch_name)
                logo = logos_map.get(k, fallback_logo)
                tvg_id = epg_map.get(k, "")
                debug_lines.append(f"  - {ch_name}: {info} | EPG: {tvg_id or 'NO'} -> {stream_url or 'N/D'}")
                if stream_url:
                    entries.append({
                        "group": "Mediaset Infinity HD",
                        "name": ch_name,
                        "url": stream_url,
                        "logo": logo,
                        "tvg_id": tvg_id,
                        "referer": "https://mediasetinfinity.mediaset.it/",
                    })

            browser.close()
    except Exception:
        debug_lines.append("--- ERRORE ---")
        debug_lines.append(traceback.format_exc())

    out = ["#EXTM3U"]
    for item in entries:
        out.append(
            f'#EXTINF:-1 tvg-id="{item["tvg_id"]}" tvg-name="{item["name"]}" '
            f'tvg-logo="{item["logo"]}" group-title="{item["group"]}",{item["name"]}'
        )
        out.append(f'#EXTVLCOPT:http-user-agent={HTTP_HEADERS["User-Agent"]}')
        out.append(f'#EXTVLCOPT:http-referrer={item["referer"]}')
        out.append(item["url"])

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        f.write("\n".join(out) + "\n")

    with open(DEBUG_FILE, "w", encoding="utf-8") as f:
        f.write("\n".join(debug_lines) + "\n")


if __name__ == "__main__":
    main()
