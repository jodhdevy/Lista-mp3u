import json
import os
import re
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime
from zoneinfo import ZoneInfo

EASYPROXY_BASE = os.environ.get("EASYPROXY_URL", "https://easy.jodh.it").rstrip("/")
EASYPROXY_PWD = os.environ.get("EASYPROXY_PASSWORD", "")

OUTPUT_FILE = "rai_mediaset.m3u"
DEBUG_FILE = "debug_rai_mediaset.txt"
ROME_TZ = ZoneInfo("Europe/Rome")

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
    " (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)

HEADERS = {
    "User-Agent": USER_AGENT,
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "it-IT,it;q=0.9,en;q=0.8",
}

OPEN_EPG_URLS = [
    "https://www.open-epg.com/files/italy1.xml",
    "https://www.open-epg.com/files/italy2.xml",
    "https://www.open-epg.com/files/italy3.xml",
    "https://www.open-epg.com/files/italy4.xml",
]

# Canali RaiPlay (in chiaro, 1080p con output=62)
RAI_CHANNELS = [
    {
        "name": "Rai 1",
        "json_url": "https://www.raiplay.it/dirette/rai1.json",
        "relinker": "https://mediapolis.rai.it/relinker/relinkerServlet.htm?cont=2606803&output=62",
        "epg": "Rai1.it",
        "logo": "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/rai-1-it.png",
    },
    {
        "name": "Rai 2",
        "json_url": "https://www.raiplay.it/dirette/rai2.json",
        "relinker": "https://mediapolis.rai.it/relinker/relinkerServlet.htm?cont=308718&output=62",
        "epg": "Rai2.it",
        "logo": "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/rai-2-it.png",
    },
    {
        "name": "Rai 3",
        "json_url": "https://www.raiplay.it/dirette/rai3.json",
        "relinker": "https://mediapolis.rai.it/relinker/relinkerServlet.htm?cont=308709&output=62",
        "epg": "Rai3.it",
        "logo": "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/rai-3-it.png",
    },
    {
        "name": "Rai 4",
        "json_url": "https://www.raiplay.it/dirette/rai4.json",
        "relinker": "https://mediapolis.rai.it/relinker/relinkerServlet.htm?cont=746966&output=62",
        "epg": "Rai4.it",
        "logo": "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/rai-4-it.png",
    },
    {
        "name": "Rai 5",
        "json_url": "https://www.raiplay.it/dirette/rai5.json",
        "relinker": "https://mediapolis.rai.it/relinker/relinkerServlet.htm?cont=395276&output=62",
        "epg": "Rai5.it",
        "logo": "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/rai-5-it.png",
    },
    {
        "name": "Rai Movie",
        "json_url": "https://www.raiplay.it/dirette/raimovie.json",
        "relinker": "https://mediapolis.rai.it/relinker/relinkerServlet.htm?cont=747002&output=62",
        "epg": "RaiMovie.it",
        "logo": "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/rai-movie-it.png",
    },
    {
        "name": "Rai Premium",
        "json_url": "https://www.raiplay.it/dirette/raipremium.json",
        "relinker": "https://mediapolis.rai.it/relinker/relinkerServlet.htm?cont=746992&output=62",
        "epg": "RaiPremium.it",
        "logo": "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/rai-premium-it.png",
    },
    {
        "name": "Rai Gulp",
        "json_url": "https://www.raiplay.it/dirette/raigulp.json",
        "relinker": "https://mediapolis.rai.it/relinker/relinkerServlet.htm?cont=746953&output=62",
        "epg": "RaiGulp.it",
        "logo": "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/rai-gulp-it.png",
    },
    {
        "name": "Rai Yoyo",
        "json_url": "https://www.raiplay.it/dirette/raiyoyo.json",
        "relinker": "https://mediapolis.rai.it/relinker/relinkerServlet.htm?cont=746899&output=62",
        "epg": "RaiYoyo.it",
        "logo": "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/rai-yoyo-it.png",
    },
    {
        "name": "Rai News 24",
        "json_url": "https://www.raiplay.it/dirette/rainews24.json",
        "relinker": "https://mediapolis.rai.it/relinker/relinkerServlet.htm?cont=1&output=62",
        "epg": "RaiNews24.it",
        "logo": "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/rai-news-24-it.png",
    },
    {
        "name": "Rai Storia",
        "json_url": "https://www.raiplay.it/dirette/raistoria.json",
        "relinker": "https://mediapolis.rai.it/relinker/relinkerServlet.htm?cont=746990&output=62",
        "epg": "RaiStoria.it",
        "logo": "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/rai-storia-it.png",
    },
    {
        "name": "Rai Scuola",
        "json_url": "https://www.raiplay.it/dirette/raiscuola.json",
        "relinker": "https://mediapolis.rai.it/relinker/relinkerServlet.htm?cont=747011&output=62",
        "epg": "RaiScuola.it",
        "logo": "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/rai-scuola-it.png",
    },
    {
        "name": "Rai Sport",
        "json_url": "https://www.raiplay.it/dirette/raisport.json",
        "relinker": "https://mediapolis.rai.it/relinker/relinkerServlet.htm?cont=358025&output=62",
        "epg": "RaiSport.it",
        "logo": "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/rai-sport-it.png",
    },
]

# Canali Mediaset Infinity (callSign ufficiali thePlatform Mediaset)
MEDIASET_CHANNELS = [
    {
        "name": "Canale 5",
        "call_sign": "C5",
        "epg": "Canale5.it",
        "logo": "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/canale-5-it.png",
    },
    {
        "name": "Italia 1",
        "call_sign": "I1",
        "epg": "Italia1.it",
        "logo": "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/italia-1-it.png",
    },
    {
        "name": "Rete 4",
        "call_sign": "R4",
        "epg": "Rete4.it",
        "logo": "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/rete-4-it.png",
    },
    {
        "name": "20 Mediaset",
        "call_sign": "LB",
        "epg": "20Mediaset.it",
        "logo": "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/20-mediaset-it.png",
    },
    {
        "name": "Iris",
        "call_sign": "KI",
        "epg": "Iris.it",
        "logo": "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/iris-it.png",
    },
    {
        "name": "La5",
        "call_sign": "KA",
        "epg": "La5.it",
        "logo": "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/la5-it.png",
    },
    {
        "name": "Cine34",
        "call_sign": "B6",
        "epg": "Cine34.it",
        "logo": "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/cine34-it.png",
    },
    {
        "name": "Focus",
        "call_sign": "FU",
        "epg": "Focus.it",
        "logo": "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/focus-it.png",
    },
    {
        "name": "Top Crime",
        "call_sign": "LT",
        "epg": "TopCrime.it",
        "logo": "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/top-crime-it.png",
    },
    {
        "name": "Italia 2",
        "call_sign": "I2",
        "epg": "Italia2.it",
        "logo": "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/italia-2-it.png",
    },
    {
        "name": "Mediaset Extra",
        "call_sign": "KQ",
        "epg": "MediasetExtra.it",
        "logo": "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/mediaset-extra-it.png",
    },
    {
        "name": "TgCom24",
        "call_sign": "KF",
        "epg": "TgCom24.it",
        "logo": "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/tgcom24-it.png",
    },
    {
        "name": "Boing",
        "call_sign": "KB",
        "epg": "Boing.it",
        "logo": "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/boing-it.png",
    },
    {
        "name": "Cartoonito",
        "call_sign": "LA",
        "epg": "Cartoonito.it",
        "logo": "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/cartoonito-it.png",
    },
]


def http_get(url: str, extra_headers: dict | None = None, timeout: int = 12) -> str:
    hdrs = dict(HEADERS)
    if extra_headers:
        hdrs.update(extra_headers)
    req = urllib.request.Request(url, headers=hdrs)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", errors="ignore")


def normalize_channel_key(name: str) -> str:
    txt = str(name or "").lower()
    txt = re.sub(r"\[[^\]]*\]|\([^\)]*\)", " ", txt)
    txt = re.sub(r"[^a-z0-9]+", " ", txt).strip()
    drop = {"it", "ita", "italy", "italia", "hd", "fhd", "uhd", "4k", "sd", "tv"}
    return " ".join(t for t in txt.split() if t not in drop)


def load_open_epg() -> tuple[dict, dict]:
    logos = {}
    epg_ids = {}
    for url in OPEN_EPG_URLS:
        try:
            req = urllib.request.Request(url, headers=HEADERS)
            with urllib.request.urlopen(req, timeout=12) as resp:
                raw = resp.read()
            root = ET.fromstring(raw)
            for ch in root.findall(".//channel"):
                cid = (ch.get("id") or "").strip()
                icon = ch.find("icon")
                src = (icon.get("src") or "").strip() if icon is not None else ""
                for d in ch.findall("display-name"):
                    k = normalize_channel_key(d.text or "")
                    if not k:
                        continue
                    if src.startswith("http"):
                        logos[k] = src
                    if cid and k not in epg_ids:
                        epg_ids[k] = cid
        except Exception:
            pass
    return logos, epg_ids


def wrap_easyproxy(stream_url: str, referer: str = "", origin: str = "", user_agent: str = USER_AGENT) -> str:
    params = [("d", stream_url)]
    if EASYPROXY_PWD:
        params.append(("api_password", EASYPROXY_PWD))
    if user_agent:
        params.append(("h_User-Agent", user_agent))
    if referer:
        params.append(("h_Referer", referer))
    if origin:
        params.append(("h_Origin", origin))
    return f"{EASYPROXY_BASE}/proxy/manifest.m3u8?{urllib.parse.urlencode(params)}"


def resolve_rai_url(ch: dict) -> tuple[str, str]:
    try:
        raw = http_get(ch["json_url"], extra_headers={"Referer": "https://www.raiplay.it/"})
        data = json.loads(raw)
        video_url = ((data.get("video") or {}).get("content_url") or "").strip()
        if video_url.startswith("http"):
            # Forza output=62 (1080p) sul relinker Rai
            if "relinkerServlet.htm" in video_url:
                if "output=" in video_url:
                    video_url = re.sub(r"output=\d+", "output=62", video_url)
                else:
                    sep = "&" if "?" in video_url else "?"
                    video_url = f"{video_url}{sep}output=62"
            return video_url, "JSON_API_1080P"
    except Exception:
        pass
    return ch["relinker"], "RELINKER_1080P"


def fetch_mediaset_feeds() -> dict[str, list[str]]:
    """Recupera dal feed pubblico Mediaset Infinity gli URL SMIL/streaming per ogni callSign."""
    feed_urls = [
        "https://feed.entertainment.tv.theplatform.eu/f/PR1GhC/mediaset-prod-all-stations?form=json",
        "https://feed.entertainment.tv.theplatform.eu/f/PR1GhC/mediaset-prod-ext-stations?form=json",
    ]
    by_callsign: dict[str, list[str]] = {}
    for f_url in feed_urls:
        try:
            raw = http_get(
                f_url,
                extra_headers={
                    "Origin": "https://mediasetinfinity.mediaset.it",
                    "Referer": "https://mediasetinfinity.mediaset.it/",
                },
            )
            data = json.loads(raw)
            for entry in data.get("entries") or []:
                cs = (entry.get("mediasetstation$callSign") or entry.get("callSign") or "").strip().upper()
                if not cs:
                    continue
                urls = by_callsign.setdefault(cs, [])
                for media in entry.get("media") or []:
                    for content in media.get("content") or []:
                        u = (content.get("url") or "").strip()
                        if u.startswith("http") and u not in urls:
                            urls.append(u)
                # Fallback URL directo sul feed
                tuning = entry.get("mediasetstation$tuningUrl") or ""
                if tuning.startswith("http") and tuning not in urls:
                    urls.append(tuning)
        except Exception:
            pass
    return by_callsign


def resolve_mediaset_stream(candidate_urls: list[str], call_sign: str) -> tuple[str, str]:
    """Risolve il SMIL/selector thePlatform in un URL HLS/DASH reale."""
    # Fallback diretto sul pattern CDN Mediaset se il SMIL richiede auth
    cs_low = call_sign.lower()
    fallback_candidates = list(candidate_urls) + [
        f"https://live02-seg.msf.cdn.mediaset.net/live/ch-{cs_low}/{cs_low}-clr-01.isml/index.m3u8",
        f"https://live02-seg.msf.cdn.mediaset.net/live/ch-{cs_low}/{cs_low}-clr-01.isml/manifest.mpd",
    ]

    for u in fallback_candidates:
        if "theplatform.eu" in u:
            try:
                sep = "&" if "?" in u else "?"
                smil_url = f"{u}{sep}formats=m3u,mpeg4&format=SMIL"
                smil = http_get(
                    smil_url,
                    extra_headers={
                        "Origin": "https://mediasetinfinity.mediaset.it",
                        "Referer": "https://mediasetinfinity.mediaset.it/",
                    },
                )
                m = re.search(r'<video[^>]+src="([^"]+)"', smil, re.I)
                if m:
                    resolved = m.group(1).replace("&amp;", "&")
                    if resolved.startswith("http") and "error" not in resolved.lower():
                        return resolved, "SMIL_RESOLVED"
            except Exception:
                continue
        elif u.startswith("http"):
            return u, "CDN_URL"

    return fallback_candidates[-1], "FALLBACK_CDN"


def verify_proxy(proxied_url: str) -> tuple[bool, str]:
    try:
        body = http_get(proxied_url, timeout=14)
        if "#EXTM3U" in body:
            res = re.findall(r"RESOLUTION=(\d+x\d+)", body)
            best = max(res, key=lambda r: int(r.split("x")[0])) if res else "OK"
            return True, f"OK ({best})"
        if "<MPD" in body:
            return True, "OK (DASH MPD)"
        return False, "NO_MANIFEST"
    except Exception as e:
        return False, f"ERR ({type(e).__name__})"


def main():
    now_rome = datetime.now(ROME_TZ)
    logos_epg, ids_epg = load_open_epg()
    mediaset_feeds = fetch_mediaset_feeds()

    lines = ["#EXTM3U"]
    debug = [
        f"SCANSIONE RAI + MEDIASET VIA EASYPROXY ({EASYPROXY_BASE}): {now_rome.strftime('%Y-%m-%d %H:%M')}",
        f"Open-EPG caricati: {len(ids_epg)} canali | Feed Mediaset trovati: {len(mediaset_feeds)} callSign",
        "",
        "--- RAIPLAY (1080p via EasyProxy) ---",
    ]

    # 1. RaiPlay
    for ch in RAI_CHANNELS:
        key = normalize_channel_key(ch["name"])
        logo = logos_epg.get(key) or ch["logo"]
        tvg_id = ids_epg.get(key) or ch["epg"]
        raw_url, source = resolve_rai_url(ch)
        proxied = wrap_easyproxy(
            raw_url,
            referer="https://www.raiplay.it/",
            origin="https://www.raiplay.it",
            user_agent="rainet/4.0.5" if "forceUserAgent" in raw_url else USER_AGENT,
        )
        ok, status = verify_proxy(proxied)
        debug.append(f"  - {ch['name']}: {status} [{source}] | EPG: {tvg_id} -> {raw_url}")
        if ok:
            lines.append(
                f'#EXTINF:-1 tvg-id="{tvg_id}" tvg-name="{ch["name"]}" tvg-logo="{logo}" group-title="RaiPlay HD",{ch["name"]}'
            )
            lines.append(proxied)

    # 2. Mediaset Infinity
    debug.append("")
    debug.append("--- MEDIASET INFINITY (via EasyProxy) ---")
    for ch in MEDIASET_CHANNELS:
        key = normalize_channel_key(ch["name"])
        logo = logos_epg.get(key) or ch["logo"]
        tvg_id = ids_epg.get(key) or ch["epg"]
        cs = ch["call_sign"]
        raw_url, source = resolve_mediaset_stream(mediaset_feeds.get(cs, []), cs)
        proxied = wrap_easyproxy(
            raw_url,
            referer="https://mediasetinfinity.mediaset.it/",
            origin="https://mediasetinfinity.mediaset.it",
        )
        ok, status = verify_proxy(proxied)
        debug.append(f"  - {ch['name']} [{cs}]: {status} [{source}] | EPG: {tvg_id} -> {raw_url}")
        if ok:
            lines.append(
                f'#EXTINF:-1 tvg-id="{tvg_id}" tvg-name="{ch["name"]}" tvg-logo="{logo}" group-title="Mediaset HD",{ch["name"]}'
            )
            lines.append(proxied)

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")

    with open(DEBUG_FILE, "w", encoding="utf-8") as f:
        f.write("\n".join(debug) + "\n")


if __name__ == "__main__":
    main()
