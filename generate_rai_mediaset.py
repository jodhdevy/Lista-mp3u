import re
import json
import traceback
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime
from zoneinfo import ZoneInfo

EASYPROXY_BASE = "https://easy.jodh.it"
EASYPROXY_PASS = "Param1997@"

OUTPUT_FILE = "rai_mediaset.m3u"
DEBUG_FILE = "debug_rai_mediaset.txt"

OPEN_EPG_URLS = [
    "https://www.open-epg.com/files/italy1.xml",
    "https://www.open-epg.com/files/italy2.xml",
    "https://www.open-epg.com/files/italy3.xml",
    "https://www.open-epg.com/files/italy4.xml",
]

ROME_TZ = ZoneInfo("Europe/Rome")

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
    " (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)

HTTP_HEADERS = {
    "User-Agent": USER_AGENT,
    "Accept-Language": "it-IT,it;q=0.9",
}

# (Nome Canale, JSON RaiPlay, Fallback Relinker Ufficiale 1080p, Logo Fallback, EPG Fallback)
RAI_CHANNELS = [
    (
        "Rai 1",
        "https://www.raiplay.it/dirette/rai1.json",
        "https://mediapolis.rai.it/relinker/relinkerServlet.htm?cont=2606803&output=16&forceUserAgent=rainet/4.0.5",
        "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/rai-1-it.png",
        "Rai1.it",
    ),
    (
        "Rai 2",
        "https://www.raiplay.it/dirette/rai2.json",
        "https://mediapolis.rai.it/relinker/relinkerServlet.htm?cont=308718&output=16&forceUserAgent=rainet/4.0.5",
        "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/rai-2-it.png",
        "Rai2.it",
    ),
    (
        "Rai 3",
        "https://www.raiplay.it/dirette/rai3.json",
        "https://mediapolis.rai.it/relinker/relinkerServlet.htm?cont=308709&output=16&forceUserAgent=rainet/4.0.5",
        "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/rai-3-it.png",
        "Rai3.it",
    ),
    (
        "Rai 4",
        "https://www.raiplay.it/dirette/rai4.json",
        "https://mediapolis.rai.it/relinker/relinkerServlet.htm?cont=746966&output=16&forceUserAgent=rainet/4.0.5",
        "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/rai-4-it.png",
        "Rai4.it",
    ),
    (
        "Rai 5",
        "https://www.raiplay.it/dirette/rai5.json",
        "https://mediapolis.rai.it/relinker/relinkerServlet.htm?cont=395276&output=16&forceUserAgent=rainet/4.0.5",
        "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/rai-5-it.png",
        "Rai5.it",
    ),
    (
        "Rai Movie",
        "https://www.raiplay.it/dirette/raimovie.json",
        "https://mediapolis.rai.it/relinker/relinkerServlet.htm?cont=747002&output=16&forceUserAgent=rainet/4.0.5",
        "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/rai-movie-it.png",
        "RaiMovie.it",
    ),
    (
        "Rai Premium",
        "https://www.raiplay.it/dirette/raipremium.json",
        "https://mediapolis.rai.it/relinker/relinkerServlet.htm?cont=746992&output=16&forceUserAgent=rainet/4.0.5",
        "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/rai-premium-it.png",
        "RaiPremium.it",
    ),
    (
        "Rai Gulp",
        "https://www.raiplay.it/dirette/raigulp.json",
        "https://mediapolis.rai.it/relinker/relinkerServlet.htm?cont=746953&output=16&forceUserAgent=rainet/4.0.5",
        "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/rai-gulp-it.png",
        "RaiGulp.it",
    ),
    (
        "Rai Yoyo",
        "https://www.raiplay.it/dirette/raiyoyo.json",
        "https://mediapolis.rai.it/relinker/relinkerServlet.htm?cont=746899&output=16&forceUserAgent=rainet/4.0.5",
        "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/rai-yoyo-it.png",
        "RaiYoyo.it",
    ),
    (
        "Rai News 24",
        "https://www.raiplay.it/dirette/rainews24.json",
        "https://mediapolis.rai.it/relinker/relinkerServlet.htm?cont=1&output=16&forceUserAgent=rainet/4.0.5",
        "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/rai-news-24-it.png",
        "RaiNews24.it",
    ),
    (
        "Rai Storia",
        "https://www.raiplay.it/dirette/raistoria.json",
        "https://mediapolis.rai.it/relinker/relinkerServlet.htm?cont=746990&output=16&forceUserAgent=rainet/4.0.5",
        "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/rai-storia-it.png",
        "RaiStoria.it",
    ),
    (
        "Rai Scuola",
        "https://www.raiplay.it/dirette/raiscuola.json",
        "https://mediapolis.rai.it/relinker/relinkerServlet.htm?cont=747011&output=16&forceUserAgent=rainet/4.0.5",
        "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/rai-scuola-it.png",
        "RaiScuola.it",
    ),
    (
        "Rai Sport",
        "https://www.raiplay.it/dirette/raisport.json",
        "https://mediapolis.rai.it/relinker/relinkerServlet.htm?cont=358025&output=16&forceUserAgent=rainet/4.0.5",
        "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/rai-sport-it.png",
        "RaiSport.it",
    ),
]

# Flussi Mediaset in chiaro (non Widevine)
MEDIASET_FTA_CHANNELS = [
    (
        "TgCom24",
        "https://live02-seg.msf.cdn.mediaset.net/live/ch-kf/kf-clr-01.isml/index.m3u8",
        "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/tgcom24-it.png",
        "TgCom24.it",
    ),
]


def wrap_easyproxy(stream_url: str, referer: str) -> str:
    """Costruisce URL HLS proxato tramite easy.jodh.it."""
    params = {
        "api_password": EASYPROXY_PASS,
        "d": stream_url,
        "h_User-Agent": USER_AGENT,
        "h_Referer": referer,
    }
    return f"{EASYPROXY_BASE.rstrip('/')}/proxy/hls/manifest.m3u8?{urllib.parse.urlencode(params)}"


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


def fetch_rai_relinker_from_json(json_url: str) -> str:
    """Legge il JSON ufficiale RaiPlay e ricava l'URL relinker aggiornato."""
    try:
        hdrs = dict(HTTP_HEADERS)
        hdrs["Referer"] = "https://www.raiplay.it/"
        req = urllib.request.Request(json_url, headers=hdrs)
        with urllib.request.urlopen(req, timeout=12) as resp:
            data = json.loads(resp.read().decode("utf-8", errors="ignore"))
        video = data.get("video") or {}
        content_url = (video.get("content_url") or "").strip()
        if content_url.startswith("http"):
            if "output=" not in content_url:
                sep = "&" if "?" in content_url else "?"
                content_url = f"{content_url}{sep}output=16"
            return content_url
    except Exception:
        pass
    return ""


def check_easyproxy_stream(proxied_url: str) -> str:
    """Verifica rapidamente che easy.jodh.it risponda con un manifest HLS valido."""
    try:
        req = urllib.request.Request(proxied_url, headers=HTTP_HEADERS)
        with urllib.request.urlopen(req, timeout=15) as resp:
            body = resp.read(4096).decode("utf-8", errors="ignore")
        if "#EXTM3U" in body:
            res = re.findall(r"RESOLUTION=(\d+x\d+)", body)
            if res:
                best = max(res, key=lambda r: int(r.split("x")[0]) * int(r.split("x")[1]))
                return f"OK ({best})"
            return "OK (HLS)"
        return f"RISPOSTA_NON_M3U"
    except Exception as e:
        return f"ERR ({type(e).__name__})"


def main():
    now_rome = datetime.now(ROME_TZ)
    logos_map, epg_map = load_epg_and_logos()

    entries = []
    debug_lines = [
        f"SCANSIONE RAI + MEDIASET VIA EASYPROXY ({EASYPROXY_BASE}): {now_rome.strftime('%Y-%m-%d %H:%M')}",
        f"Open-EPG caricati: {len(epg_map)} canali",
        "--- RAIPLAY (1080p via EasyProxy) ---",
    ]

    try:
        for ch_name, json_url, fallback_relinker, fallback_logo, fallback_epg in RAI_CHANNELS:
            raw_url = fetch_rai_relinker_from_json(json_url) or fallback_relinker
            source_type = "JSON_API" if raw_url != fallback_relinker else "RELINKER_FALLBACK"
            proxied_url = wrap_easyproxy(raw_url, "https://www.raiplay.it/")
            status = check_easyproxy_stream(proxied_url)

            k = normalize_key(ch_name)
            logo = logos_map.get(k, fallback_logo)
            tvg_id = epg_map.get(k, fallback_epg)

            debug_lines.append(f"  - {ch_name}: {status} [{source_type}] | EPG: {tvg_id} -> {raw_url}")
            entries.append({
                "group": "RaiPlay HD",
                "name": ch_name,
                "url": proxied_url,
                "logo": logo,
                "tvg_id": tvg_id,
            })

        debug_lines.append("--- MEDIASET FTA (via EasyProxy) ---")
        for ch_name, raw_url, fallback_logo, fallback_epg in MEDIASET_FTA_CHANNELS:
            proxied_url = wrap_easyproxy(raw_url, "https://mediasetinfinity.mediaset.it/")
            status = check_easyproxy_stream(proxied_url)

            k = normalize_key(ch_name)
            logo = logos_map.get(k, fallback_logo)
            tvg_id = epg_map.get(k, fallback_epg)

            debug_lines.append(f"  - {ch_name}: {status} | EPG: {tvg_id} -> {raw_url}")
            entries.append({
                "group": "Mediaset HD",
                "name": ch_name,
                "url": proxied_url,
                "logo": logo,
                "tvg_id": tvg_id,
            })

    except Exception:
        debug_lines.append("--- ERRORE ---")
        debug_lines.append(traceback.format_exc())

    out = ["#EXTM3U"]
    for item in entries:
        out.append(
            f'#EXTINF:-1 tvg-id="{item["tvg_id"]}" tvg-name="{item["name"]}" '
            f'tvg-logo="{item["logo"]}" group-title="{item["group"]}",{item["name"]}'
        )
        out.append(item["url"])

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        f.write("\n".join(out) + "\n")

    with open(DEBUG_FILE, "w", encoding="utf-8") as f:
        f.write("\n".join(debug_lines) + "\n")


if __name__ == "__main__":
    main()
