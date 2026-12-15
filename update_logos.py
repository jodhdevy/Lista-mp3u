from concurrent.futures import ThreadPoolExecutor
import csv
import datetime
import difflib
import glob
import io
import re
import zipfile
import requests

TARGET_FILES = {"dlhd.m3u", "italia.m3u"}
HDR_DEFAULT = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    )
}
HDR_WIKI = {
    "User-Agent": "ListaM3U-LogoBot/1.0 (https://github.com/jodhdevy/Lista-mp3u)"
}

DLHD_ID_MAP = {
    "850": ["rai1"],
    "851": ["rai2"],
    "852": ["rai3"],
    "853": ["rai4"],
    "854": ["italia1"],
    "855": ["la7"],
    "856": ["la7d"],
    "857": ["20", "20mediaset", "mediaset20"],
    "858": ["raipremium"],
    "859": ["skycinemacollection", "skycinemauno"],
    "860": ["skycinemauno"],
    "861": ["skycinemaaction", "skycinemauno"],
    "862": ["skycinemacomedy", "skycinemauno"],
    "863": ["skycinemauno24", "skycinemauno"],
    "864": ["skycinemaromance", "skycinemauno"],
    "865": ["skycinemafamily", "skycinemauno"],
    "867": ["skycinemadrama", "skycinemauno"],
    "868": ["skycinemasuspense", "skycinemauno"],
    "869": ["skysport24", "skysportuno"],
    "870": ["skysportcalcio", "skysportuno"],
    "871": ["skysportcalcio", "skycalcio1", "skysport251"],
    "872": ["skysportcalcio", "skycalcio2", "skysport252"],
    "873": ["skysportcalcio", "skycalcio3", "skysport253"],
    "874": ["skysportcalcio", "skycalcio4", "skysport254"],
    "875": ["skysportbasket", "skysportnba", "skysportuno"],
    "877": ["zonadazn", "dazn1", "dazn"],
    "878": ["eurosport1"],
    "879": ["eurosport2"],
    "880": ["skyserie", "skyuno"],
    "881": ["skyuno"],
    "882": ["raisport", "raisportpiuhd"],
    "362": ["skyatlantic", "skyuno"],
    "460": ["skysportmax", "skysportuno"],
    "461": ["skysportuno"],
    "462": ["skysportarena", "skysportuno"],
    "574": ["skysportgolf", "skysportsgolf", "skysportuno"],
    "575": ["skysportmotogp", "skysportuno"],
    "576": ["skysporttennis", "skysportuno"],
    "577": ["skysportf1", "skysportuno"],
}

ALIASES = {
    "20mediaset": ["20", "mediaset20", "20mediaset"],
    "mediaset20": ["20", "20mediaset", "mediaset20"],
    "27twentyseven": ["twentyseven", "27twentyseven", "27"],
    "twentyseven": ["twentyseven", "27twentyseven", "27"],
    "zonadazn": ["zonadazn", "dazn1", "dazn"],
    "daznzona": ["zonadazn", "dazn1", "dazn"],
    "daznit": ["dazn1", "dazn", "zonadazn"],
    "rai1": ["rai1"],
    "rai2": ["rai2"],
    "rai3": ["rai3"],
    "rai4": ["rai4"],
    "rai5": ["rai5"],
    "rainews24": ["rainews24"],
    "raisport": ["raisport", "raisportpiuhd"],
    "raisport1": ["raisport"],
    "raimovie": ["raimovie"],
    "raipremium": ["raipremium"],
    "raiitalia": ["raiitalia"],
    "raiscuola": ["raiscuola"],
    "raistoria": ["raistoria"],
    "raigulp": ["raigulp"],
    "raiyoyo": ["raiyoyo"],
    "canale5": ["canale5"],
    "italia1": ["italia1"],
    "italia2": ["italia2", "italia2tv"],
    "mediasetitalia2": ["italia2", "italia2tv"],
    "mediasetiris": ["iris"],
    "rete4": ["rete4"],
    "tgcom24": ["tgcom24"],
    "mediasetextra": ["mediasetextra"],
    "cine34": ["cine34"],
    "cine34mediaset": ["cine34"],
    "la7": ["la7"],
    "la7d": ["la7d"],
    "la7cinema": ["la7cinema", "la7d"],
    "la5": ["la5"],
    "tv8": ["tv8"],
    "nove": ["nove"],
    "discoverynove": ["nove"],
    "cielo": ["cielo"],
    "tv2000": ["tv2000"],
    "dmax": ["dmax"],
    "discoverydmax": ["dmax"],
    "realtime": ["realtime"],
    "giallo": ["giallo"],
    "discoverygiallo": ["giallo"],
    "focus": ["focus"],
    "discoveryfocus": ["focus"],
    "motortrend": ["motortrend"],
    "discoverymotortrend": ["motortrend"],
    "topcrime": ["topcrime"],
    "boing": ["boing"],
    "boingplus": ["boingplus", "boing"],
    "cartoonito": ["cartoonito"],
    "k2": ["k2"],
    "discoveryk2": ["k2"],
    "frisbee": ["frisbee"],
    "rsila1": ["rsila1"],
    "rsila2": ["rsila2"],
    "skysportuno": ["skysportuno"],
    "skysportunoit": ["skysportuno"],
    "skysportcalcio": ["skysportcalcio"],
    "skysportcalcioit": ["skysportcalcio"],
    "skysportseriea": ["skysportseriea", "skysportcalcio"],
    "skysportsgolf": ["skysportgolf", "skysportsgolf", "skysportuno"],
    "skysportgolf": ["skysportgolf", "skysportsgolf", "skysportuno"],
    "skysportnba": ["skysportnba", "skysportbasket", "skysportuno"],
    "skysportbasket": ["skysportbasket", "skysportnba", "skysportuno"],
    "skysportsarena": ["skysportarena", "skysportuno"],
    "skysportarena": ["skysportarena", "skysportuno"],
    "skysportfootball": ["skysportfootball", "skysportcalcio", "skysportuno"],
    "skysportlegend": ["skysportlegend", "skysportuno"],
    "skysportmotogp": ["skysportmotogp", "skysportuno"],
    "skysportf1": ["skysportf1", "skysportuno"],
    "skysporttennis": ["skysporttennis", "skysportuno"],
    "skysupertennis": ["supertennis"],
    "skysportmax": ["skysportmax", "skysportuno"],
    "skysport24": ["skysport24", "skysportuno"],
    "skytg24": ["skytg24"],
    "skycinemadue": ["skycinemadue", "skycinema2", "skycinemauno"],
    "skycinemauno24": ["skycinemauno24", "skycinemauno"],
    "skycinemastories": ["skycinemastories", "skycinemauno"],
    "skyinvestigation": ["skyinvestigation", "skycrime", "skyuno"],
    "skyprimafilapremiere01": ["skyprimafila1", "skyprimafila"],
    "skyprimafilapremiere02": ["skyprimafila2", "skyprimafila"],
    "skycalcio1": ["skysportcalcio", "skycalcio1", "skysport251"],
    "skycalcio2": ["skysportcalcio", "skycalcio2", "skysport252"],
    "skycalcio3": ["skysportcalcio", "skycalcio3", "skysport253"],
    "skycalcio4": ["skysportcalcio", "skycalcio4", "skysport254"],
    "sportsolocalcio": ["sportitaliasolocalcio", "sportitalia"],
    "solocalcio": ["sportitaliasolocalcio", "sportitalia"],
    "sportitaliaplus": ["sportitalia"],
    "eurosport4timvision": ["eurosport1", "eurosport"],
    "eurosport6timvision": ["eurosport2", "eurosport"],
    "supertennis": ["supertennis"],
    "milantv": ["milantv"],
    "intertv": ["intertv"],
    "bikechannel": ["bikechannel"],
    "euronews": ["euronews"],
    "rtl1025": ["rtl1025", "rtl1025tv"],
    "m2o": ["m2otv", "m2o"],
    "7gold": ["7gold", "settegold"],
    "padrepiotv": ["padrepiotv"],
    "reteveneta": ["reteveneta"],
    "tvavicenza": ["tvavicenza", "tva"],
    "telemia": ["telemia"],
    "canaletelechiara": ["telechiara"],
    "uniresat": ["uniresat", "equitv"],
    "telepacetrento": ["telepace", "telepacetrento"],
    "belllamonellatv": ["belllamonellatv", "bellamonellatv", "radiobelllaemonella", "radiobellaemonella"],
    "bellaradiotv": ["bellaradiotv", "radiobella"],
    "natgeo": ["nationalgeographic", "natgeo"],
    "crimeinv": ["crimeinvestigation", "skycrime", "crimeinv"],
    "bbctopgear": ["bbctopgear", "topgear"],
    "bbcseries": ["bbcseries", "bbcfirst", "bbcbrit"],
    "alice": ["alice", "almatv"],
    "caccia": ["caccia", "cacciaepesca", "skycaccia"],
    "pesca": ["pesca", "cacciaepesca", "skypesca"],
    "bloombergtvemeaevent": ["bloombergtv", "bloomberg", "bloombergtveurope"],
    "supersixlombardia": ["supersixlombardia", "supersix"],
    "vcoazzurratv": ["vcoazzurratv", "vcoazzurra"],
    "tvmoda": ["tvmoda", "classmoda"],
    "msmotor": ["msmotor", "msmotortv"],
    "uninettuno": ["uninettuno", "uninettunouniversitytv"],
    "rmc101": ["rmc101", "rmctv", "radio101"],
}


def is_wiki(u: str) -> bool:
    ul = (u or "").lower()
    return "wikimedia.org" in ul or "wikipedia.org" in ul


def extract_channel_label(title: str) -> str:
    m = re.search(r"\(([^()]+)\)(?:\s*\[[^\]]+\])*\s*$", title)
    if m and any(k in title.lower() for k in (" vs", " - ", "serie ", "nba", "coppa", "league")):
        inner = re.sub(r"\s*-\s*id\s*\d+.*$", "", m.group(1), flags=re.I)
        if not re.fullmatch(r"\d+", inner.strip()):
            return inner.strip()
    return title


def norm(s: str) -> str:
    s = extract_channel_label(s)
    s = re.sub(r"^\[id\s*\d+\]\s*", "", s, flags=re.I)
    s = re.sub(r"\bid\s*[:=-]?\s*\d+\b", "", s, flags=re.I)
    s = re.sub(r"^24/7\s+", "", s, flags=re.I)
    s = re.sub(r"\[.*?\]|\(.*?\)", " ", s.lower())
    s = re.sub(r"\s*-\s*v\d+\s*$", "", s)
    s = re.sub(r"^(it|ita|italy|uk|us|usa|es|de|fr)\s*[:|-]\s*", "", s)
    s = re.sub(r"\b(hd\+|hd|fhd|uhd|4k|sd|hq|1080p|720p|it|ita|italy|backup|live|vip|ch)\b", " ", s)
    s = re.sub(r"\bitalia\b(?!\s*\d)", " ", s)
    return re.sub(r"[^a-z0-9]", "", s)


def main():
    db = {}

    def add_db(k: str, url: str, prio: int):
        if not k or not url.startswith("http"):
            return
        lst = db.setdefault(k, [])
        if not any(u == url for _, u in lst):
            lst.append((prio, url))

    # 1. Scarica archivio ZIP tv-logos (branch master con fallback su main)
    tv_logos_count = 0
    for branch in ("master", "main"):
        try:
            z_resp = requests.get(
                f"https://codeload.github.com/tv-logos/tv-logos/zip/refs/heads/{branch}",
                headers=HDR_DEFAULT,
                timeout=30,
            )
            if z_resp.status_code != 200:
                continue
            prefix = f"tv-logos-{branch}/"
            with zipfile.ZipFile(io.BytesIO(z_resp.content)) as zf:
                for name in zf.namelist():
                    if name.startswith(prefix + "countries/") and name.endswith(".png"):
                        rel = name[len(prefix):]
                        stem = re.sub(
                            r"(-it|-italy|-uk|-us|-ch|-es|-de|-fr|-hd|-fhd)?\.png$",
                            "",
                            rel.rsplit("/", 1)[-1],
                            flags=re.I,
                        )
                        prio = 0 if rel.startswith("countries/italy/") else 1
                        add_db(
                            norm(stem),
                            f"https://raw.githubusercontent.com/tv-logos/tv-logos/{branch}/{rel}",
                            prio,
                        )
                        tv_logos_count += 1
            if tv_logos_count > 0:
                break
        except Exception as e:
            print(f"Avviso tv-logos ZIP ({branch}):", e)

    # 2. Scarica database iptv-org
    try:
        ch_txt = requests.get(
            "https://raw.githubusercontent.com/iptv-org/database/master/data/channels.csv",
            headers=HDR_DEFAULT,
            timeout=20,
        ).text
        lg_txt = requests.get(
            "https://raw.githubusercontent.com/iptv-org/database/master/data/logos.csv",
            headers=HDR_DEFAULT,
            timeout=20,
        ).text
        names_map = {}
        for r in csv.DictReader(io.StringIO(ch_txt)):
            ns = [r.get("name", "")] + (r.get("alt_names") or "").split(";")
            names_map[r["id"]] = (r.get("country") == "IT", [x for x in ns if x.strip()])
        for r in csv.DictReader(io.StringIO(lg_txt)):
            cid, u = r.get("channel", ""), r.get("url", "").strip()
            if cid in names_map and u.startswith("http"):
                is_it, ns = names_map[cid]
                if is_wiki(u) and not is_it:
                    continue
                prio = 4 if is_wiki(u) else (2 if is_it else 3)
                for x in ns:
                    add_db(norm(x), u, prio)
    except Exception as e:
        print("Avviso iptv-org:", e)

    for k in db:
        db[k].sort(key=lambda x: x[0])

    keys = list(db.keys())
    print(f"Database loghi caricato: {len(keys)} voci (tv-logos PNG: {tv_logos_count})")

    def get_candidate_urls(title: str, stream_url: str = "", existing_logo: str = "") -> list:
        urls = []

        def push_key(cand_key: str):
            if cand_key in db:
                for _, u in db[cand_key]:
                    if u not in urls:
                        urls.append(u)
            else:
                for m in difflib.get_close_matches(cand_key, keys, n=2, cutoff=0.88):
                    for _, u in db[m]:
                        if u not in urls:
                            urls.append(u)

        if existing_logo and not is_wiki(existing_logo):
            urls.append(existing_logo)

        for src in (title, stream_url):
            m_id = re.search(r"(?:id\s*[:=-]?\s*|stream[-_/])(\d{2,4})\b", src, flags=re.I)
            if m_id and m_id.group(1) in DLHD_ID_MAP:
                for ck in DLHD_ID_MAP[m_id.group(1)]:
                    push_key(ck)

        k = norm(title)
        if k:
            cands = ALIASES.get(k, [k])
            if k not in cands:
                cands = [k] + cands
            for ck in cands:
                push_key(ck)

        if existing_logo and existing_logo not in urls:
            urls.append(existing_logo)
        return urls

    url_alive = {}

    def check_url(u: str) -> tuple:
        r = None
        hdr = HDR_WIKI if is_wiki(u) else HDR_DEFAULT
        try:
            r = requests.get(u, headers=hdr, timeout=7, stream=True, allow_redirects=True)
            ctype = r.headers.get("Content-Type", "").lower()
            ok = (200 <= r.status_code < 400) and ("image/" in ctype or "octet-stream" in ctype)
            return (u, ok)
        except Exception:
            return (u, False)
        finally:
            if r is not None:
                try:
                    r.close()
                except Exception:
                    pass

    files_data = {}
    all_entries = []
    for fn in sorted(glob.glob("*.m3u")):
        if fn.lower() == "lista.m3u":
            continue
        with open(fn, encoding="utf-8", errors="ignore") as f:
            lines = f.read().splitlines()
        files_data[fn] = lines
        if fn.lower() in TARGET_FILES:
            for idx, line in enumerate(lines):
                if line.startswith("#EXTINF:") and "," in line:
                    meta, title = line.rsplit(",", 1)
                    next_url = lines[idx + 1].strip() if idx + 1 < len(lines) else ""
                    m_lg = re.search(r'tvg-logo="(https?://[^"]+)"', meta)
                    existing = m_lg.group(1) if m_lg else ""
                    cands = get_candidate_urls(title, next_url, existing)
                    all_entries.append((fn, idx, existing, cands))

    for _round in range(4):
        to_check = set()
        for _, _, _, cands in all_entries:
            for u in cands:
                if u not in url_alive:
                    to_check.add(u)
                    break
                if url_alive[u]:
                    break
        if not to_check:
            break
        with ThreadPoolExecutor(max_workers=12) as ex:
            for u, ok in ex.map(check_url, to_check):
                url_alive[u] = ok

    broken_replaced = []
    entry_resolved = {}
    for fn, idx, existing, cands in all_entries:
        chosen = ""
        for u in cands:
            if url_alive.get(u):
                chosen = u
                break
        if existing and existing != chosen:
            broken_replaced.append(f"[{fn}] VECCHIO: {existing} -> NUOVO: {chosen or 'NESSUNO'}")
        entry_resolved[(fn, idx)] = chosen

    debug_lines = [
        f"AGGIORNAMENTO LOGHI (SOLO {', '.join(sorted(TARGET_FILES))}): {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')} UTC",
        f"VOCI DATABASE LOGHI: {len(keys)} (tv-logos PNG: {tv_logos_count}) | URL VERIFICATI: {len(url_alive)} (validi: {sum(1 for v in url_alive.values() if v)}, rotti: {sum(1 for v in url_alive.values() if not v)})",
        "",
        "=== RIEPILOGO PER FILE ===",
    ]
    missing_details = []
    merged = ["#EXTM3U"]

    for fn, lines in files_data.items():
        if fn.lower() in TARGET_FILES:
            updated, added, total_ch, with_logo = [], 0, 0, 0
            for idx, line in enumerate(lines):
                if line.startswith("#EXTINF:") and "," in line:
                    total_ch += 1
                    meta, title = line.rsplit(",", 1)
                    next_url = lines[idx + 1].strip() if idx + 1 < len(lines) else ""
                    chosen = entry_resolved.get((fn, idx), "")
                    m_lg = re.search(r'tvg-logo="(https?://[^"]+)"', meta)
                    old_lg = m_lg.group(1) if m_lg else ""

                    if chosen:
                        if 'tvg-logo="' in meta:
                            meta = re.sub(r'tvg-logo="[^"]*"', f'tvg-logo="{chosen}"', meta)
                        else:
                            meta = f'{meta} tvg-logo="{chosen}"'
                        line = f"{meta},{title}"
                        if chosen != old_lg:
                            added += 1
                    elif old_lg:
                        meta = re.sub(r'\s*tvg-logo="[^"]*"', "", meta)
                        line = f"{meta},{title}"

                    if re.search(r'tvg-logo="https?://[^"]+"', line):
                        with_logo += 1
                    else:
                        missing_details.append(f"[{fn}] {title} | key='{norm(title)}' | {next_url}")
                updated.append(line)
                s = line.strip()
                if s and not s.startswith("#EXTM3U"):
                    merged.append(s)
            with open(fn, "w", encoding="utf-8") as f:
                f.write(chr(10).join(updated) + chr(10))
            summary = f"{fn}: {with_logo}/{total_ch} canali con logo (+{added} aggiornati, {total_ch - with_logo} mancanti)"
            print(summary)
            debug_lines.append(summary)
        else:
            for line in lines:
                s = line.strip()
                if s and not s.startswith("#EXTM3U"):
                    merged.append(s)

    debug_lines.append("")
    debug_lines.append(f"=== LOGHI SOSTITUITI/RIMOSSI ({len(broken_replaced)}) ===")
    debug_lines.extend(broken_replaced if broken_replaced else ["Nessun logo sostituito!"])
    debug_lines.append("")
    debug_lines.append(f"=== CANALI ANCORA SENZA LOGO ({len(missing_details)}) ===")
    debug_lines.extend(missing_details if missing_details else ["Nessun canale senza logo!"])

    with open("debug_loghi.txt", "w", encoding="utf-8") as f:
        f.write(chr(10).join(debug_lines) + chr(10))

    with open("Lista.m3u", "w", encoding="utf-8") as f:
        f.write(chr(10).join(merged) + chr(10))


if __name__ == "__main__":
    main()
