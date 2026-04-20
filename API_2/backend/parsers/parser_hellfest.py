import re
from datetime import datetime
from typing import Dict, List

import httpx


MONTHS_FR = {
    "janvier": 1,
    "fevrier": 2,
    "février": 2,
    "mars": 3,
    "avril": 4,
    "mai": 5,
    "juin": 6,
    "juillet": 7,
    "aout": 8,
    "août": 8,
    "septembre": 9,
    "octobre": 10,
    "novembre": 11,
    "decembre": 12,
    "décembre": 12,
}


def _parse_hellfest_date(day_title: str, time_start: str = "") -> str:
    """Convertit un libellé de jour Hellfest en date ISO utilisable par la pipeline."""
    if not isinstance(day_title, str):
        return "2026-06-01T20:00:00"

    text = day_title.strip().lower()
    text = text.replace("1er", "1")
    match = re.search(r"(\d{1,2})\s+([a-zéèêëàâîïôöùûüç]+)\s+(\d{4})", text)
    if not match:
        return "2026-06-01T20:00:00"

    day = int(match.group(1))
    month_label = match.group(2)
    year = int(match.group(3))
    month = MONTHS_FR.get(month_label)
    if not month:
        return "2026-06-01T20:00:00"

    hour = 20
    minute = 0
    if isinstance(time_start, str) and ":" in time_start:
        time_match = re.match(r"(\d{1,2}):(\d{2})", time_start.strip())
        if time_match:
            hour = int(time_match.group(1))
            minute = int(time_match.group(2))

    return datetime(year, month, day, hour, minute).isoformat(timespec="seconds")


def scrape_hellfest(url: str, source_id: str = "hellfest", source_name: str = "Hellfest") -> List[Dict]:
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)",
        "Accept": "application/json",
    }

    with httpx.Client(timeout=30.0, follow_redirects=True) as client:
        response = client.get(url, headers=headers)
        response.raise_for_status()
        payload = response.json()

    artist_days = payload.get("data", {}).get("artist_days", [])
    concerts: List[Dict] = []

    for day in artist_days:
        day_title = str(day.get("title") or "")
        for artist in day.get("artists", []) or []:
            artist_name = str(artist.get("title") or "").strip()
            if not artist_name:
                continue

            genre_label = str(artist.get("style") or "metal").strip() or "metal"
            time_start = str(artist.get("time_start") or "").strip()

            concerts.append(
                {
                    "source_id": source_id,
                    "source": source_id,
                    "name": artist_name,
                    "date": _parse_hellfest_date(day_title, time_start),
                    "date_brute": day_title,
                    "city": "Clisson",
                    "venue": source_name,
                    "lieu": source_name,
                    "genre": [genre_label],
                    "source_url": url,
                    "raw_time": time_start,
                }
            )

    return concerts


if __name__ == "__main__":
    test_url = "https://hellfest-bucket.fra1.cdn.digitaloceanspaces.com/json/page-lineup-fr.json"
    data = scrape_hellfest(test_url)
    print(f"concerts extraits: {len(data)}")