"""
Parser custom pour France Metal.
URL cible: https://france-metal.fr/agenda/

Stack: httpx + BeautifulSoup
"""

import re
import unicodedata
from datetime import datetime
from typing import Dict, List, Optional
from urllib.parse import urljoin, urlparse

import httpx
from bs4 import BeautifulSoup


HEADERS = {
    "User-Agent": "MetalFinderBot/1.0 (+https://metal-finder.online)",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "fr-FR,fr;q=0.9,en;q=0.8",
}

AGENDA_DOMAIN = "france-metal-agenda.com"
MAX_HTML_DETAIL_PAGES = 60
MONTHS_FR = {
    "jan": 1,
    "janv": 1,
    "janvier": 1,
    "fev": 2,
    "fevr": 2,
    "fevrier": 2,
    "mars": 3,
    "avr": 4,
    "avril": 4,
    "mai": 5,
    "juin": 6,
    "juil": 7,
    "juillet": 7,
    "aout": 8,
    "sept": 9,
    "septembre": 9,
    "oct": 10,
    "octobre": 10,
    "nov": 11,
    "novembre": 11,
    "dec": 12,
    "decembre": 12,
}
EVENT_LINK_BLACKLIST = (
    "/wp-content/",
    "/wp-json/",
    "/category/",
    "/tag/",
    "/author/",
    "/feed/",
    "/page/",
    "/a-propos",
    "/contact",
    "/jeux-concours",
)


def clean_band_names(raw_text: str) -> List[str]:
    """
    Nettoie une chaine brute de groupes:
    - retire la partie lieu apres "@"
    - retire les mentions guest/support/etc (insensible a la casse)
    - retire les pays entre parentheses
    - split sur + , /
    - supprime doublons en conservant l'ordre
    """
    if not raw_text:
        return []

    text = re.sub(r"\s*@\s*.*$", " ", raw_text)
    text = re.sub(r"(?i)\s*\([a-z\s]+\)\s*", " ", text)
    text = re.sub(r"\s*\([A-Z]{2,4}\)\s*", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    text = re.sub(r"\s*[+/]\s*", "|", text)
    text = re.sub(r"\s*,\s*", "|", text)

    candidates = [chunk.strip() for chunk in text.split("|") if chunk.strip()]

    unique_bands: List[str] = []
    seen = set()
    for band in candidates:
        key = band.lower()
        if key not in seen:
            unique_bands.append(band)
            seen.add(key)

    return unique_bands


def _normalize_text(value: str) -> str:
    text = unicodedata.normalize("NFKD", value or "")
    text = text.encode("ascii", "ignore").decode("ascii")
    return re.sub(r"\s+", " ", text).strip().lower()


def _parse_date_to_iso(raw_date: str) -> Optional[str]:
    """Essaye de convertir differentes dates FR en YYYY-MM-DD."""
    if not raw_date:
        return None

    text = str(raw_date).strip()

    match = re.search(r"(\d{4})-(\d{1,2})-(\d{1,2})", text)
    if match:
        year = int(match.group(1))
        month = int(match.group(2))
        day = int(match.group(3))
        try:
            return datetime(year, month, day).strftime("%Y-%m-%d")
        except ValueError:
            return None

    match = re.search(r"(\d{1,2})[\-/](\d{1,2})[\-/](\d{2,4})", text)
    if match:
        day = int(match.group(1))
        month = int(match.group(2))
        year = int(match.group(3))
        if year < 100:
            year += 2000
        try:
            return datetime(year, month, day).strftime("%Y-%m-%d")
        except ValueError:
            return None

    normalized = _normalize_text(text).replace(".", " ")
    match = re.search(r"\b(\d{1,2})\s+([a-z]+)\s+(\d{4})\b", normalized)
    if not match:
        return None

    day = int(match.group(1))
    month = MONTHS_FR.get(match.group(2))
    year = int(match.group(3))
    if not month:
        return None

    try:
        return datetime(year, month, day).strftime("%Y-%m-%d")
    except ValueError:
        return None


def _pick_first_text(root, selectors: List[tuple]) -> str:
    """Retourne le premier texte non vide trouve selon une liste de selecteurs."""
    for tag_name, class_name in selectors:
        node = root.find(tag_name, class_=class_name) if class_name else root.find(tag_name)
        if node:
            text = node.get_text(" ", strip=True)
            if text:
                return text
    return ""


def _is_agenda_host(url: str) -> bool:
    return AGENDA_DOMAIN in urlparse(url).netloc.lower()


def _extract_external_agenda_url(soup: BeautifulSoup, base_url: str) -> str:
    for link in soup.find_all("a", href=True):
        href = urljoin(base_url, link["href"].strip())
        text = link.get_text(" ", strip=True).lower()
        if AGENDA_DOMAIN in href.lower():
            if "agenda" in text or href.rstrip("/") == f"https://{AGENDA_DOMAIN}":
                return href
    return ""


def _to_agenda_listing_url(url: str) -> str:
    parsed = urlparse(url)
    if not parsed.scheme or not parsed.netloc:
        return url

    base = f"{parsed.scheme}://{parsed.netloc}"
    return f"{base}/agenda/"


def _extract_city_from_text(text: str) -> str:
    if not text:
        return ""

    match = re.search(r"\b\d{5}\s+([A-Za-zÀ-ÖØ-öø-ÿ' -]+)", text)
    if match:
        return match.group(1).strip(" ,-")

    match = re.search(r"@\s*([^()]+?)\s*\(\d{2,5}\)\s*$", text)
    if match:
        return match.group(1).strip(" ,-")

    return ""


def _extract_city_from_title(raw_title: str) -> str:
    return _extract_city_from_text(raw_title)


def _extract_location_text_from_html(root: BeautifulSoup) -> str:
    strings = [s.strip() for s in root.stripped_strings if s.strip()]

    for index, current in enumerate(strings):
        lowered = _normalize_text(current)
        if "lieu de l'evenement" in lowered or "lieu de l evenement" in lowered:
            if ":" in current:
                after_colon = current.split(":", 1)[1].strip()
                if after_colon and not after_colon.lower().startswith("http"):
                    return after_colon
            for candidate in strings[index + 1:index + 4]:
                if candidate and not candidate.lower().startswith("http"):
                    return candidate

    for candidate in strings:
        if re.search(r"\b\d{5}\b", candidate):
            return candidate

    return ""


def _parse_location_text(location_text: str, raw_title: str) -> tuple[str, str]:
    city = _extract_city_from_title(raw_title)
    if not location_text:
        return "France Metal Agenda", city or "France"

    normalized = (
        location_text.replace("\xa0", " ")
        .replace("–", " - ")
        .replace("—", " - ")
        .replace("−", " - ")
    )
    normalized = re.sub(r"\s+", " ", normalized).strip(" -")

    venue = normalized
    if " - " in normalized:
        venue, address = [part.strip() for part in normalized.split(" - ", 1)]
        if not city:
            city = _extract_city_from_text(address)
    elif not city:
        city = _extract_city_from_text(normalized)

    return venue or "France Metal Agenda", city or "France"


def _extract_ticket_url_from_html(root: BeautifulSoup, page_url: str) -> str:
    fallback = ""
    page_host = urlparse(page_url).netloc.lower()

    for link in root.find_all("a", href=True):
        href = urljoin(page_url, link["href"].strip())
        lower_href = href.lower()
        lower_text = f"{link.get_text(' ', strip=True)} {href}".lower()

        if any(lower_href.endswith(ext) for ext in (".jpg", ".jpeg", ".png", ".webp", ".gif", ".svg")):
            continue

        if re.search(
            r"(facebook\.com/(events|photo)|billetterie|ticket|shotgun|weezevent|yurplan|eventbrite|dice\.fm|seetickets|see\s*tickets)",
            lower_text,
        ):
            return href

        if urlparse(href).netloc.lower() != page_host and not fallback:
            fallback = href

    return fallback


def _build_concert(raw_title: str, date_value: str, venue: str, city: str, detail_url: str, ticket_url: str) -> Dict:
    band_source = re.sub(r"\s*@\s*.*$", "", raw_title).strip() or raw_title
    return {
        "source_id": "france-metal",
        "raw_title": raw_title,
        "bands": clean_band_names(band_source),
        "date": _parse_date_to_iso(date_value) or date_value,
        "city": city,
        "venue": venue,
        "url": detail_url,
        "source_url": detail_url,
        "ticket_url": ticket_url,
    }


def _extract_title_and_url_from_node(node, base_url: str) -> tuple[str, str]:
    title_node = None
    for selector in (
        ("h1", "entry-title"),
        ("h2", "entry-title"),
        ("h3", "entry-title"),
        ("h1", None),
        ("h2", None),
        ("h3", None),
    ):
        title_node = node.find(selector[0], class_=selector[1]) if selector[1] else node.find(selector[0])
        if title_node:
            break

    if not title_node:
        title_node = node.find("a", href=True)
    if not title_node:
        return "", ""

    raw_title = title_node.get_text(" ", strip=True)
    link_node = title_node.find("a", href=True) if title_node.name != "a" else title_node
    detail_url = urljoin(base_url, link_node["href"]) if link_node and link_node.get("href") else base_url
    return raw_title, detail_url


def _extract_date_text_from_node(node) -> str:
    for time_node in node.find_all("time", limit=3):
        value = time_node.get("datetime") or time_node.get_text(" ", strip=True)
        if value:
            return value

    meta_node = node.find(attrs={"class": re.compile(r"(date|posted-on|entry-date)", re.I)})
    if meta_node:
        return meta_node.get_text(" ", strip=True)

    text = node.get_text(" ", strip=True)
    match = re.search(
        r"(\d{4}-\d{2}-\d{2}|\d{1,2}[/-]\d{1,2}[/-]\d{2,4}|\d{1,2}\s+[A-Za-zÀ-ÖØ-öø-ÿ.]+\s+\d{4})",
        text,
    )
    return match.group(1) if match else ""


def _parse_listing_nodes(soup: BeautifulSoup, page_url: str) -> List[Dict]:
    selectors = (
        "article",
        "div.post",
        "div.type-post",
        "li.post",
        "li.event",
        "div.event",
    )

    nodes = []
    for selector in selectors:
        found = soup.select(selector)
        if found:
            nodes = found
            break

    concerts: List[Dict] = []
    for node in nodes:
        raw_title, detail_url = _extract_title_and_url_from_node(node, page_url)
        if not raw_title or ("@" not in raw_title and "festival" not in raw_title.lower()):
            continue

        location_text = _extract_location_text_from_html(node)
        venue, city = _parse_location_text(location_text, raw_title)
        ticket_url = _extract_ticket_url_from_html(node, detail_url)
        concerts.append(
            _build_concert(
                raw_title=raw_title,
                date_value=_extract_date_text_from_node(node),
                venue=venue,
                city=city,
                detail_url=detail_url,
                ticket_url=ticket_url,
            )
        )

    return concerts


def _looks_like_event_link(href: str, text: str, host: str) -> bool:
    parsed = urlparse(href)
    path = parsed.path.lower()

    if parsed.netloc.lower() != host:
        return False
    if not path or path in {"", "/"}:
        return False
    if any(segment in path for segment in EVENT_LINK_BLACKLIST):
        return False
    if any(path.endswith(ext) for ext in (".jpg", ".jpeg", ".png", ".webp", ".gif", ".svg", ".pdf")):
        return False

    lowered_text = text.lower()
    if "lire" == lowered_text.strip():
        return True

    return "@" in text or "festival" in lowered_text or "concert" in lowered_text


def _extract_event_links_from_page(soup: BeautifulSoup, page_url: str) -> List[str]:
    host = urlparse(page_url).netloc.lower()
    links: List[str] = []
    seen = set()

    scope = soup.find("main") or soup.find("body") or soup

    for anchor in scope.find_all("a", href=True):
        href = urljoin(page_url, anchor["href"].strip())
        text = anchor.get_text(" ", strip=True)
        if not _looks_like_event_link(href, text, host):
            continue
        if href in seen:
            continue
        seen.add(href)
        links.append(href)

    return links[:MAX_HTML_DETAIL_PAGES]


def _parse_detail_page(html: str, detail_url: str) -> Optional[Dict]:
    soup = BeautifulSoup(html, "html.parser")
    raw_title = _pick_first_text(
        soup,
        [
            ("h1", "entry-title"),
            ("h1", None),
            ("h2", "entry-title"),
            ("h2", None),
        ],
    )
    if not raw_title or ("@" not in raw_title and not re.search(r"\(\d{2,5}\)\s*$", raw_title)):
        return None

    content_root = soup.find("article") or soup.find("main") or soup
    location_text = _extract_location_text_from_html(content_root)
    venue, city = _parse_location_text(location_text, raw_title)
    ticket_url = _extract_ticket_url_from_html(content_root, detail_url)

    date_value = ""
    time_node = soup.find("time")
    if time_node:
        date_value = time_node.get("datetime") or time_node.get_text(" ", strip=True)
    if not date_value:
        meta_node = soup.find("meta", attrs={"property": "article:published_time"})
        if meta_node:
            date_value = str(meta_node.get("content") or "")

    return _build_concert(
        raw_title=raw_title,
        date_value=date_value,
        venue=venue,
        city=city,
        detail_url=detail_url,
        ticket_url=ticket_url,
    )


def _dedupe_concerts(concerts: List[Dict]) -> List[Dict]:
    deduped: List[Dict] = []
    seen = set()

    for concert in concerts:
        key = (
            concert.get("url") or concert.get("source_url") or "",
            concert.get("raw_title") or "",
            concert.get("date") or "",
        )
        if key in seen:
            continue
        seen.add(key)
        deduped.append(concert)

    return deduped


def scrape_france_metal(url: str) -> List[Dict]:
    """
    Scrape l'agenda France Metal et retourne une liste de concerts.

    Format de sortie strict (une entree par concert):
      - source_id: 'france-metal'
      - raw_title
      - bands
      - date
      - city
      - venue
      - url
    """
    try:
        with httpx.Client(headers=HEADERS, follow_redirects=True, timeout=20.0) as client:
            response = client.get(url)
            response.raise_for_status()

            page_url = str(response.url)
            soup = BeautifulSoup(response.text, "html.parser")

            agenda_url = page_url if _is_agenda_host(page_url) else _extract_external_agenda_url(soup, page_url)

            if agenda_url and _is_agenda_host(agenda_url):
                listing_url = _to_agenda_listing_url(agenda_url)
                response = client.get(listing_url)
                response.raise_for_status()
                page_url = str(response.url)
                soup = BeautifulSoup(response.text, "html.parser")

            concerts = _parse_listing_nodes(soup, page_url)
            if concerts:
                return _dedupe_concerts(concerts)

            detail_links = _extract_event_links_from_page(soup, page_url)
            concerts = []
            for detail_url in detail_links:
                try:
                    detail_response = client.get(detail_url)
                    detail_response.raise_for_status()
                    concert = _parse_detail_page(detail_response.text, str(detail_response.url))
                    if concert:
                        concerts.append(concert)
                except Exception as exc:
                    print(f"[WARN] Impossible de parser la page detail France Metal {detail_url}: {exc}")

            return _dedupe_concerts(concerts)
    except Exception as exc:
        print(f"[ERROR] France Metal fetch failed: {exc}")
        return []


if __name__ == "__main__":
    test_url = "https://france-metal.fr/agenda/"
    data = scrape_france_metal(test_url)
    print(f"[INFO] {len(data)} concerts extraits")
    for row in data[:5]:
        print(row)
