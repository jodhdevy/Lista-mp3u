import json
import os
import re
import traceback
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta
from urllib.parse import parse_qsl, unquote, urlencode, urlsplit, urlunsplit
from zoneinfo import ZoneInfo
import requests
from playwright.sync_api import sync_playwright

TARGET_URL = "https://geil.to/#/channels"
OUTPUT_FILE = "italia.m3u"
DEBUG_FILE = "debug.txt"

SCHEDULE_MIRRORS = [
    "https://thedaddy.li",
    "https://dlhd.pk",
    "https://dlhd.st",
    "https://thedaddy.pk",
]

OPEN_EPG_URLS = [
    "https://www.open-epg.com/files/italy1.xml",
    "https://www.open-epg.com/files/italy2.xml",
    "https://www.open-epg.com/files/italy3.xml",
    "https://www.open-epg.com/files/italy4.xml",
]

ROME_TZ = ZoneInfo("Europe/Rome")
UK_TZ = ZoneInfo("Europe/London")

HTTP_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
        " (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "it-IT,it;q=0.9,en;q=0.8",
}

DEFAULT_LOGOS = {
    "sky sport uno": "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/sky-sport-uno-it.png",
    "sky sport calcio": "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/sky-sport-calcio-it.png",
    "sky sport max": "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/sky-sport-max-it.png",
    "sky sport arena": "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/sky-sport-arena-it.png",
    "sky sport f1": "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/sky-sport-f1-it.png",
    "sky sport motogp": "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/sky-sport-motogp-it.png",
    "sky sport tennis": "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/sky-sport-tennis-it.png",
    "sky sport nba": "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/sky-sport-nba-it.png",
    "sky sport basket": "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/sky-sport-nba-it.png",
    "sky sport golf": "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/sky-sport-golf-it.png",
    "sky sport 24": "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/sky-sport-24-it.png",
    "sky sport action": "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/sky-sport-action-it.png",
    "sky sport football": "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/sky-sport-football-it.png",
    "sky sport": "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/sky-sport-uno-it.png",
    "dazn 1": "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/dazn-1-it.png",
    "dazn": "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/dazn-1-it.png",
    "eurosport 1": "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/eurosport-1-it.png",
    "eurosport 2": "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/eurosport-2-it.png",
    "rai 1": "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/rai-1-it.png",
    "rai 2": "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/rai-2-it.png",
    "rai 3": "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/rai-3-it.png",
    "rai sport": "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/rai-sport-it.png",
    "canale 5": "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/canale-5-it.png",
    "italia 1": "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/italia-1-it.png",
    "italia 2": "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/italia-2-it.png",
    "rete 4": "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/rete-4-it.png",
    "la7": "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/la7-it.png",
    "tv8": "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/tv8-it.png",
    "nove": "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/nove-it.png",
    "20 mediaset": "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/20-mediaset-it.png",
    "cielo": "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/cielo-it.png",
    "supertennis": "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/super-tennis-it.png",
    "sportitalia": "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/sport-italia-it.png",
    "solocalcio": "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/sport-italia-it.png",
}

ITALIAN_DOMESTIC = (
    "rai 1", "rai 2", "rai 3", "rai1", "rai2", "rai3", "rai sport",
    "canale 5", "italia 1", "italia 2", "rete 4", "la7", "la 7", "tv8", "nove",
    "20 mediaset", "cielo", "sportitalia", "solo calcio", "solocalcio", "supertennis",
    "sky sport uno", "sky sport calcio", "sky sport 24", "sky sport f1",
    "sky sport motogp", "sky sport arena", "sky sport max", "sky sport tennis",
    "sky sport basket", "sky sport nba", "sky sport golf", "sky sport mix",
    "sky sport collection", "sky sport action", "sky sport football",
    "sky sport serie a", "sky sport 25", "sky sports 25",
    "dazn it", "dazn 1", "dazn 2", "dazn italia", "zona dazn",
    "prime video it", "amazon prime it", "now sport it", "now tv it",
    "eurosport 1", "eurosport 2", "rsi la 1", "rsi la 2",
)

FOREIGN_MARKERS = {
    "uk", "spain", "es", "de", "germany", "bundesliga", "france", "fr",
    "portugal", "pt", "usa", "us", "canada", "ca", "nl", "dutch",
    "poland", "pl", "turkey", "tr", "brazil", "br", "arabic", "ar",
    "latam", "mx", "argentina", "be", "belgium", "ch", "austria", "at",
    "greece", "gr", "romania", "ro", "bulgaria", "bg", "serbia",
    "croatia", "hungary", "czech", "sweden", "norway", "denmark", "nz",
    "cyprus", "russia",
}

MONTH_MAP = {
    "jan": 1, "january": 1, "feb": 2, "february": 2, "mar": 3, "march": 3,
    "apr": 4, "april": 4, "may": 5, "jun": 6, "june": 6, "jul": 7, "july": 7,
    "aug": 8, "august": 8, "sep": 9, "sept": 9, "september": 9,
    "oct": 10, "october": 10, "nov": 11, "november": 11, "dec": 12, "december": 12,
}


def clean(val) -> str:
    return re.sub(r"\s+", " ", str(val or "")).replace('"', "").replace(",", " ").strip()


def sanitize_event_text(val: str) -> str:
    txt = re.sub(r"\(?\bID\s*:?\s*\d+\)?", "", str(val or ""), flags=re.I)
    txt = re.sub(r"^(?:LIVE\s*[•|\-:]?\s*|[▼▶►▾▸>v]\s+)+", "", txt, flags=re.I)
    txt = re.sub(r"\s*[▼▶►▾▸>v]$", "", txt)
    return clean(txt)


def format_channel_inside_parens(vavoo_name: str) -> str:
    """Converte 'SKY SPORT UNO (7)' in 'SKY SPORT UNO - 7' per evitare parentesi annidate."""
    txt = clean(vavoo_name)
    txt = re.sub(r"\s*\(([^()]+)\)\s*$", r" - \1", txt)
    return txt.replace("(", "").replace(")", "").strip()


def normalize_channel_key(name: str) -> str:
    """Normalizza il nome canale per abbinare palinsesto sportivo, Vavoo e loghi."""
    txt = sanitize_event_text(name).lower()
    txt = re.sub(r"\[[^\]]*\]|\([^\)]*\)", " ", txt)
    txt = re.sub(r"[^a-z0-9]+", " ", txt).strip()
    if not txt:
        return ""

    txt = re.sub(r"\brai\s*uno\b|\brai\s*1\b", "rai 1", txt)
    txt = re.sub(r"\brai\s*due\b|\brai\s*2\b", "rai 2", txt)
    txt = re.sub(r"\brai\s*tre\b|\brai\s*3\b", "rai 3", txt)
    txt = re.sub(r"\bla\s*7\b", "la7", txt)
    txt = re.sub(r"\bcanale\s*5\b", "canale 5", txt)
    txt = re.sub(r"\bitalia\s*1\b", "italia 1", txt)
    txt = re.sub(r"\bitalia\s*2\b", "italia 2", txt)
    txt = re.sub(r"\brete\s*4\b", "rete 4", txt)
    txt = re.sub(r"\btv\s*8\b", "tv8", txt)
    txt = re.sub(r"\bsolo\s+calcio\b", "solocalcio", txt)
    txt = re.sub(r"\bsuper\s+tennis\b", "supertennis", txt)
    txt = re.sub(r"\bsport\s+italia\b", "sportitalia", txt)
    txt = re.sub(r"\bzona\s+dazn\b", "dazn 1", txt)
    txt = re.sub(r"\bsky\s+sports?\b", "sky sport", txt)
    txt = re.sub(r"\bsky\s+(?:sport\s+)?calcio\s*1?\b", "sky sport calcio", txt)
    txt = re.sub(r"\bsky\s+sport\s+1\b", "sky sport uno", txt)
    txt = re.sub(r"\beurosport\s*1\b", "eurosport 1", txt)
    txt = re.sub(r"\beurosport\s*2\b", "eurosport 2", txt)
    txt = re.sub(r"\bamazon\s+prime(?:\s+video)?\b", "prime video", txt)

    drop_tokens = {
        "it", "ita", "italy", "italia", "italian", "italiano",
        "hd", "fhd", "uhd", "4k", "sd", "hevc", "h265", "h264",
        "tv", "channel", "backup", "bk", "raw",
    }
    tokens = [t for t in txt.split() if t not in drop_tokens]
    return " ".join(tokens)


def load_logos_map(errors: list) -> dict:
    """Carica i loghi da mappa interna, playlist locali esistenti (italia.m3u/dlhd.m3u) e Open-EPG Italy."""
    logos = dict(DEFAULT_LOGOS)

    # 1. Recupera eventuali loghi già assegnati nei file .m3u esistenti su disco
    for m3u_path in (OUTPUT_FILE, "dlhd.m3u"):
        if not os.path.exists(m3u_path):
            continue
        try:
            with open(m3u_path, "r", encoding="utf-8") as f:
                for line in f:
                    if not line.startswith("#EXTINF"):
                        continue
                    m_logo = re.search(r'tvg-logo="([^"]+)"', line)
                    if not m_logo or not m_logo.group(1).startswith("http"):
                        continue
                    logo_url = m_logo.group(1).strip()
                    raw_title = line.split(",", 1)[-1].strip()
                    # Ignora righe evento già formattate con orario iniziale
                    if re.match(r"^\d{1,2}:\d{2}\b", raw_title):
                        continue
                    key = normalize_channel_key(raw_title)
                    if key:
                        logos[key] = logo_url
        except Exception as e:
            errors.append(f"Lettura loghi locali ({m3u_path}): {e}")

    # 2. Scarica e integra le icone ufficiali da Open-EPG Italy
    for xml_url in OPEN_EPG_URLS:
        try:
            r = requests.get(xml_url, headers=HTTP_HEADERS, timeout=15)
            if r.status_code != 200 or not r.content:
                continue
            root = ET.fromstring(r.content)
            for ch_el in root.findall(".//channel"):
                icon_el = ch_el.find("icon")
                if icon_el is None:
                    continue
                src = (icon_el.get("src") or "").strip()
                if not src.startswith("http"):
                    continue
                for disp_el in ch_el.findall("display-name"):
                    disp_txt = (disp_el.text or "").strip()
                    key = normalize_channel_key(disp_txt)
                    if key:
                        logos[key] = src
        except Exception:
            pass

    return logos


def find_channel_logo(channel_name: str, logos_map: dict, existing_logo: str = "") -> str:
    if existing_logo and existing_logo.startswith("http"):
        return existing_logo
    key = normalize_channel_key(channel_name)
    if not key:
        return ""
    if key in logos_map:
        return logos_map[key]

    # Rimuove eventuali numeri finali (es. 'sky sport 251' -> 'sky sport')
    key_no_num = re.sub(r"\s+\d+$", "", key).strip()
    if key_no_num and key_no_num in logos_map:
        return logos_map[key_no_num]

    if key.startswith("sky sport 25") and "sky sport calcio" in logos_map:
        return logos_map["sky sport calcio"]
    if key.startswith("dazn") and "dazn 1" in logos_map:
        return logos_map["dazn 1"]
    return ""


def is_italian_channel_name(name: str) -> bool:
    low = name.lower()
    tokens = set(re.split(r"[\s\-_\[\]\(\)|:,/]+", low))
    has_it = bool({"italy", "italia", "italian", "italiano", "it", "ita"} & tokens) or "🇮🇹" in low
    if tokens & FOREIGN_MARKERS and not has_it:
        return False
    if has_it:
        return True
    return any(re.search(r"\b" + re.escape(brand) + r"\b", low) for brand in ITALIAN_DOMESTIC)


def is_generic_stream_label(ch_name: str) -> bool:
    return bool(
        re.match(
            r"^(?:(?:channel|ch|stream|link|hd|sd)\s*#?\d+(?:\s*-\s*channel)?|backup\s*stream(?:\s*\d+)?|event\s*(?:sd|hd)\s*stream(?:\s*\d+)?)$",
            ch_name.strip(),
            re.I,
        )
    )


def parse_schedule_date(date_header: str):
    if not date_header:
        return None
    m_iso = re.search(r"\b(20\d{2})-(\d{1,2})-(\d{1,2})\b", date_header)
    if m_iso:
        try:
            return datetime(int(m_iso.group(1)), int(m_iso.group(2)), int(m_iso.group(3))).date()
        except ValueError:
            return None

    m_txt = re.search(
        r"\b(\d{1,2})(?:st|nd|rd|th)?\s+([A-Za-z]{3,9})\s+(20\d{2})\b",
        date_header,
        re.I,
    )
    if m_txt:
        mon = MONTH_MAP.get(m_txt.group(2).lower())
        if mon:
            try:
                return datetime(int(m_txt.group(3)), mon, int(m_txt.group(1))).date()
            except ValueError:
                return None
    return None


def parse_event_datetime(time_str: str, date_header: str, now_rome: datetime, default_uk: bool = True):
    m = re.search(r"\b(\d{1,2}):(\d{2})\b", str(time_str or ""))
    if not m:
        return None
    hour, minute = int(m.group(1)), int(m.group(2))
    if not (0 <= hour <= 23 and 0 <= minute <= 59):
        return None

    has_it_tz = bool(re.search(r"\b(?:cet|cest|it|rome)\b", f"{time_str} {date_header}", re.I))
    tz = ROME_TZ if (has_it_tz or not default_uk) else UK_TZ

    parsed_date = parse_schedule_date(date_header)
    if parsed_date is not None:
        return datetime(parsed_date.year, parsed_date.month, parsed_date.day, hour, minute, tzinfo=tz).astimezone(ROME_TZ)

    now_in_tz = now_rome.astimezone(tz)
    return now_in_tz.replace(hour=hour, minute=minute, second=0, microsecond=0).astimezone(ROME_TZ)


def is_today_event(dt_rome: datetime, now_rome: datetime) -> bool:
    if dt_rome is None:
        return True
    today = now_rome.date()
    if dt_rome.date() == today:
        return True
    if dt_rome.date() == (today + timedelta(days=1)) and dt_rome.hour < 3:
        return True
    if now_rome.hour < 3 and dt_rome.date() == (today - timedelta(days=1)) and dt_rome.hour >= 21:
        return True
    return False


def walk_schedule_json(obj, out_events: list, now_rome: datetime, date_ctx: str = ""):
    if isinstance(obj, list):
        for item in obj:
            walk_schedule_json(item, out_events, now_rome, date_ctx)
    elif isinstance(obj, dict):
        ch_lists = []
        for key in ("channels", "channels2", "streams", "links", "servers", "sources", "items"):
            val = obj.get(key)
            if isinstance(val, list):
                ch_lists.extend(val)
            elif isinstance(val, dict):
                ch_lists.extend(val.values())

        event_title = (
            obj.get("event")
            or obj.get("match")
            or obj.get("title")
            or obj.get("name")
            or obj.get("game")
            or obj.get("fixture")
            or obj.get("event_name")
            or obj.get("match_name")
        )
        event_time = str(obj.get("time") or obj.get("start_time") or obj.get("kickoff") or "").strip()
        local_date = str(obj.get("date") or obj.get("day") or date_ctx or "").strip()

        if isinstance(event_title, str) and ch_lists:
            dt_rome = parse_event_datetime(event_time or event_title, local_date, now_rome, default_uk=True)
            if is_today_event(dt_rome, now_rome):
                clean_ev = re.sub(r"^\d{1,2}:\d{2}\s*", "", sanitize_event_text(event_title)).strip()
                hhmm = dt_rome.strftime("%H:%M") if dt_rome else ""
                for ch in ch_lists:
                    if not isinstance(ch, dict):
                        continue
                    c_name = sanitize_event_text(ch.get("channel_name") or ch.get("name") or ch.get("title") or "")
                    if c_name and not is_generic_stream_label(c_name) and is_italian_channel_name(c_name):
                        out_events.append({
                            "time": hhmm,
                            "dt": dt_rome,
                            "title": clean_ev,
                            "channel": c_name,
                        })

        for k, v in obj.items():
            if isinstance(v, (dict, list)):
                next_date = k if isinstance(k, str) and ("schedule" in k.lower() or re.search(r"20\d{2}", k)) else local_date
                walk_schedule_json(v, out_events, now_rome, next_date)


def fetch_today_sports_events(now_rome: datetime, schedule_logs: list, browser=None) -> list:
    events = []
    if browser is None:
        return events

    for mirror in SCHEDULE_MIRRORS:
        mirror_events = []
        try:
            sp_page = browser.new_page(locale="it-IT", viewport={"width": 1280, "height": 900})

            def on_sched_resp(resp):
                u = resp.url.lower()
                if not any(d in u for d in ("thedaddy", "dlhd", "dlstreams", "dlive")):
                    return
                if any(u.endswith(e) for e in (".css", ".png", ".jpg", ".svg", ".woff2", ".ico", ".js")):
                    return
                try:
                    raw_txt = resp.text().strip()
                    if raw_txt.startswith(("{", "[")):
                        walk_schedule_json(json.loads(raw_txt), mirror_events, now_rome)
                except Exception:
                    pass

            sp_page.on("response", on_sched_resp)
            resp = sp_page.goto(mirror + "/", wait_until="domcontentloaded", timeout=25000)
            status = resp.status if resp else 0
            if not resp or status >= 400:
                schedule_logs.append(f"[MIRROR] {mirror} -> HTTP {status}")
                sp_page.close()
                continue

            sp_page.wait_for_timeout(4500)

            sched_txt = sp_page.evaluate(
                f"async () => {{ try {{ const r = await fetch('{mirror}/schedule/schedule-generated.json'); return r.ok ? await r.text() : ''; }} catch (e) {{ return ''; }} }}"
            )
            if sched_txt.strip().startswith(("{", "[")):
                walk_schedule_json(json.loads(sched_txt), mirror_events, now_rome)

            json_count = len(mirror_events)

            dom_items = sp_page.evaluate(r"""() => {
                const out = [];
                const timeRe = /\b\d{1,2}:\d{2}\b/;
                const pureTimeRe = /^\d{1,2}:\d{2}$/;
                const catRe = /^(?:all\s+.*events|soccer|football|basketball|tennis|cricket|motorsport|baseball|hockey|boxing|mma|rugby|golf|schedule|24\/7)$/i;

                function hasStreamUrl(el) {
                    if (!el) return false;
                    const selfHref = (el.getAttribute && el.getAttribute('href')) || '';
                    if (/stream-\d+\.php|watch\.php|\/(?:stream|watch|cast|plus|player)\/\d+/i.test(selfHref)) {
                        return true;
                    }
                    return Boolean(el.querySelector && el.querySelector('a[href*="stream-"], a[href*="watch.php"], a[href*="/stream/"], a[href*="/watch/"], a[href*="/cast/"], a[href*="/plus/"]'));
                }

                function extractHeader(el, targetEl) {
                    if (!el || el === targetEl || el.contains(targetEl) || hasStreamUrl(el)) return '';
                    const txt = (el.textContent || '').trim().replace(/\s+/g, ' ');
                    if (!txt || txt.length > 220 || catRe.test(txt)) return '';
                    if (txt.length >= 8 && timeRe.test(txt)) return txt;
                    if (txt.length >= 6 && !pureTimeRe.test(txt)) {
                        const prevSib = el.previousElementSibling;
                        if (prevSib && !hasStreamUrl(prevSib)) {
                            const prevTxt = (prevSib.textContent || '').trim().replace(/\s+/g, ' ');
                            if (pureTimeRe.test(prevTxt)) return `${prevTxt} ${txt}`;
                        }
                        const nextSib = el.nextElementSibling;
                        if (nextSib && !hasStreamUrl(nextSib)) {
                            const nextTxt = (nextSib.textContent || '').trim().replace(/\s+/g, ' ');
                            if (pureTimeRe.test(nextTxt)) return `${nextTxt} ${txt}`;
                        }
                    }
                    return '';
                }

                function findEventTitle(el) {
                    const directAttr = el.getAttribute('data-event') || el.getAttribute('data-match') || el.getAttribute('data-title');
                    if (directAttr && directAttr.trim().length >= 6) return directAttr.trim();
                    const wrap = el.closest('[data-event], [data-match], [data-title]');
                    if (wrap && wrap !== el) {
                        const wAttr = wrap.getAttribute('data-event') || wrap.getAttribute('data-match') || wrap.getAttribute('data-title');
                        if (wAttr && wAttr.trim().length >= 6) return wAttr.trim();
                    }
                    let node = el;
                    for (let i = 0; i < 8 && node; i++) {
                        let prev = node.previousElementSibling;
                        let steps = 0;
                        while (prev && steps < 5) {
                            const h = extractHeader(prev, el);
                            if (h) return h;
                            prev = prev.previousElementSibling;
                            steps++;
                        }
                        const firstChild = node.firstElementChild;
                        const hFirst = extractHeader(firstChild, el);
                        if (hFirst) return hFirst;
                        node = node.parentElement;
                    }
                    return '';
                }

                document.querySelectorAll('a[href], [onclick], [data-id], [data-channel], [data-stream]').forEach(el => {
                    if (el.closest('nav, header, footer')) return;
                    const text = (el.textContent || el.getAttribute('title') || '').trim().replace(/\s+/g, ' ');
                    if (!text || text.length < 2) return;
                    const evTitle = findEventTitle(el);
                    if (evTitle) {
                        out.push({ channel: text, eventTitle: evTitle });
                    }
                });
                return out;
            }""")

            dom_count = 0
            for item in dom_items:
                c_name = sanitize_event_text(item["channel"])
                ev_raw = sanitize_event_text(item["eventTitle"])
                if not c_name or is_generic_stream_label(c_name) or not is_italian_channel_name(c_name):
                    continue
                dt_rome = parse_event_datetime(ev_raw, "", now_rome, default_uk=True)
                if not is_today_event(dt_rome, now_rome):
                    continue
                clean_ev = re.sub(r"^\d{1,2}:\d{2}\s*", "", ev_raw).strip()
                hhmm = dt_rome.strftime("%H:%M") if dt_rome else ""
                if clean_ev and clean_ev.lower() != c_name.lower():
                    mirror_events.append({
                        "time": hhmm,
                        "dt": dt_rome,
                        "title": clean_ev,
                        "channel": c_name,
                    })
                    dom_count += 1

            sp_page.close()
            schedule_logs.append(f"[MIRROR] {mirror} -> HTTP {status} (JSON={json_count}, DOM={dom_count})")
            if mirror_events:
                events.extend(mirror_events)
                break
        except Exception as e:
            schedule_logs.append(f"[MIRROR] {mirror} -> ERRORE: {e}")

    return events


def build_vavoo_lookup(vavoo_channels: list) -> dict:
    lookup = {}
    for ch in vavoo_channels:
        key = normalize_channel_key(ch["name"])
        if key:
            lookup.setdefault(key, []).append(ch)
    return lookup


def match_vavoo_channels(tv_channel: str, vavoo_lookup: dict) -> list:
    key = normalize_channel_key(tv_channel)
    if not key:
        return []
    if key in vavoo_lookup:
        return vavoo_lookup[key][:3]

    if re.match(r"^sky sport 25\d$", key):
        for fb in ("sky sport calcio", "sky sport uno"):
            if fb in vavoo_lookup:
                return vavoo_lookup[fb][:3]

    if key.startswith("dazn"):
        for k, entries in vavoo_lookup.items():
            if k.startswith("dazn"):
                return entries[:3]

    if key == "sky sport" and "sky sport uno" in vavoo_lookup:
        return vavoo_lookup["sky sport uno"][:3]

    return []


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
    now_rome = datetime.now(ROME_TZ)
    unique = []
    seen_urls = set()
    seen_stream_ids = set()
    seen_name_urls = set()

    raw_count = 0
    duplicates_log = []
    logs, schedule_logs, errors = [], [], []
    captured_urls = []
    processed_urls = set()
    fetched_cursors = set()
    pending_cursors = []

    api_total = None
    no_more_data = False
    today_events = []

    logos_map = load_logos_map(errors)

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
            resolved_logo = find_channel_logo(n, logos_map, clean(ch["logo"]))
            unique.append({"name": n, "url": u, "logo": resolved_logo})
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
            browser = p.chromium.launch(
                headless=True,
                args=[
                    "--no-sandbox",
                    "--disable-dev-shm-usage",
                    "--disable-blink-features=AutomationControlled",
                ],
            )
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

            today_events = fetch_today_sports_events(now_rome, schedule_logs, browser=browser)
            browser.close()
    except Exception:
        errors.append(traceback.format_exc())

    vavoo_lookup = build_vavoo_lookup(unique)
    live_sport_entries = []
    seen_live_keys = set()

    for ev in today_events:
        matched_channels = match_vavoo_channels(ev["channel"], vavoo_lookup)
        if not matched_channels:
            continue

        time_prefix = f"{ev['time']} " if ev["time"] else ""
        for vch in matched_channels:
            ch_disp = format_channel_inside_parens(vch["name"])
            label = clean(f"{time_prefix}{ev['title']} ({ch_disp})")
            dedup = (label.lower(), vch["url"].lower())
            if dedup in seen_live_keys:
                continue
            seen_live_keys.add(dedup)

            logo_url = find_channel_logo(vch["name"], logos_map, vch["logo"])

            dt = ev.get("dt")
            if dt is not None:
                sort_hour = dt.hour + 24 if dt.hour < 3 else dt.hour
                sort_key = (sort_hour, dt.minute, label.lower())
            else:
                sort_key = (99, 99, label.lower())

            live_sport_entries.append({
                "sort_key": sort_key,
                "name": label,
                "logo": logo_url,
                "url": vch["url"],
            })

    live_sport_entries.sort(key=lambda x: x["sort_key"])

    nl = chr(10)
    m3u = ["#EXTM3U"]

    for item in live_sport_entries:
        n, lg = item["name"], item["logo"]
        m3u.append(f'#EXTINF:-1 tvg-name="{n}" tvg-logo="{lg}" group-title="Eventi Live Vavoo",{n}')
        m3u.append(item["url"])

    for ch in unique:
        n, lg = ch["name"], ch["logo"]
        m3u.append(f'#EXTINF:-1 tvg-name="{n}" tvg-logo="{lg}" group-title="Italy",{n}')
        m3u.append(ch["url"])

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        f.write(nl.join(m3u) + nl)

    logos_assigned_live = sum(1 for e in live_sport_entries if e["logo"])
    dbg = [
        f"ORA SCANSIONE (IT): {now_rome.strftime('%Y-%m-%d %H:%M')}",
        f"CANALI ITALIANI UNICI ESTRATTI: {len(unique)} | LOGHI IN DIZIONARIO: {len(logos_map)}",
        f"TOTALE GREZZO LETTO: {raw_count} | DOPPIONI RIMOSSI: {raw_count - len(unique)}",
        f"EVENTI SPORTIVI RILEVATI OGGI: {len(today_events)} | ABBINATI A VAVOO: {len(live_sport_entries)} (con logo: {logos_assigned_live})",
    ]
    if api_total is not None:
        dbg.append(f"TOTALE DICHIARATO DAL SITO/API: {api_total}")
    dbg += ["--- FONTI PALINSESTO SPORT ---"] + (schedule_logs if schedule_logs else ["Nessun log palinsesto"])
    dbg += ["--- EVENTI LIVE VAVOO (OGGI) ---"]
    if live_sport_entries:
        dbg += [
            f"  - {e['name']} [{'LOGO OK' if e['logo'] else 'NO LOGO'}] -> {e['url']}"
            for e in live_sport_entries
        ]
    else:
        dbg += ["  Nessun evento sportivo abbinato"]
    dbg += ["--- ENDPOINT ---"] + logs
    dbg += ["--- DOPPIONI RIMOSSI (primi 50) ---"] + (duplicates_log if duplicates_log else ["Nessun doppione trovato"])
    if errors:
        dbg += ["--- ERRORI ---"] + errors

    with open(DEBUG_FILE, "w", encoding="utf-8") as f:
        f.write(nl.join(dbg) + nl)


if __name__ == "__main__":
    main()
