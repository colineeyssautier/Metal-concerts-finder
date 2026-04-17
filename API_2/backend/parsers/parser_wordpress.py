import re
import json
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urljoin

import httpx
from bs4 import BeautifulSoup


HEADERS = {
    "User-Agent": "MetalFinderBot/1.0 (+https://metal-finder.online)",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "fr-FR,fr;q=0.9,en;q=0.8",
}


FRENCH_MONTHS = {
    "janvier": 1,
    "janv": 1,
    "fevrier": 2,
    "fevr": 2,
    "mars": 3,
    "avril": 4,
    "avr": 4,
    "mai": 5,
    "juin": 6,
    "juillet": 7,
    "juil": 7,
    "aout": 8,
    "septembre": 9,
    "sept": 9,
    "octobre": 10,
    "oct": 10,
    "novembre": 11,
    "nov": 11,
    "decembre": 12,
    "dec": 12,
}


def clean_band_names(raw_text: str) -> List[str]:
    if not raw_text:
        return []

    text = raw_text
    text = re.sub(r"(?i)\s*\((guest|support)\)\s*", " ", text)
    text = re.sub(r"\s*\([A-Z]{2,4}\)\s*", " ", text)
    text = re.sub(r"\s+", " ", text).strip()

    text = re.sub(r"\s*[+/]\s*", "|", text)
    text = re.sub(r"\s*,\s*", "|", text)

    items = [part.strip() for part in text.split("|") if part.strip()]

    result: List[str] = []
    seen = set()
    for band in items:
        key = band.lower()
        if key not in seen:
            seen.add(key)
            result.append(band)

    return result


def _parse_date_to_iso(raw_date: str) -> Optional[str]:
    """Convertit au mieux une date texte vers YYYY-MM-DD."""
    if not raw_date:
        return None

    raw_date = raw_date.strip().lower()
    raw_date = raw_date.replace("é", "e").replace("è", "e").replace("ê", "e")
    raw_date = raw_date.replace("à", "a").replace("â", "a")
    raw_date = raw_date.replace("î", "i").replace("ï", "i")
    raw_date = raw_date.replace("ô", "o")
    raw_date = raw_date.replace("ù", "u").replace("û", "u")
    raw_date = raw_date.replace("1er", "1")
    raw_date = re.sub(r"\s+", " ", raw_date)

    # Formats numériques fréquents: 14/04/2026, 14-04-2026, 2026-04-14
    m1 = re.search(r"(\d{1,2})[/-](\d{1,2})[/-](\d{2,4})", raw_date)
    if m1:
        day = int(m1.group(1))
        month = int(m1.group(2))
        year = int(m1.group(3))
        if year < 100:
            year += 2000
        try:
            return datetime(year, month, day).strftime("%Y-%m-%d")
        except ValueError:
            pass

    m2 = re.search(r"(\d{4})-(\d{1,2})-(\d{1,2})", raw_date)
    if m2:
        year = int(m2.group(1))
        month = int(m2.group(2))
        day = int(m2.group(3))
        try:
            return datetime(year, month, day).strftime("%Y-%m-%d")
        except ValueError:
            pass

    # Formats textuels français: 14 avril 2026 / 14 avr 2026
    month_pattern = "|".join(sorted(FRENCH_MONTHS.keys(), key=len, reverse=True))
    m3 = re.search(rf"\b(\d{{1,2}})\s+({month_pattern})\s+(\d{{2,4}})\b", raw_date)
    if m3:
        day = int(m3.group(1))
        month_name = m3.group(2)
        year = int(m3.group(3))
        if year < 100:
            year += 2000
        month = FRENCH_MONTHS.get(month_name)
        if month:
            try:
                return datetime(year, month, day).strftime("%Y-%m-%d")
            except ValueError:
                pass

    return None


def _as_list(value: Any) -> List[Any]:
    if isinstance(value, list):
        return value
    if value is None:
        return []
    return [value]


def _extract_jsonld_nodes(payload: Any) -> List[Dict[str, Any]]:
    nodes: List[Dict[str, Any]] = []

    def _walk(item: Any) -> None:
        if isinstance(item, list):
            for child in item:
                _walk(child)
            return
        if not isinstance(item, dict):
            return
        nodes.append(item)
        graph = item.get("@graph")
        if isinstance(graph, list):
            for child in graph:
                _walk(child)

    _walk(payload)
    return nodes


def _is_event_type(raw_type: Any) -> bool:
    for type_value in _as_list(raw_type):
        normalized = str(type_value or "").strip().lower()
        if normalized in {"event", "musicevent"}:
            return True
    return False


def _parse_jsonld_events(soup: BeautifulSoup, url: str, source_id: str) -> List[Dict]:
    concerts: List[Dict] = []

    for script in soup.find_all("script", attrs={"type": "application/ld+json"}):
        raw = script.string or script.get_text("", strip=True)
        if not raw:
            continue

        try:
            payload = json.loads(raw)
        except Exception:
            continue

        for item in _extract_jsonld_nodes(payload):
            try:
                if not _is_event_type(item.get("@type")):
                    continue

                raw_title = str(item.get("name") or "").strip()
                if not raw_title:
                    continue

                bands = clean_band_names(raw_title)

                date_value = str(item.get("startDate") or "").strip()
                if date_value:
                    # On conserve l'ISO natif, ou on enrichit si format date-only.
                    if "T" not in date_value and re.search(r"\d{4}-\d{2}-\d{2}", date_value):
                        date_value = f"{date_value}T20:00:00"
                    date_iso = date_value
                else:
                    # Plan B sur la date textuelle JSON
                    blob = json.dumps(item, ensure_ascii=False)
                    date_iso = _parse_date_to_iso(blob) or blob

                location = item.get("location") if isinstance(item.get("location"), dict) else {}
                venue = str(location.get("name") or "").strip()
                address = location.get("address") if isinstance(location.get("address"), dict) else {}
                city = str(address.get("addressLocality") or "").strip()

                ticket_url = str(item.get("url") or "").strip()
                if not ticket_url:
                    offers = item.get("offers")
                    if isinstance(offers, dict):
                        ticket_url = str(offers.get("url") or "").strip()
                    elif isinstance(offers, list):
                        for offer in offers:
                            if isinstance(offer, dict) and offer.get("url"):
                                ticket_url = str(offer.get("url") or "").strip()
                                break

                concerts.append(
                    {
                        "source_id": source_id,
                        "raw_title": raw_title,
                        "bands": bands,
                        "date": date_iso,
                        "city": city,
                        "venue": venue,
                        "url": url,
                        "ticket_url": ticket_url,
                    }
                )
            except Exception:
                continue

    return concerts


def _extract_title_node(container):
    # V1: tribe-events-list-event-title | V2: tribe-events-calendar-list__event-title
    title_node = container.find(class_=re.compile(r"tribe-events-list-event-title"))
    if title_node:
        return title_node
    return container.find(class_=re.compile(r"tribe-events-calendar-list__event-title"))


def _extract_date_text(container) -> str:
    date_node = container.find(class_=re.compile(r"tribe-event-schedule-details"))
    if date_node:
        return date_node.get_text(" ", strip=True)

    date_node = container.find(class_=re.compile(r"tribe-events-calendar-list__event-datetime"))
    if date_node:
        return date_node.get_text(" ", strip=True)

    return ""


def _extract_venue_and_city(container) -> Tuple[str, str]:
    venue_node = container.find(class_=re.compile(r"tribe-events-venue-details"))
    if not venue_node:
        return "", ""

    text = venue_node.get_text(" ", strip=True)
    if not text:
        return "", ""

    # Heuristique simple: "Salle, Ville"
    parts = [p.strip() for p in text.split(",") if p.strip()]
    if len(parts) >= 2:
        return parts[0], parts[-1]

    return text, ""


def scrape_wordpress_events(url: str, source_id: str) -> List[Dict]:
    """
    Scrape un agenda WordPress The Events Calendar.

    Retourne une liste de dicts avec exactement les clés:
    source_id, raw_title, bands, date, city, venue, url, ticket_url
    """
    try:
        with httpx.Client(headers=HEADERS, follow_redirects=True, timeout=20.0) as client:
            response = client.get(url)
            response.raise_for_status()
    except Exception as exc:
        print(f"[ERROR] WordPress events fetch failed for {source_id}: {exc}")
        return []

    soup = BeautifulSoup(response.text, "html.parser")

    # PRIORITE ABSOLUE: exploiter d'abord le JSON-LD Event/MusicEvent.
    jsonld_concerts = _parse_jsonld_events(soup, str(response.url), source_id)
    if jsonld_concerts:
        return jsonld_concerts

    # Plan B HTML: recherche multi-plugins WordPress.
    containers = soup.find_all(
        "div",
        class_=re.compile(r"\b(type-tribe_events|event-manager-event|em-event|post-event)\b"),
    )

    # Fallback plugin V2
    if not containers:
        containers = soup.find_all("div", class_=re.compile(r"\btribe-events-calendar-list__event-row\b"))

    concerts: List[Dict] = []

    for container in containers:
        try:
            title_node = _extract_title_node(container)
            raw_title = title_node.get_text(" ", strip=True) if title_node else ""
            if not raw_title:
                continue

            bands = clean_band_names(raw_title)

            date_text = _extract_date_text(container)
            date_iso = _parse_date_to_iso(date_text) or date_text

            venue, city = _extract_venue_and_city(container)

            ticket_url = ""
            if title_node:
                link_node = title_node.find("a", href=True)
                if link_node:
                    ticket_url = urljoin(url, link_node["href"])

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
            print(f"[WARN] Parsing event failed for {source_id}: {exc}")
            continue

    return concerts


if __name__ == "__main__":
    test_url = "https://example.com/events/"
    data = scrape_wordpress_events(test_url, source_id="example-source")
    print(f"[INFO] {len(data)} events parsed")
    for row in data[:3]:
        print(row)
