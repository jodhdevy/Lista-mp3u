import json
import re
import traceback
from playwright.sync_api import sync_playwright

TARGET_URL = "https://geil.to/#/channels"
OUTPUT_FILE = "italia.m3u"
DEBUG_FILE = "debug.txt"


def clean_attr(value) -> str:
    if not value:
        return ""
    return str(value).replace('"', "").replace("\n", " ").replace("\r", "").strip()


def extract_streams_from_item(obj: dict) -> list:
    """Estrae uno o più URL di streaming da un oggetto canale (singolo o lista di sorgenti)."""
    urls = []

    # 1. Campi singoli
    for key in ("url", "stream", "stream_url", "link", "m3u8", "hls", "src", "source", "play_url", "file"):
        val = obj.get(key)
        if isinstance(val, str) and val.startswith("http"):
            urls.append(val.strip())

    # 2. Liste di sorgenti/stream (es. streams: [...], sources: [...], links: [...])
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
    """Scansiona ricorsivamente qualsiasi JSON cercando canali e relativi flussi."""
    if isinstance(obj, list):
        for item in obj:
            extract_from_json_obj(item, results)
    elif isinstance(obj, dict):
        name = (
            obj.get("name")
            or obj.get("title")
            or obj.get("channel")
            or obj.get("channel_name")
            or obj.get("tvg_name")
            or obj.get("label")
        )
        country = (
            obj.get("country")
            or obj.get("code")
            or obj.get("country_code")
            or obj.get("group")
            or obj.get("group_title")
            or obj.get("category")
            or obj.get("language")
            or "Italy"
        )
        logo = (
            obj.get("logo")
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
                    "group": str(country).strip(),
                    "logo": logo.strip() if isinstance(logo, str) else "",
                })

        for val in obj.values():
            if isinstance(val, (dict, list)):
                extract_from_json_obj(val, results)


def parse_raw_m3u(text: str, results):
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    current_meta = None
    for line in lines:
        if line.startswith("#EXTINF"):
            current_meta = line
        elif line.startswith("http") and current_meta:
            name = current_meta.split(",")[-1].strip() if "," in current_meta else "Canale"
            logo_match = re.search(r'tvg-logo="([^"]*)"', current_meta)
            group_match = re.search(r'group-title="([^"]*)"', current_meta)
            results.append({
                "name": name,
                "url": line,
                "group": group_match.group(1) if group_match else "Italy",
                "logo": logo_match.group(1) if logo_match else "",
            })
            current_meta = None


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
                    if response.request.resource_type in ("fetch", "xhr") or "api" in url.lower() or ".json" in url.lower() or ".m3u" in url.lower():
                        raw_text = response.text()
                        if "#EXTM3U" in raw_text:
                            parse_raw_m3u(raw_text, captured_channels)
                        else:
                            data = json.loads(raw_text)
                            json_samples.append(f"URL: {url}\nDATA: {json.dumps(data)[:1000]}\n")
                            extract_from_json_obj(data, captured_channels)
                except Exception:
                    pass

            page.on("response", handle_response)

            try:
                page.goto(TARGET_URL, wait_until="domcontentloaded", timeout=45000)
                page.wait_for_timeout(5000)

                # Prova a selezionare "Italy" dal menu a tendina se non è già attivo
                try:
                    selects = page.locator("select")
                    for i in range(selects.count()):
                        sel = selects.nth(i)
                        options_text = sel.inner_text()
                        if "Italy" in options_text:
                            sel.select_option(label="Italy")
                            page.wait_for_timeout(3000)
                            break
                    else:
                        # Se è un dropdown custom (non <select>), prova a cliccarlo e scegliere Italy
                        country_btn = page.locator("button, [role='combobox'], div").filter(
                            has_text=re.compile(r"^(All|Germany|United States|UK|Country|Countries)$", re.I)
                        ).first
                        if country_btn.count() > 0:
                            country_btn.click(timeout=2000)
                            page.wait_for_timeout(1000)
                            italy_opt = page.get_by_text("Italy", exact=True).first
                            if italy_opt.count() > 0:
                                italy_opt.click(timeout=2000)
                                page.wait_for_timeout(3000)
                except Exception as e:
                    errors_log.append(f"Nota selezione dropdown Italy: {e}")

                # Se non ci sono ancora URL diretti nel JSON, clicca il primo canale visibile per intercettare la chiamata del player
                if not captured_channels:
                    first_ch = page.get_by_text(re.compile(r"SKY|DAZN|RAI|CANALE", re.I)).first
                    if first_ch.count() > 0:
                        first_ch.click(timeout=3000)
                        page.wait_for_timeout(4000)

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
        group = clean_attr(ch["group"]) or "Italy"
        logo = clean_attr(ch["logo"])
        lines.append(f'#EXTINF:-1 tvg-name="{clean_name}" tvg-logo="{logo}" group-title="{group}",{clean_name}')
        lines.append(ch["url"])

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")

    with open(DEBUG_FILE, "w", encoding="utf-8") as f:
        f.write(f"TITOLO PAGINA: {page_title}\n")
        f.write(f"CANALI TOTALI ESTRATTI: {len(unique_channels)}\n")
        f.write(f"ANTEPRIMA TESTO PAGINA: {body_preview}\n\n")
        if errors_log:
            f.write("--- ERRORI RILEVATI ---\n")
            f.write("\n".join(errors_log) + "\n\n")
        f.write("--- RICHIESTE INTERCETTATE ---\n")
        f.write("\n".join(network_log[:50]) + "\n\n")
        f.write("--- CAMPIONI JSON ---\n")
        f.write("\n".join(json_samples[:8]) + "\n")


if __name__ == "__main__":
    main()
