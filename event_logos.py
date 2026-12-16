import re
from urllib.parse import quote
import requests

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
        " (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    )
}

_BADGE_CACHE: dict[str, str] = {}

NOISE_PREFIXES_REGEX = re.compile(
    r"^(?:calcio|basket|volley(?:\s+femminile|\s+maschile)?|snooker|tennis|golf|f1|motogp|nba|nhl|nfl)\s+",
    re.I,
)

COMPETITION_TAIL_REGEX = re.compile(
    r"\s*(?:\([^)]*\)|–\s*diretta\b.*|campionato\s+primavera.*|serie\s+[abci].*|coppa\s+italia.*|champions\s+league.*|europa\s+league.*|conference\s+league.*|eurocup.*|eurolega.*|saudi\s+league.*|ottavi\s+di\s+finale.*|quarti\s+di\s+finale.*|semifinale.*|finale.*)$",
    re.I,
)

TEAM_SUFFIX_CLEAN_REGEX = re.compile(
    r"\b(?:fc|cf|ac|as|ss|us|ssd|bc|kk|hc|sc|u19|u21|u23|w|women|femminile)\b",
    re.I,
)


def clean_team_name(raw_team: str) -> str:
    t = str(raw_team or "").strip()
    t = re.sub(r"^\d{1,2}[:.]\d{2}\s+", "", t)
    t = COMPETITION_TAIL_REGEX.sub("", t).strip()
    t = TEAM_SUFFIX_CLEAN_REGEX.sub(" ", t)
    t = re.sub(r"\s+", " ", t).strip(" -–|/.,:")
    return t


def extract_teams(event_title: str) -> tuple[str, str] | None:
    txt = str(event_title or "").strip()
    txt = re.sub(r"^\d{1,2}[:.]\d{2}\s+", "", txt)
    txt = NOISE_PREFIXES_REGEX.sub("", txt)
    txt = COMPETITION_TAIL_REGEX.sub("", txt).strip()

    parts = re.split(r"\s+(?:vs\.?|v|x|@)\s+|\s+[-–]\s+", txt, maxsplit=1, flags=re.I)
    if len(parts) != 2:
        return None

    team_a = clean_team_name(parts[0])
    team_b = clean_team_name(parts[1])
    if len(team_a) < 2 or len(team_b) < 2:
        return None
    return team_a, team_b


def fetch_team_badge_url(team_name: str, timeout: int = 8) -> str:
    key = team_name.lower().strip()
    if not key:
        return ""
    if key in _BADGE_CACHE:
        return _BADGE_CACHE[key]

    url = f"https://www.thesportsdb.com/api/v1/json/3/searchteams.php?t={quote(team_name)}"
    try:
        r = requests.get(url, headers=HEADERS, timeout=timeout)
        if r.status_code == 200:
            data = r.json() or {}
            teams = data.get("teams") or []
            for item in teams:
                badge = (item.get("strBadge") or item.get("strTeamBadge") or "").strip()
                if badge.startswith("http"):
                    _BADGE_CACHE[key] = badge
                    return badge
    except Exception:
        pass

    _BADGE_CACHE[key] = ""
    return ""


def get_event_logo(event_title: str, fallback_logo: str = "") -> str:
    teams = extract_teams(event_title)
    if not teams:
        return fallback_logo

    team_a, team_b = teams
    for team in (team_a, team_b):
        badge = fetch_team_badge_url(team)
        if badge:
            return badge

    return fallback_logo


if __name__ == "__main__":
    sample_events = [
        ("17:30 Basket EuroCup 2026-2027: Türk Telekom Ankara vs Reyer Venezia – Diretta tv su Sky Sport Arena", "https://example.com/arena.png"),
        ("21:00 Calcio Coppa Italia 2026-2027: Napoli vs Fiorentina", "https://example.com/italia1.png"),
        ("14:00 Snooker Scottish Open 2026", "https://example.com/eurosport1.png"),
    ]
    for title, fb in sample_events:
        print(title, "->", get_event_logo(title, fb))
