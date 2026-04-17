"""
Architecture HTML attendue:
- Chaque concert est décrit par un <dt> (titre + date)
- Suivi immédiatement par un <dd> (infos lieu/salle)
"""

import re
from datetime import datetime
from typing import Dict, List, Optional, Tuple
from urllib.parse import urljoin

import httpx
from bs4 import BeautifulSoup


HEADERS = {
    "User-Agent": "MetalFinderBot/1.0 (+https://metal-finder.online)",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "fr-FR,fr;q=0.9,en;q=0.8",
}


def clean_band_names(raw_text: str) -> List[str]:
    """
    Nettoie une chaîne de groupes:
    - supprime (guest)/(support) en insensible à la casse
    - supprime les pays/codes entre parenthèses
    - split sur +, / ou ,
    - retourne une liste sans doublons (ordre conservé)
    """
    if not raw_text:
        return []

    text = raw_text
    text = re.sub(r"(?i)\s*\((guest|support)\)\s*", " ", text)
    text = re.sub(r"\s*\([A-Z]{2,4}\)\s*", " ", text)
    text = re.sub(r"\s+", " ", text).strip()

    text = re.sub(r"\s*[+/]\s*", "|", text)
    text = re.sub(r"\s*,\s*", "|", text)

    chunks = [chunk.strip() for chunk in text.split("|") if chunk.strip()]

    result: List[str] = []
    seen = set()
    for band in chunks:
        key = band.lower()
        if key not in seen:
            seen.add(key)
            result.append(band)

    return result


def _parse_date_to_iso(raw_date: str) -> Optional[str]:
    """Convertit DD/MM/YYYY vers YYYY-MM-DD."""
    if not raw_date:
        return None

    match = re.search(r"(\d{1,2})/(\d{1,2})/(\d{4})", raw_date)
    if not match:
        return None

    day = int(match.group(1))
    month = int(match.group(2))
    year = int(match.group(3))

    try:
        return datetime(year, month, day).strftime("%Y-%m-%d")
    except ValueError:
        return None


def _parse_venue_city(raw_location: str) -> Tuple[str, str]:
    """
    Parse un texte de salle Digitick, souvent de type:
    - "Nom de la salle - Ville"
    - "Nom de la salle- Ville-75000Ville"
    """
    if not raw_location:
        return "", ""

    normalized = " ".join(raw_location.split())

    # Split principal sur premier tiret
    if " - " in normalized:
        left, right = normalized.split(" - ", 1)
        venue = left.strip()
        city_part = right.strip()
    elif "-" in normalized:
        left, right = normalized.split("-", 1)
        venue = left.strip()
        city_part = right.strip()
    else:
        return normalized, ""

    # Enlever code postal éventuel dans la partie ville
    postal_idx = re.search(r"\d{5}", city_part)
    if postal_idx:
        city = city_part[:postal_idx.start()].strip(" -,")
    else:
        city = city_part.strip(" -,")

    return venue, city


def scrape_digitick_widget(url: str, source_id: str) -> List[Dict]:
    """
    Scrape un widget Digitick/SeeTickets.

    Retourne une liste de dicts avec exactement les clés:
    source_id, raw_title, bands, date, city, venue, url, ticket_url
    """
    try:
        with httpx.Client(headers=HEADERS, follow_redirects=True, timeout=20.0) as client:
            response = client.get(url)
            response.raise_for_status()
    except Exception as exc:
        print(f"[ERROR] Digitick fetch failed for {source_id}: {exc}")
        return []

    soup = BeautifulSoup(response.text, "html.parser")
    concerts: List[Dict] = []

    # La structure Digitick repose sur les paires <dt> / <dd>
    dt_nodes = soup.find_all("dt")

    for dt in dt_nodes:
        try:
            title_anchor = dt.find("a", class_="evenementNom")
            if not title_anchor:
                continue

            raw_title = title_anchor.get_text(" ", strip=True)
            if not raw_title:
                continue

            bands = clean_band_names(raw_title)

            date_div = dt.find("div", class_="evenementDate")
            day_span = date_div.find("span", class_="evenementJour") if date_div else None
            raw_day = day_span.get_text(" ", strip=True) if day_span else ""
            date_iso = _parse_date_to_iso(raw_day) or raw_day

            dd = dt.find_next_sibling("dd")
            venue = ""
            city = ""
            if dd:
                venue_div = dd.find("div", class_="evenementSalle")
                if venue_div:
                    location_text = venue_div.get_text(" ", strip=True)
                    venue, city = _parse_venue_city(location_text)

            rel_href = title_anchor.get("href", "")
            ticket_url = urljoin(url, rel_href) if rel_href else ""

            concerts.append(
                {
                    "source_id": source_id,
                    "raw_title": raw_title,
                    "bands": bands,
                    "date": date_iso,
                    "city": city,
                    "venue": venue,
                    "url": str(response.url),
                    "ticket_url": ticket_url,
                }
            )
        except Exception as exc:
            print(f"[WARN] Digitick event parsing failed for {source_id}: {exc}")
            continue

    return concerts


if __name__ == "__main__":
    test_url = "https://web.digitick.com/index-css5-garmonbozia-pg1.html"
    output = scrape_digitick_widget(test_url, source_id="garmonbozia-agenda")
    print(f"[INFO] {len(output)} concerts extraits")
    for item in output[:3]:
        print(item)
