from datetime import datetime
from zoneinfo import ZoneInfo

OUTPUT_FILE = "rai_mediaset.m3u"
DEBUG_FILE = "debug_rai_mediaset.txt"
ROME_TZ = ZoneInfo("Europe/Rome")

CHANNELS = [
    # RaiPlay
    ("RaiPlay", "Rai 1", "Rai1.it", "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/rai-1-it.png", "https://www.raiplay.it/dirette/rai1"),
    ("RaiPlay", "Rai 2", "Rai2.it", "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/rai-2-it.png", "https://www.raiplay.it/dirette/rai2"),
    ("RaiPlay", "Rai 3", "Rai3.it", "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/rai-3-it.png", "https://www.raiplay.it/dirette/rai3"),
    ("RaiPlay", "Rai 4", "Rai4.it", "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/rai-4-it.png", "https://www.raiplay.it/dirette/rai4"),
    ("RaiPlay", "Rai 5", "Rai5.it", "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/rai-5-it.png", "https://www.raiplay.it/dirette/rai5"),
    ("RaiPlay", "Rai Movie", "RaiMovie.it", "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/rai-movie-it.png", "https://www.raiplay.it/dirette/raimovie"),
    ("RaiPlay", "Rai Premium", "RaiPremium.it", "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/rai-premium-it.png", "https://www.raiplay.it/dirette/raipremium"),
    ("RaiPlay", "Rai Gulp", "RaiGulp.it", "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/rai-gulp-it.png", "https://www.raiplay.it/dirette/raigulp"),
    ("RaiPlay", "Rai Yoyo", "RaiYoyo.it", "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/rai-yoyo-it.png", "https://www.raiplay.it/dirette/raiyoyo"),
    ("RaiPlay", "Rai News 24", "RaiNews24.it", "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/rai-news-24-it.png", "https://www.raiplay.it/dirette/rainews24"),
    ("RaiPlay", "Rai Storia", "RaiStoria.it", "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/rai-storia-it.png", "https://www.raiplay.it/dirette/raistoria"),
    ("RaiPlay", "Rai Scuola", "RaiScuola.it", "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/rai-scuola-it.png", "https://www.raiplay.it/dirette/raiscuola"),
    ("RaiPlay", "Rai Sport", "RaiSport.it", "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/rai-sport-it.png", "https://www.raiplay.it/dirette/raisport"),
    # Mediaset Infinity
    ("Mediaset Infinity", "Canale 5", "Canale5.it", "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/canale-5-it.png", "https://mediasetinfinity.mediaset.it/diretta/canale-5_cC5"),
    ("Mediaset Infinity", "Italia 1", "Italia1.it", "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/italia-1-it.png", "https://mediasetinfinity.mediaset.it/diretta/italia-1_cI1"),
    ("Mediaset Infinity", "Rete 4", "Rete4.it", "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/rete-4-it.png", "https://mediasetinfinity.mediaset.it/diretta/rete-4_cR4"),
    ("Mediaset Infinity", "20 Mediaset", "20Mediaset.it", "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/20-mediaset-it.png", "https://mediasetinfinity.mediaset.it/diretta/20-mediaset_cLB"),
    ("Mediaset Infinity", "Iris", "Iris.it", "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/iris-it.png", "https://mediasetinfinity.mediaset.it/diretta/iris_cKI"),
    ("Mediaset Infinity", "La5", "La5.it", "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/la5-it.png", "https://mediasetinfinity.mediaset.it/diretta/la5_cKA"),
    ("Mediaset Infinity", "Cine34", "Cine34.it", "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/cine34-it.png", "https://mediasetinfinity.mediaset.it/diretta/cine34_cB6"),
    ("Mediaset Infinity", "Focus", "Focus.it", "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/focus-it.png", "https://mediasetinfinity.mediaset.it/diretta/focus_cFU"),
    ("Mediaset Infinity", "Top Crime", "TopCrime.it", "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/top-crime-it.png", "https://mediasetinfinity.mediaset.it/diretta/top-crime_cLT"),
    ("Mediaset Infinity", "Italia 2", "Italia2.it", "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/italia-2-it.png", "https://mediasetinfinity.mediaset.it/diretta/italia-2_cI2"),
    ("Mediaset Infinity", "Mediaset Extra", "MediasetExtra.it", "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/mediaset-extra-it.png", "https://mediasetinfinity.mediaset.it/diretta/mediaset-extra_cKQ"),
    ("Mediaset Infinity", "TgCom24", "TgCom24.it", "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/tgcom24-it.png", "https://mediasetinfinity.mediaset.it/diretta/tgcom24_cKF"),
    ("Mediaset Infinity", "Boing", "Boing.it", "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/boing-it.png", "https://mediasetinfinity.mediaset.it/diretta/boing_cKB"),
    ("Mediaset Infinity", "Cartoonito", "Cartoonito.it", "https://raw.githubusercontent.com/tv-logo/tv-logos/main/countries/italy/cartoonito-it.png", "https://mediasetinfinity.mediaset.it/diretta/cartoonito_cLA"),
]


def main():
    now_rome = datetime.now(ROME_TZ)
    lines = ["#EXTM3U"]

    for group, name, tvg_id, logo, page_url in CHANNELS:
        lines.append(
            f'#EXTINF:-1 tvg-id="{tvg_id}" tvg-name="{name}" tvg-logo="{logo}" group-title="{group}",{name}'
        )
        lines.append(page_url)

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")

    dbg = [
        f"GENERAZIONE RAI + MEDIASET (PAGINE DIRETTE): {now_rome.strftime('%Y-%m-%d %H:%M')}",
        f"TOTALE CANALI: {len(CHANNELS)}",
        *[f"  - [{g}] {n} -> {u}" for g, n, _, _, u in CHANNELS],
    ]
    with open(DEBUG_FILE, "w", encoding="utf-8") as f:
        f.write("\n".join(dbg) + "\n")


if __name__ == "__main__":
    main()
