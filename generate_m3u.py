import json
import re
from playwright.sync_api import sync_playwright

TARGET_URL = "https://geil.to/#/channels"
OUTPUT_FILE = "italia.m3u"
DEBUG_FILE = "debug.txt"


def clean_attr(value: str) -> str:
  if not value:
    return ""
  return str(value).replace('"', "").replace("\n", " ").replace("\r", "").strip()


def extract_from_json_obj(obj, results):
  """Estrae ricorsivamente tutti i canali dalle risposte JSON intercettate."""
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
    stream = (
        obj.get("url")
        or obj.get("stream")
        or obj.get("stream_url")
        or obj.get("link")
        or obj.get("m3u8")
        or obj.get("hls")
        or obj.get("src")
        or obj.get("source")
        or obj.get("play_url")
        or obj.get("file")
    )
    ch_id = obj.get("id") or obj.get("slug") or obj.get("channel_id")
    country = (
        obj.get("country")
        or obj.get("code")
        or obj.get("country_code")
        or obj.get("group")
        or obj.get("group_title")
        or obj.get("category")
        or obj.get("language")
        or "Canali"
    )
    logo = (
        obj.get("logo")
        or obj.get("image")
        or obj.get("icon")
        or obj.get("tvg_logo")
        or ""
    )

    if isinstance(name, str) and name.strip():
      if isinstance(stream, str) and stream.startswith("http"):
        results.append({
            "name": name.strip(),
            "url": stream.strip(),
            "group": str(country).strip(),
            "logo": logo.strip() if isinstance(logo, str) else "",
        })
      elif ch_id is not None and any(
          k in obj
          for k in (
              "country",
              "code",
              "logo",
              "image",
              "category",
              "group",
              "m3u8",
              "stream",
              "hls",
          )
      ):
        results.append({
            "name": name.strip(),
            "url": f"https://geil.to/#/watch/{str(ch_id).strip()}",
            "group": str(country).strip(),
            "logo": logo.strip() if isinstance(logo, str) else "",
        })

    for val in obj.values():
      if isinstance(val, (dict, list)):
        extract_from_json_obj(val, results)


def parse_raw_m3u(text: str, results):
  """Estrae tutti i canali se il sito carica una playlist .m3u in background."""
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
          "group": group_match.group(1) if group_match else "Canali",
          "logo": logo_match.group(1) if logo_match else "",
      })
      current_meta = None


def main():
  captured_channels = []
  network_log = []
  json_samples = []

  with sync_playwright() as p:
    browser = p.chromium.launch(
        headless=True,
        args=["--disable-blink-features=AutomationControlled"],
    )
    context = browser.new_context(
        user_agent=(
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
            
