import json
import urllib.request

API_URL = "https://api.cdnlivetv.tv/api/v1/channels/?user=cdnlivetv&plan=free"
OUTPUT_FILE = "italia.m3u"
ONLY_ONLINE = False  # Imposta su True per includere solo i canali con status "online"


def generate_m3u():
  req = urllib.request.Request(
      API_URL,
      headers={
          "User-Agent": (
              "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
          )
      },
  )

  with urllib.request.urlopen(req, timeout=20) as response:
    data = json.loads(response.read().decode("utf-8"))

  channels = data.get("channels", [])
  italian_channels = [
      ch
      for ch in channels
      if ch.get("code", "").lower() == "it"
      and (not ONLY_ONLINE or ch.get("status") == "online")
  ]

  lines = ["#EXTM3U"]
  for ch in italian_channels:
    name = ch.get("name", "Canale Sconosciuto").replace(",", " ")
    logo = ch.get("image", "")
    stream_url = ch.get("url", "")

    if not stream_url:
      continue

    lines.append(
        f'#EXTINF:-1 tvg-name="{name}" tvg-logo="{logo}"'
        f' group-title="Italia",{name}'
    )
    lines.append(stream_url)

  with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
    f.write("\n".join(lines) + "\n")

  print(f"Generato {OUTPUT_FILE} con {len(italian_channels)} canali.")


if __name__ == "__main__":
  generate_m3u()
