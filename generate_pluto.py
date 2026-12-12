from concurrent.futures import ThreadPoolExecutor, as_completed
import json
import re
import traceback
import urllib.parse
import urllib.request
import uuid

BOOT_URL = "https://boot.pluto.tv/v4/start"
DEFAULT_CHANNELS_SERVER = "https://service-channels.clusters.pluto.tv"
DEFAULT_STITCHER_SERVER = "https://cfd-v4-service-channel-stitcher-use1-1.prd.pluto.tv"

# IP italiano necessario quando lo script gira sui server USA di GitHub Actions
ITALIAN_IP = "151.38.39.114"

OUTPUT_FILE = "pluto.m3u"
DEBUG_FILE = "debug_pluto.txt"


def clean_str(val: str) -> str:
    return " ".join(str(val or "").replace('"', "").replace(",", " ").split()).strip()


def http_get_text(url: str, params: dict = None, headers: dict = None, timeout: int = 20):
    if params:
        query = urllib.parse.urlencode(params)
        sep = "&" if "?" in url else "?"
        url = f"{url}{sep}{query}"
    req = urllib.request.Request(url, headers=headers or {}, method="GET")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.getcode(), resp.read().decode("utf-8", errors="ignore")


def http_get_json(url: str, params: dict = None, headers: dict = None, timeout: int = 25):
    status, raw_body = http_get_text(url, params=params, headers=headers, timeout=timeout)
    return status, json.loads(raw_body)


def extract_logo(images: list) -> str:
    if not isinstance(images, list):
        return ""
    preferred = ("colorLogoPNG", "solidLogoPNG", "logo", "featuredImage")
    for img_type in preferred:
        for img in images:
            if isinstance(img, dict) and img.get("type") == img_type and img.get("url"):
                return img["url"]
    for img in images:
        if isinstance(img, dict) and img.get("url"):
            return img["url"]
    return ""


def attach_master_query(candidate_url: str, master_url: str, session_token: str) -> str:
    """Preserva i parametri di sessione/JWT del master.m3u8 sulla variante HD selezionata."""
    master_query = urllib.parse.urlsplit(master_url).query
    cand_parts = urllib.parse.urlsplit(candidate_url)
    if not cand_parts.query and master_query:
        candidate_url = urllib.parse.urlunsplit((
            cand_parts.scheme,
            cand_parts.netloc,
            cand_parts.path,
            master_query,
            cand_parts.fragment,
        ))
    if session_token and "jwt=" not in candidate_url:
        sep = "&" if "?" in candidate_url else "?"
        candidate_url = f"{candidate_url}{sep}jwt={session_token}"
    return candidate_url


def resolve_best_variant(ch: dict, headers: dict, session_token: str) -> dict:
    """Scarica il master.m3u8 del canale e seleziona la traccia con bitrate/risoluzione massima."""
    master_url = ch["master_url"]
    try:
        _, manifest = http_get_text(master_url, headers=headers, timeout=12)
        lines = [l.strip() for l in manifest.splitlines() if l.strip()]

        best_bw = -1
        best_res = "N/D"
        best_url = None

        for i, line in enumerate(lines):
            if line.startswith("#EXT-X-STREAM-INF:"):
                m_bw = re.search(r"BANDWIDTH=(\d+)", line)
                m_res = re.search(r"RESOLUTION=(\d+x\d+)", line)
                bw = int(m_bw.group(1)) if m_bw else 0
                res = m_res.group(1) if m_res else "N/D"

                for j in range(i + 1, len(lines)):
                    if not lines[j].startswith("#"):
                        raw_variant = urllib.parse.urljoin(master_url, lines[j])
                        candidate_url = attach_master_query(raw_variant, master_url, session_token)
                        if bw > best_bw:
                            best_bw = bw
                            best_res = res
                            best_url = candidate_url
                        break

        if best_url:
            ch["url"] = best_url
            ch["quality"] = f"{best_res} @ {best_bw // 1000} kbps"
            return ch
    except Exception:
        pass

    ch["url"] = master_url
    ch["quality"] = "Auto (master.m3u8)"
    return ch


def main():
    client_id = str(uuid.uuid4())
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
            " (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
        ),
        "Accept": "application/json, text/plain, */*",
        "Origin": "https://pluto.tv",
        "Referer": "https://pluto.tv/",
        "X-Forwarded-For": ITALIAN_IP,
        "Client-IP": ITALIAN_IP,
    }

    boot_params = {
        "appName": "web",
        "appVersion": "8.0.0-111b2b9dc00bd0bea9030b30662159ed9e7c8bc6",
        "deviceVersion": "131.0.0",
        "deviceModel": "web",
        "deviceMake": "chrome",
        "deviceType": "web",
        "clientID": client_id,
        "clientModelNumber": "1.0.0",
        "serverSideAds": "false",
        "drmCapabilities": "widevine:L3",
    }

    channels_raw = []
    channels_extracted = []
    boot_status = "Errore"
    country = "N/D"
    stitcher_url = DEFAULT_STITCHER_SERVER
    channels_api_status = "Non chiamato"
    errors = []

    try:
        status_code, boot_data = http_get_json(BOOT_URL, params=boot_params, headers=headers, timeout=20)
        boot_status = f"OK ({status_code})"

        session_token = boot_data.get("sessionToken", "")
        servers = boot_data.get("servers") or {}
        channels_server = servers.get("channels") or DEFAULT_CHANNELS_SERVER
        stitcher_url = servers.get("stitcher") or DEFAULT_STITCHER_SERVER
        session_info = boot_data.get("session") or {}
        country = session_info.get("countryCode") or "IT"

        if not session_token:
            raise RuntimeError("sessionToken mancante nella risposta di boot")

        guide_headers = dict(headers)
        guide_headers["Authorization"] = f"Bearer {session_token}"

        guide_params = {
            "channelIds": "",
            "offset": "0",
            "limit": "1000",
            "sort": "number:asc",
        }
        guide_url = f"{channels_server.rstrip('/')}/v2/guide/channels"
        guide_code, payload = http_get_json(guide_url, params=guide_params, headers=guide_headers, timeout=25)
        channels_api_status = f"HTTP {guide_code}"

        raw_list = payload.get("data", []) if isinstance(payload, dict) else payload

        for ch in raw_list:
            if not isinstance(ch, dict):
                continue
            ch_id = str(ch.get("id") or ch.get("_id") or "").strip()
            name = clean_str(ch.get("name"))
            if not ch_id or not name:
                continue

            number = ch.get("number")
            category = clean_str(ch.get("category") or "Pluto TV IT")
            logo = extract_logo(ch.get("images") or [])

            stitched = ch.get("stitched") or {}
            master_url = ""
            for u_obj in stitched.get("urls") or []:
                if isinstance(u_obj, dict) and u_obj.get("type") == "hls" and u_obj.get("url"):
                    master_url = u_obj["url"].strip()
                    break

            if not master_url:
                path = stitched.get("path") or f"/v2/stitch/hls/channel/{ch_id}/master.m3u8"
                master_url = f"{stitcher_url.rstrip('/')}{path}"

            if "jwt=" not in master_url:
                sep = "&" if "?" in master_url else "?"
                master_url = f"{master_url}{sep}jwt={session_token}&masterJWTPassthrough=true"

            channels_raw.append({
                "id": ch_id,
                "number": number,
                "name": name,
                "category": category,
                "logo": logo,
                "master_url": master_url,
                "url": master_url,
                "quality": "Auto",
            })

        if channels_raw:
            resolved_map = {}
            with ThreadPoolExecutor(max_workers=15) as executor:
                futures = {
                    executor.submit(resolve_best_variant, ch, headers, session_token): idx
                    for idx, ch in enumerate(channels_raw)
                }
                for fut in as_completed(futures):
                    idx = futures[fut]
                    resolved_map[idx] = fut.result()

            channels_extracted = [resolved_map[i] for i in range(len(channels_raw))]

    except Exception:
        errors.append(traceback.format_exc())

    lines = ["#EXTM3U"]
    for ch in channels_extracted:
        tvg_id = f"pluto.it.{ch['id']}"
        logo_attr = f' tvg-logo="{ch["logo"]}"' if ch["logo"] else ""
        chno_attr = f' tvg-chno="{ch["number"]}"' if ch["number"] is not None else ""
        lines.append(
            f'#EXTINF:-1 tvg-id="{tvg_id}" tvg-name="{ch["name"]}"'
            f'{logo_attr}{chno_attr} group-title="Pluto TV - {ch["category"]}",{ch["name"]}'
        )
        lines.append(ch["url"])

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")

    with open(DEBUG_FILE, "w", encoding="utf-8") as f:
        f.write("SORGENTE: https://pluto.tv/it/watch/live-tv/\n")
        f.write(f"CANALI PLUTO IT ESTRATTI: {len(channels_extracted)}\n")
        f.write(f"API Boot {boot_status} | Guide API: {channels_api_status} | Paese rilevato: {country} | Stitcher: {stitcher_url}\n\n")
        f.write("PRIMI 10 CANALI:\n")
        for ch in channels_extracted[:10]:
            f.write(f"  - [{ch['number']}] {ch['name']} ({ch['category']}) -> {ch['quality']}\n")
        if errors:
            f.write("\n--- ERRORI ---\n" + "\n".join(errors) + "\n")


if __name__ == "__main__":
    main()
