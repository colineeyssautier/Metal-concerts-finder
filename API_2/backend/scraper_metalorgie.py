import re
from datetime import datetime
from typing import Dict, List, Optional, Tuple
from urllib.parse import urljoin

import httpx
from bs4 import BeautifulSoup

from scraper_rss import detecter_genre_metal
from ticket_finder import HEADERS, find_ticket_link

DATE_PATTERNS = [
    re.compile(
        r"joueront\s+le\s+(?P<date>\d{2}/\d{2}/\d{4})\s+à\s+(?P<city>[^().]+?)\s+\((?P<venue>[^)]+)\)",
        re.IGNORECASE,
    ),
    re.compile(
        r"joueront\s+à\s+(?P<city>[^().]+?)\s+\((?P<venue>[^)]+)\)\s+le\s+(?P<date>\d{2}/\d{2}/\d{4})",
        re.IGNORECASE,
    ),
    re.compile(
        r"sera\s+le\s+(?P<date>\d{2}/\d{2}/\d{4})\s+à\s+(?P<city>[^().]+?)\s+\((?P<venue>[^)]+)\)",
        re.IGNORECASE,
    ),
    re.compile(
        r"sera\s+à\s+(?P<city>[^().]+?)\s+\((?P<venue>[^)]+)\)\s+le\s+(?P<date>\d{2}/\d{2}/\d{4})",
        re.IGNORECASE,
    ),
]


def _normalize_whitespace(value: str) -> str:
    return " ".join((value or "").split())


def _date_to_iso(raw_date: str) -> Optional[str]:
    try:
        parsed = datetime.strptime(raw_date, "%d/%m/%Y")
        return parsed.replace(hour=20, minute=0, second=0).isoformat()
    except ValueError:
        return None


def _extract_location(text: str) -> Tuple[Optional[str], Optional[str], Optional[str]]:
    for pattern in DATE_PATTERNS:
        match = pattern.search(text)
        if not match:
            continue

        city = _normalize_whitespace(match.group("city"))
        venue = _normalize_whitespace(match.group("venue"))
        city = re.sub(r"\s+-\s+\d{2}$", "", city)
        return _date_to_iso(match.group("date")), city, venue

    return None, None, None


def _extract_groups(item) -> List[str]:
    groups: List[str] = []
    for band in item.select("strong.band-name"):
        name = _normalize_whitespace(band.get_text(" ", strip=True))
        if name and name not in groups:
            groups.append(name)

    if groups:
        return groups

    title_tag = item.select_one(".news__item__title")
    title = _normalize_whitespace(title_tag.get_text(" ", strip=True)) if title_tag else ""
    return [title] if title else []


def _extract_source_url(item, page_url: str) -> str:
    for selector in ["a.news__item__link", "a.news__item__img", "p a"]:
        anchor = item.select_one(selector)
        if anchor and anchor.get("href"):
            return urljoin(page_url, anchor["href"])
    return page_url


def _looks_like_metal_concert(text: str) -> bool:
    lowered = text.lower()
    has_date = bool(re.search(r"\b\d{2}/\d{2}/\d{4}\b", lowered))
    has_concert_signal = any(
        keyword in lowered
        for keyword in ["joueront", "jouera", "sera", "concert", "event fb", "billetterie", "places"]
    )
    return has_date and has_concert_signal and detecter_genre_metal(text, text)


def scrape_metalorgie_page(url: str) -> List[Dict]:
    page_url = url.rstrip("/") or "https://www.metalorgie.com"

    with httpx.Client(headers=HEADERS, follow_redirects=True, timeout=20.0) as client:
        response = client.get(page_url)
        if response.status_code == 404:
            response = client.get("https://www.metalorgie.com/")
        response.raise_for_status()
        html = response.text

        soup = BeautifulSoup(html, "html.parser")
        concerts: List[Dict] = []

        for item in soup.select("li.news__item"):
            text = _normalize_whitespace(item.get_text(" ", strip=True))
            if not _looks_like_metal_concert(text):
                continue

            date_iso, city, venue = _extract_location(text)
            groups = _extract_groups(item)
            if not date_iso or not city or not groups:
                continue

            # Niveau 1 : URL de l'article Metalorgie
            detail_url = _extract_source_url(item, str(response.url))

            # Niveau 2 : chercher le lien de billetterie sur la fiche article
            group_label = " + ".join(groups)
            print(f"    [->] Deep scrape : {group_label} ({detail_url})")
            ticket_url = find_ticket_link(detail_url, client=client, sleep_sec=1.0)

            concerts.append(
                {
                    "groupe": group_label,
                    "ville": city,
                    "date": date_iso,
                    "genre": ["metal"],
                    "lieu": venue or "Metalorgie",
                    "source": "metalorgie-concerts",
                    "source_url": ticket_url,
                }
            )

    return concerts