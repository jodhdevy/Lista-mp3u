from concurrent.futures import ThreadPoolExecutor
import csv
import datetime
import difflib
import glob
import gzip
import io
import re
import xml.etree.ElementTree as ET
import zipfile
import requests

TARGET_FILES = {"dlhd.m3u", "italia.m3u", "sport.m3u"}
EPG_URL = "https://www.open-epg.com/files/italy.xml.gz"

HDR_DEFAULT = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    )
}
HDR_WIKI = {
    "User-Agent": "ListaM3U-LogoBot/1.0 (https://github.com/jodhdevy/Lista-mp3u)"
}

# Mappatura ID DLHD -> (chiave_logo, tvg_id_open_epg)
DLHD_MAP = {
    "850": (["rai1"], "Rai1.it"),
    "851": (["rai2"], "Rai2.it"),
    "852": (["rai3"], "Rai3.it"),
    "853": (["rai4"], "Rai4.it"),
    "854": (["italia1"], "Italia1.it"),
    "855": (["la7"], "La7.it"),
    "856": (["la7d"], "La7D.it"),
    "857": (["20", "20mediaset", "mediaset20"], "20Mediaset.it"),
    "858": (["raipremium"], "RaiPremium.it"),
    "859": (["skycinemacollection", "skycinemauno"], "SkyCinemaCollection.it"),
    "860": (["skycinemauno"], "SkyCinemaUno.it"),
    "861": (["skycinemaaction", "skycinemauno"], "SkyCinemaAction.it"),
    "862": (["skycinemacomedy", "skycinemauno"], "SkyCinemaComedy.it"),
    "863": (["skycinemauno24", "skycinemauno"], "SkyCinemaUnoPlus24.it"),
    "864": (["skycinemaromance", "skycinemauno"], "SkyCinemaRomance.it"),
    "865": (["skycinemafamily", "skycinemauno"], "SkyCinemaFamily.it"),
    "867": (["skycinemadrama", "skycinemauno"], "SkyCinemaDrama.it"),
    "868": (["skycinemasuspense", "skycinemauno"], "SkyCinemaSuspense.it"),
    "869": (["skysport24", "skysportuno"], "SkySport24.it"),
    "870": (["skysportcalcio", "skysportuno"], "SkySportCalcio.it"),
    "871": (["skysportcalcio", "skycalcio1", "skysport251"], "SkySport251.it"),
    "872": (["skysportcalcio", "skycalcio2", "skysport252"], "SkySport252.it"),
    "873": (["skysportcalcio", "skycalcio3", "skysport253"], "SkySport253.it"),
    "874": (["skysportcalcio", "skycalcio4", "skysport254"], "SkySport254.it"),
    "875": (["skysportbasket", "skysportnba", "skysportuno"], "SkySportNBA.it"),
    "877": (["zonadazn", "dazn1", "dazn"], "ZonaDazn.it"),
    "878": (["eurosport1"], "Eurosport.it"),
    "879": (["eurosport2"], "Eurosport2.it"),
    "880": (["skyserie", "skyuno"], "SkySerie.it"),
    "881": (["skyuno"], "SkyUno.it"),
    "882": (["raisport", "raisportpiuhd"], "RaiSport.it"),
    "362": (["skyatlantic", "skyuno"], "SkyAtlantic.it"),
    "460": (["skysportmax", "skysportuno"], "SkySportMax.it"),
    "461": (["skysportuno"], "SkySportUno.it"),
    "462": (["skysportarena", "skysportuno"], "SkySportArena.it"),
    "574": (["skysportgolf", "skysportsgolf", "skysportuno"], "SkySportGolf.it"),
    "575": (["skysportmotogp", "skysportuno"], "SkySportMotoGP.it"),
    "576": (["skysporttennis", "skysportuno"], "SkySportTennis.it"),
    "577": (["skysportf1", "skysportuno"], "SkySportF1.it"),
}

# Mappatura chiave normalizzata -> tvg-id esatto di Open-EPG (italy.xml.gz)
EPG_ID_MAP = {
    "20mediaset": "20Mediaset.it",
    "mediaset20": "20Mediaset.it",
    "canale20": "Canale20.it",
    "27twentyseven": "27Twentyseven.it",
    "twentyseven": "TwentySeven.it",
    "acisporttv": "ACISportTv.it",
    "aljazeera": "Aljazeera.it",
    "aljazeerainternational": "AlJazeeraInternational.it",
    "aljazeeraintl": "AlJazeeraIntl.it",
    "almatv": "AlmaTV.it",
    "alice": "AlmaTV.it",
    "automoto": "Automoto.it",
    "bloomberg": "Bloomberg.it",
    "bloombergtv": "Bloomberg.it",
    "bloombergtvemeaevent": "Bloomberg.it",
    "boing": "Boing.it",
    "boingplus": "BoingPlus.it",
    "boomerang": "Boomerang.it",
    "boomerang1": "BoomerangPlus1.it",
    "cacciaepesca": "CACCIAEPesca.it",
    "caccia": "CACCIAEPesca.it",
    "pesca": "PescaECaccia.it",
    "pescaecaccia": "PescaECaccia.it",
    "canale5": "Canale5.it",
    "cartoonito": "Cartoonito.it",
    "cartoonnetwork": "CartoonNetwork.it",
    "cicrimeinvestigation": "CICrimeInvestigation.it",
    "crimeinv": "CICrimeInvestigation.it",
    "cielo": "Cielo.it",
    "cine34": "Cine34.it",
    "cine34mediaset": "Cine34.it",
    "classcnbc": "ClassCNBC.it",
    "classica": "Classica.it",
    "clubtv": "ClubTV.it",
    "cnbc": "CNBC.it",
    "cnnintl": "CNNIntl.it",
    "comedycentral": "ComedyCentral.it",
    "dazn1": "DAZN1.it",
    "dazn2": "DAZN2.it",
    "zonadazn": "ZonaDazn.it",
    "daznzona": "ZonaDazn.it",
    "deajunior": "DeAJunior.it",
    "deakids": "DeAKids.it",
    "deejaytv": "DeejayTV.it",
    "discoverychannel": "DiscoveryChannel.it",
    "discoveryturbo": "DiscoveryTurbo.it",
    "dmax": "Dmax.it",
    "discoverydmax": "Dmax.it",
    "donnatv": "DonnaTv.it",
    "equtv": "EQUtv.it",
    "uniresat": "UnireSat.it",
    "eurosport": "Eurosport.it",
    "eurosport1": "Eurosport.it",
    "eurosport2": "Eurosport2.it",
    "eurosport4timvision": "Eurosport.it",
    "eurosport6timvision": "Eurosport2.it",
    "focus": "Focus.it",
    "discoveryfocus": "Focus.it",
    "foodnetwork": "FoodNetwork.it",
    "foxbusiness": "FoxBusiness.it",
    "foxnews": "FoxNews.it",
    "france24": "France24.it",
    "frisbee": "Frisbee.it",
    "gamberorosso": "GamberoRosso.it",
    "giallo": "Giallo.it",
    "discoverygiallo": "Giallo.it",
    "hgtv": "Hgtv.it",
    "history": "History.it",
    "horsetv": "HorseTV.it",
    "intertv": "InterTV.it",
    "iris": "Iris.it",
    "mediasetiris": "Iris.it",
    "italia1": "Italia1.it",
    "italiauno": "ItaliaUno.it",
    "italia2": "MediasetItalia2.it",
    "mediasetitalia2": "MediasetItalia2.it",
    "italiana": "Italiana.it",
    "k2": "K2.it",
    "discoveryk2": "K2.it",
    "kbsworld": "KbsWorld.it",
    "la5": "La5.it",
    "la7": "La7.it",
    "la7cinema": "LA7Cinema.it",
    "la7d": "La7D.it",
    "marcopolotravel": "MarcopoloTravel.it",
    "mediasetextra": "MediasetExtra.it",
    "tgcom24": "MediasetTgcom24.it",
    "mediasettgcom24": "MediasetTgcom24.it",
    "milantv": "MilanTV.it",
    "motortrend": "MotorTrend.it",
    "discoverymotortrend": "MotorTrend.it",
    "mtv": "MTV.it",
    "museum": "Museum.it",
    "nhkworld": "NhkWorld.it",
    "nickelodeon": "Nickelodeon.it",
    "nickjr": "NickJr.it",
    "nickjunior": "NickJunior.it",
    "nove": "Nove.it",
    "discoverynove": "Nove.it",
    "qvc": "QVC.it",
    "r101": "R101.it",
    "r101tv": "R101tv.it",
    "radio105": "Radio105.it",
    "radiofreccia": "RADIOFRECCIA.it",
    "radioitaliatrendtv": "RadioItaliaTrendTv.it",
    "radioitaliatv": "RadioItaliaTV.it",
    "radiomontecarlo": "RadioMonteCarlo.it",
    "radionorbatv": "RadionorbaTV.it",
    "rai1": "Rai1.it",
    "rai2": "Rai2.it",
    "rai3": "Rai3.it",
    "rai4": "Rai4.it",
    "rai5": "Rai5.it",
    "raigulp": "RaiGulp.it",
    "raimovie": "RaiMovie.it",
    "rainews": "RaiNews.it",
    "rainews24": "RaiNews24.it",
    "raipremium": "RaiPremium.it",
    "rairadio2": "RaiRadio2.it",
    "raiscuola": "RaiScuola.it",
    "raisport": "RaiSport.it",
    "raisport1": "RaiSport1.it",
    "raisportplus": "RaiSportPlus.it",
    "raistoria": "RaiStoria.it",
    "raiyoyo": "RaiYoyo.it",
    "rdssocialtv": "RdsSocialTv.it",
    "realtime": "RealTime.it",
    "rete4": "Rete4.it",
    "rmc": "Rmc.it",
    "rsila1": "RSILA1.it",
    "rsila2": "RSILA2.it",
    "rtl1025": "RTL1025.it",
    "sanmarinortv": "SanMarinoRTV.it",
    "sanmarinortvsport": "SanMarinoRTVSport.it",
    "smtvsanmarino": "SMtvSanMarino.it",
    "sisolocalcio": "SiSoloCalcio.it",
    "solocalcio": "Solocalcio.it",
    "sportsolocalcio": "Solocalcio.it",
    "sportitalia": "Sportitalia.it",
    "sportitaliaplus": "Sportitalia.it",
    "skyadventure": "SkyAdventure.it",
    "skyarte": "SkyArte.it",
    "skyatlantic": "SkyAtlantic.it",
    "skycinemaaction": "SkyCinemaAction.it",
    "skycinemacollection": "SkyCinemaCollection.it",
    "skycinemacomedy": "SkyCinemaComedy.it",
    "skycinemacult": "SkyCinemaCult.it",
    "skycinemadrama": "SkyCinemaDrama.it",
    "skycinemadue": "SkyCinemaDue.it",
    "skycinemafamily": "SkyCinemaFamily.it",
    "skycinemaromance": "SkyCinemaRomance.it",
    "skycinemasuspense": "SkyCinemaSuspense.it",
    "skycinemauno": "SkyCinemaUno.it",
    "skycinemauno24": "SkyCinemaUnoPlus24.it",
    "skycinemastories": "SkyCollection.it",
    "skycollection": "SkyCollection.it",
    "skyclassica": "SkyClassica.it",
    "skycrime": "SkyCrime.it",
    "skydocumentaries": "SkyDocumentaries.it",
    "skyinvestigation": "SkyInvestigation.it",
    "skynature": "SkyNature.it",
    "skynews": "SkyNews.it",
    "skyserie": "SkySerie.it",
    "skysport": "SkySport.it",
    "skysport24": "SkySport24.it",
    "skysport251": "SkySport251.it",
    "skycalcio1": "SkySport251.it",
    "skysport252": "SkySport252.it",
    "skycalcio2": "SkySport252.it",
    "skysport253": "SkySport253.it",
    "skycalcio3": "SkySport253.it",
    "skysport254": "SkySport254.it",
    "skycalcio4": "SkySport254.it",
    "skysport255": "SkySport255.it",
    "skysport256": "SkySport256.it",
    "skysport257": "SkySport257.it",
    "skysport258": "SkySport258.it",
    "skysport259": "SkySport259.it",
    "skysport260": "SkySport260.it",
    "skysport261": "SkySport261.it",
    "skysportarena": "SkySportArena.it",
    "skysportsarena": "SkySportArena.it",
    "skysportcalcio": "SkySportCalcio.it",
    "skysportcalcioit": "SkySportCalcio.it",
    "skysportseriea": "SkySportCalcio.it",
    "skysportfootball": "SkySportCalcio.it",
    "skysportf1": "SkySportF1.it",
    "skysportgolf": "SkySportGolf.it",
    "skysportsgolf": "SkySportGolf.it",
    "skysportlegend": "SkySportLegend.it",
    "skysportmax": "SkySportMax.it",
    "skysportmix": "SkySportMix.it",
    "skysportmotogp": "SkySportMotoGP.it",
    "skysportnba": "SkySportNBA.it",
    "skysportbasket": "SkySportNBA.it",
    "skysporttennis": "SkySportTennis.it",
    "skysportuno": "SkySportUno.it",
    "skysportunoit": "SkySportUno.it",
    "skytg24": "SkyTG24.it",
    "skyuno": "SkyUno.it",
    "skyunoplus": "SkyUnoPlus.it",
    "super": "Super.it",
    "supertennis": "SuperTennis.it",
    "skysupertennis": "SuperTennis.it",
    "telecampione": "Telecampione.it",
    "topcalcio24": "TopCalcio24.it",
    "topcrime": "TopCrime.it",
    "travelxp": "Travelxp.it",
    "trm": "Trm.it",
    "trmh24": "TRMH24.it",
    "trtworld": "Trtworld.it",
    "tv2000": "TV2000.it",
    "tv8": "Tv8.it",
    "value24tv": "VALUE24TV.it",
    "virginradio": "VirginRadio.it",
    "warnertv": "WarnerTV.it",
    "wedobigstories": "WedoBigStories.it",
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


def is_event_entry(title: str) -> bool:
    t = title or ""
    return bool(re.search(r"\b(?:vs\.?|v)\b", t, re.I) or re.search(r"^\d{1,2}[:.]\d{2}\s+", t))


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
    epg_lookup = {k: v for k, v in EPG_ID_MAP.items()}

    def add_db(k: str, url: str, prio: int):
        if not k or not url.startswith("http"):
            return
        lst = db.setdefault(k, [])
        if not any(u == url for _, u in lst):
            lst.append((prio, url))

    # 1. Scarica ed estrai Open-EPG Italy (tvg-id + eventuali loghi <icon>)
    epg_channels_count = 0
    epg_logos_count = 0
    try:
        epg_resp = requests.get(EPG_URL, headers=HDR_DEFAULT, timeout=30)
        epg_resp.raise_for_status()
        xml_bytes = gzip.decompress(epg_resp.content)
        root = ET.fromstring(xml_bytes)
        for ch in root.findall("channel"):
            cid = (ch.attrib.get("id") or "").strip()
            if not cid:
                continue
            epg_channels_count += 1
            base_id = re.sub(r"\.it$", "", cid, flags=re.I)
            epg_lookup.setdefault(norm(base_id), cid)
            for dn in ch.findall("display-name"):
                if dn.text:
                    dn_clean = re.sub(r"\.it$", "", dn.text.strip(), flags=re.I)
                    epg_lookup.setdefault(norm(dn_clean), cid)
            icon_el = ch.find("icon")
            if icon_el is not None:
                icon_src = (icon_el.attrib.get("src") or "").strip()
                if icon_src.startswith("http"):
                    add_db(norm(base_id), icon_src, 1)
                    epg_logos_count += 1
    except Exception as e:
        print("Avviso Open-EPG:", e)

    # 2. Scarica archivio ZIP tv-logos (branch master con fallback su main)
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

    # 3. Scarica database iptv-org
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
    epg_keys = list(epg_lookup.keys())
    print(
        f"Database caricato: {len(keys)} voci loghi (tv-logos: {tv_logos_count}, Open-EPG loghi: {epg_logos_count}) "
        f"| EPG Open-EPG: {epg_channels_count} canali"
    )

    def resolve_epg_id(title: str, stream_url: str = "") -> str:
        for src in (title, stream_url):
            m_id = re.search(r"(?:id\s*[:=-]?\s*|stream[-_/])(\d{2,4})\b", src, flags=re.I)
            if m_id and m_id.group(1) in DLHD_MAP:
                return DLHD_MAP[m_id.group(1)][1]
        k = norm(title)
        if not k:
            return ""
        if k in epg_lookup:
            return epg_lookup[k]
        for alias in ALIASES.get(k, []):
            if alias in epg_lookup:
                return epg_lookup[alias]
        m = difflib.get_close_matches(k, epg_keys, n=1, cutoff=0.90)
        return epg_lookup[m[0]] if m else ""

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
            if m_id and m_id.group(1) in DLHD_MAP:
                for ck in DLHD_MAP[m_id.group(1)][0]:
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
                    if is_event_entry(title) and existing and not is_wiki(existing):
                        cands = [existing]
                    else:
                        cands = get_candidate_urls(title, next_url, existing)
                    all_entries.append((fn, idx, title, existing, cands))

    for _round in range(4):
        to_check = set()
        for _, _, _, _, cands in all_entries:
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
    for fn, idx, title, existing, cands in all_entries:
        chosen = ""
        if is_event_entry(title) and existing and not is_wiki(existing):
            if url_alive.get(existing):
                chosen = existing

        if not chosen:
            for u in cands:
                if url_alive.get(u):
                    chosen = u
                    break

        if not chosen and existing:
            chosen = existing

        if existing and existing != chosen:
            broken_replaced.append(f"[{fn}] VECCHIO: {existing} -> NUOVO: {chosen or 'NESSUNO'}")
        entry_resolved[(fn, idx)] = chosen

    debug_lines = [
        f"AGGIORNAMENTO LOGHI + EPG (SOLO {', '.join(sorted(TARGET_FILES))}): {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')} UTC",
        f"EPG OPEN-EPG: {epg_channels_count} canali | DATABASE LOGHI: {len(keys)} voci (tv-logos: {tv_logos_count}, Open-EPG: {epg_logos_count})",
        f"URL VERIFICATI: {len(url_alive)} (validi: {sum(1 for v in url_alive.values() if v)}, rotti: {sum(1 for v in url_alive.values() if not v)})",
        "",
        "=== RIEPILOGO PER FILE ===",
    ]
    missing_details = []
    merged = [f'#EXTM3U url-tvg="{EPG_URL}"']

    for fn, lines in files_data.items():
        if fn.lower() in TARGET_FILES:
            updated, added, total_ch, with_logo, with_epg = [], 0, 0, 0, 0
            for idx, line in enumerate(lines):
                if idx == 0 and line.strip().startswith("#EXTM3U"):
                    updated.append(f'#EXTM3U url-tvg="{EPG_URL}"')
                    continue
                if line.startswith("#EXTINF:") and "," in line:
                    total_ch += 1
                    meta, title = line.rsplit(",", 1)
                    next_url = lines[idx + 1].strip() if idx + 1 < len(lines) else ""
                    chosen = entry_resolved.get((fn, idx), "")
                    epg_id = resolve_epg_id(title, next_url)
                    m_lg = re.search(r'tvg-logo="(https?://[^"]+)"', meta)
                    old_lg = m_lg.group(1) if m_lg else ""

                    if epg_id:
                        with_epg += 1
                        if 'tvg-id="' in meta:
                            meta = re.sub(r'tvg-id="[^"]*"', f'tvg-id="{epg_id}"', meta)
                        else:
                            meta = re.sub(r"^(#EXTINF:[^\s]+)", rf'\1 tvg-id="{epg_id}"', meta, count=1)

                    if chosen:
                        if 'tvg-logo="' in meta:
                            meta = re.sub(r'tvg-logo="[^"]*"', f'tvg-logo="{chosen}"', meta)
                        else:
                            meta = f'{meta} tvg-logo="{chosen}"'
                        if chosen != old_lg:
                            added += 1
                    elif old_lg:
                        meta = re.sub(r'\s*tvg-logo="[^"]*"', "", meta)

                    line = f"{meta},{title}"

                    if re.search(r'tvg-logo="https?://[^"]+"', line):
                        with_logo += 1
                    else:
                        missing_details.append(
                            f"[{fn}] {title} | key='{norm(title)}' | epg='{epg_id or 'NESSUNO'}' | {next_url}"
                        )
                updated.append(line)
                s = line.strip()
                if s and not s.startswith("#EXTM3U"):
                    merged.append(s)
            with open(fn, "w", encoding="utf-8") as f:
                f.write(chr(10).join(updated) + chr(10))
            summary = (
                f"{fn}: loghi {with_logo}/{total_ch} (+{added} aggiornati, {total_ch - with_logo} mancanti) "
                f"| EPG tvg-id {with_epg}/{total_ch}"
            )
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
