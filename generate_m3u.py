import json
import re
import traceback
from urllib.parse import unquote
from playwright.sync_api import sync_playwright

TARGET_URL = "https://geil.to/#/channels"
OUTPUT_FILE = "italia.m3u"
DEBUG_FILE = "debug.txt"


def clean_attr(value) -> str:
    if not value:
        return ""
    return str(value).replace('"', "").replace("\n", " ").replace("\r", "").strip()


def is_italian_channels_endpoint(url: str) -> bool:
    decoded = unquote(url).lower()
    if "channels.json" not in decoded:
        return False
    return "filter[group]=italy" in decoded or "group=italy" in decoded


def is_italian_group(group_value) -> bool:
    if not group_value:
        return True
    g = str(group_value).strip().lower()
    return g in ("italy", "italia", "it", "ita") or "italy" in g or "italia" in g


def extract_streams_from_item(obj: dict) -> list:
    """Estrae uno o più URL di streaming da un oggetto canale (singolo o lista di sorgenti)."""
    urls = []

    for key in ("url", "stream", "stream_url", "link", "m3u8", "hls", "src", "source", "play_url", "file"):
        val = obj.get(key)
        if isinstance(val, str) and val.startswith("http"):
            urls.append(val.strip())

    for key in ("streams", "sources", "links", "urls", "servers", "episodes", "channels_list"):
        val = obj.get(key)
        if isinstance(val, list):
            for entry in val:
                if isinstance(entry, str) and entry.startswith("http"):
                    urls.append(entry.strip())
                elif isinstance(entry, dict):
                    for sub_key in ("url", "stream", "stream_url", "link", "m3u8", "hls", "src", "source", "file"):
                        sub_val = entry.get(sub_key)
                        if isinstance(sub_val, str) and sub_val.startswith("http"):
                            urls.append(sub_val.strip())
                            break

    return urls


def extract_from_json_obj(obj, results):
    """Scansiona ricorsivamente il JSON filtrato estraendo solo i canali italiani."""
    if isinstance(obj, list):
        for item in obj:
            extract_from_json_obj(item, results)
    elif isinstance(obj, dict):
        raw_country = (
            obj.get("country")
            or obj.get("code")
            or obj.get("country_code")
            or obj.get("group")
            or obj.get("group_title")
            or obj.get("category")
            or obj.get("language")
        )

        if raw_country and not is_italian_group(raw_country):
            return

        name = (
            obj.get("name")
            or obj.get("title")
            or obj.get("channel")
            or obj.get("channel_name")
            or obj.get("tvg_name")
            or obj.get("label")
        )
        logo = (
            obj.get("logo")
            or obj.get("poster")
            or obj.get("image")
            or obj.get("icon")
            or obj.get("tvg_logo")
            or ""
        )

        if isinstance(name, str) and name.strip():
            stream_urls = extract_streams_from_item(obj)
            for idx, s_url in enumerate(stream_urls, start=1):
                display_name = name.strip() if len(stream_urls) == 1 else f"{name.strip()} [Link {idx}]"
                results.append({
                    "name": display_name,
                    "url": s_url,
                    "group": "Italy",
                    "logo": logo.strip() if isinstance(logo, str) else "",
                })

        for val in obj.values():
            if isinstance(val, (dict, list)):
                extract_from_json_obj(val, results)


def main():
    captured_channels = []
    network_log = []
    json_samples = []
    errors_log = []
    page_title = "N/A"
    body_preview = "N/A"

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
            context = browser.new_context(
                locale="it-IT",
                user_agent=(
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
                    " (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
                ),
                viewport={"width": 1280, "height": 900},
            )
            page = context.new_page()

            def handle_response(response):
                url = response.url
                if any(url.lower().endswith(ext) for ext in (".png", ".jpg", ".jpeg", ".svg", ".css", ".woff", ".woff2", ".ico", ".webp")):
                    return
                network_log.append(f"[{response.status}] {url}")
                try:
                    # Accetta SOLO la risposta JSON già filtrata per Italy, ignorando il catalogo globale iniziale
                    if is_italian_channels_endpoint(url):
                        raw_text = response.text()
                        data = json.loads(raw_text)
                        json_samples.append(f"URL: {url}\nDATA: {json.dumps(data)[:1000]}\n")
                        extract_from_json_obj(data, captured_channels)
                except Exception:
                    pass

            page.on("response", handle_response)

            try:
                page.goto(TARGET_URL, wait_until="domcontentloaded", timeout=45000)
                page.wait_for_timeout(4000)

                # Seleziona "Italy" dal menu <select> dei paesi (il secondo dropdown in alto a destra)
                italy_selected = False
                try:
                    selects = page.locator("select")
                    for i in range(selects.count()):
                        sel = selects.nth(i)
                        options_text = sel.inner_text()
                        if "Italy" in options_text:
                            sel.select_option(label="Italy")
                            italy_selected = True
                            page.wait_for_timeout(3000)
                            break
                except Exception as e:
                    errors_log.append(f"Errore selezione <select> Italy: {e}")

                if not italy_selected:
                    errors_log.append("Dropdown <select> con opzione 'Italy' non trovato.")

                # Scorre la lista per caricare eventuali altre pagine di canali italiani
                for _ in range(4):
                    page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
                    page.wait_for_timeout(900)

                # Fallback diretto sull'endpoint filtrato se la UI non ha ancora scatenato la richiesta
                if not captured_channels:
                    raw_it_json = page.evaluate(
                        """async () => {
                            const r = await fetch('/live/catalog/live/channels.json?region=IT&language=it&sort=trending&filter%5Bgroup%5D=Italy');
                            return await r.text();
                        }"""
                    )
                    if raw_it_json:
                        data = json.loads(raw_it_json)
                        extract_from_json_obj(data, captured_channels)

            except Exception as e:
                errors_log.append(f"Errore navigazione: {e}")

            try:
                page_title = page.title()
            except Exception as e:
                errors_log.append(f"Errore page.title(): {e}")

            try:
                body_preview = page.inner_text("body")[:1000].replace("\n", " | ")
            except Exception as e:
                errors_log.append(f"Errore inner_text: {e}")

            browser.close()
    except Exception:
        errors_log.append(traceback.format_exc())

    unique_channels = []
    seen = set()
    for ch in captured_channels:
        key = (ch["name"].lower(), ch["url"])
        if key not in seen:
            seen.add(key)
            unique_channels.append(ch)

    lines = ["#EXTM3U"]
    for ch in unique_channels:
        clean_name = clean_attr(ch["name"]).replace(",", " ")
        logo = clean_attr(ch["logo"])
        lines.append(f'#EXTINF:-1 tvg-name="{clean_name}" tvg-logo="{logo}" group-title="Italy",{clean_name}')
        lines.append(ch["url"])

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")

    with open(DEBUG_FILE, "w", encoding="utf-8") as f:
        f.write(f"TITOLO PAGINA: {page_title}\n")
        f.write(f"CANALI ITALIANI ESTRATTI: {len(unique_channels)}\n")
        f.write(f"ANTEPRIMA TESTO PAGINA: {body_preview}\
