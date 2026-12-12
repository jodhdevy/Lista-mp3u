import re
from playwright.sync_api import sync_playwright

TARGET_URL = "https://geil.to/#/channels"
OUTPUT_FILE = "italia.m3u"
ONLY_ITALY = True  # Imposta su False per estrarre tutti i canali del sito
ITALY_KEYWORDS = {"it", "ita", "italy", "italia", "italiano"}


def is_italian(text: str) -> bool:
  if not text:
    return False
  tokens = re.split(r"[\s\-_\[\]\(\)|:,/]+", text.lower())
  return any(tok in ITALY_KEYWORDS for tok in tokens)


def extract_from_json_obj(obj, results):
  """Cerca ricorsivamente oggetti canale nelle risposte JSON intercettate."""
  if isinstance(obj, list):
    for item in obj:
      extract_from_json_obj(item, results)
  elif isinstance(obj, dict):
    name = (
        obj.get("name")
        or obj.get("title")
        or obj.get("channel_name")
        or obj.get("tvg_name")
    )
    stream = (
        obj.get("url")
        or obj.get("stream")
        or obj.get("stream_url")
        or obj.get("link")
        or obj.get("m3u8")
        or obj.get("src")
    )
    country = str(
        obj.get("country")
        or obj.get("code")
        or obj.get("group")
        or obj.get("group_title")
        or obj.get("category")
        or obj.get("language")
        or ""
    )
    logo = (
        obj.get("logo")
        or obj.get("image")
        or obj.get("icon")
        or obj.get("tvg_logo")
        or ""
    )

    if (
        isinstance(name, str)
        and isinstance(stream, str)
        and stream.startswith("http")
    ):
      results.append({
          "name": name.strip(),
          "url": stream.strip(),
          "country": country.strip(),
          "logo": logo.strip() if isinstance(logo, str) else "",
      })
    else:
      for val in obj.values():
        if isinstance(val, (dict, list)):
          extract_from_json_obj(val, results)


def parse_raw_m3u(text: str, results):
  """Estrae i canali se il sito carica direttamente una playlist .m3u in background."""
  lines = [line.strip() for line in text.splitlines() if line.strip()]
  current_meta = None
  for line in lines:
    if line.startswith("#EXTINF"):
      current_meta = line
    elif line.startswith("http") and current_meta:
      name = (
          current_meta.split(",")[-1].strip() if "," in current_meta else "Canale"
      )
      logo_match = re.search(r'tvg-logo="([^"]*)"', current_meta)
      group_match = re.search(r'group-title="([^"]*)"', current_meta)
      results.append({
          "name": name,
          "url": line,
          "country": group_match.group(1) if group_match else "",
          "logo": logo_match.group(1) if logo_match else "",
      })
      current_meta = None


def main():
  captured_channels = []
  detected_sources = set()

  with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    context = browser.new_context(
        user_agent=(
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
            " (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
        )
    )
    page = context.new_page()

    def handle_response(response):
      url = response.url
      try:
        content_type = response.headers.get("content-type", "").lower()
        if (
            "application/json" in content_type
            or url.endswith(".json")
            or "api" in url.lower()
        ):
          data = response.json()
          found = []
          extract_from_json_obj(data, found)
          if found:
            detected_sources.add(url)
            captured_channels.extend(found)
        elif ".m3u" in url.lower() or "mpegurl" in content_type:
          text = response.text()
          if "#EXTM3U" in text:
            detected_sources.add(url)
            parse_raw_m3u(text, captured_channels)
      except Exception:
        pass

    page.on("response", handle_response)

    print(f"Caricamento di {TARGET_URL}...")
    page.goto(TARGET_URL, wait_until="networkidle", timeout=45000)
    page.wait_for_timeout(4000)

    # Fallback: scansione del DOM se i dati non arrivano tramite API JSON/M3U separata
    if not captured_channels:
      print("Nessuna API esterna rilevata, scansione degli elementi HTML...")
      dom_items = page.evaluate("""() => {
                const items = [];
                document.querySelectorAll('a[href], [data-url], [data-stream]').forEach(el => {
                    const href = el.getAttribute('href') || el.getAttribute('data-url') || el.getAttribute('data-stream') || '';
                    const text = (el.innerText || el.getAttribute('title') || '').trim();
                    const img = el.querySelector('img');
                    const logo = img ? (img.src || '') : '';
                    if (text && (href.startsWith('http') || href.includes('channel') || href.includes('watch') || href.includes('player'))) {
                        items.push({
                            name: text.split('\\n')[0].trim(),
                            url: href,
                            country: text,
                            logo: logo
                        });
                    }
                });
                return items;
            }""")
      for item in dom_items:
        if item["url"].startswith("/"):
          item["url"] = "https://geil.to" + item["url"]
        elif item["url"].startswith("#/"):
          item["url"] = "https://geil.to/" + item["url"]
        captured_channels.append(item)

    browser.close()

  if detected_sources:
    print("Sorgenti dati intercettate:", list(detected_sources))

  unique_channels = []
  seen_urls = set()
  for ch in captured_channels:
    if ch["url"] not in seen_urls:
      seen_urls.add(ch["url"])
      unique_channels.append(ch)

  print(f"Canali totali estratti: {len(unique_channels)}")

  if ONLY_ITALY:
    filtered = [
        ch
        for ch in unique_channels
        if is_italian(ch["country"]) or is_italian(ch["name"])
    ]
  else:
    filtered = unique_channels

  lines = ["#EXTM3U"]
  for ch in filtered:
    clean_name = ch["name"].replace(",", " ")
    group = ch["country"].replace("\n", " ") if ch["country"] else "Italia"
    lines.append(
        f'#EXTINF:-1 tvg-name="{clean_name}" tvg-logo="{ch["logo"]}"'
        f' group-title="{group}",{clean_name}'
    )
    lines.append(ch["url"])

  with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
    f.write("\n".join(lines) + "\n")

  print(f"Salvato {OUTPUT_FILE} con {len(filtered)} canali.")


if __name__ == "__main__":
  main()

