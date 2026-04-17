"""
Parser pour Garmonbozia via Digitick.
URL: https://web.digitick.com/index-css5-garmonbozia-pg1.html

Extraction des concerts à partir de divs avec classes standardisées:
- evenementDate, evenementSalle, evenementInfoArtists, etc.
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
    Nettoie une chaîne de noms de groupes en:
    1. Supprimant les mentions (GUEST), (SUPPORT), etc.
    2. Supprimant les pays entre parenthèses
    3. Splitant sur +, , ou /
    4. Retournant une liste propre de noms

    Args:
        raw_text: Chaîne brute contenant les noms des groupes

    Returns:
        Liste de noms de groupes nettoyés
    """
    if not raw_text:
        return []

    # Supprimer les mentions (GUEST), (SUPPORT), (HEADLINER), etc.
    text = re.sub(r'(?i)\s*\([a-z\s]+\)\s*', ' ', raw_text)
    # Supprimer les pays entre parenthèses (ex: (USA), (FR), (UK))
    text = re.sub(r'\s*\([A-Z]{2}\)\s*', ' ', text)

    # Normaliser les espaces multiples
    text = re.sub(r'\s+', ' ', text).strip()

    # Splitter sur +, / ou , (et gérer les variantes avec espaces)
    # Utiliser | (pipe) comme séparateur temporaire pour unifier
    text = re.sub(r'\s*[+/]\s*', '|', text)
    text = re.sub(r'\s*,\s*', '|', text)

    # Splitter et nettoyer
    bands = [b.strip() for b in text.split('|') if b.strip()]

    # Supprimer les doublons tout en gardant l'ordre
    seen = set()
    result = []
    for band in bands:
        if band and band.lower() not in seen:
            seen.add(band.lower())
            result.append(band)

    return result


def _parse_venue_and_city(venue_text: str) -> Tuple[str, str]:
    """
    Parse le texte du div evenementSalle au format:
    "Le Backstage by the Mill- Paris-75018Paris"
    ou
    "Salle - VILLE"
    
    Retourne (venue, city)
    """
    if not venue_text:
        return "Garmonbozia", "France"

    # Premier split sur le tiret principal
    if ' - ' in venue_text:
        parts = venue_text.split(' - ', 1)
        venue = parts[0].strip()
        rest = parts[1].strip() if len(parts) > 1 else ""
    elif '-' in venue_text:
        parts = venue_text.split('-', 1)
        venue = parts[0].strip()
        rest = parts[1].strip() if len(parts) > 1 else ""
    else:
        return venue_text.strip(), "France"

    # Extraire la ville depuis 'rest'
    # Format possible: "Paris-75018Paris" ou "Paris" ou "PARIS, France"
    # Prendre avant le premier code postal (5 chiffres)
    postal_match = re.search(r'(?:^|[^\d])(\d{5})', rest)
    if postal_match:
        # Prendre tout ce qui vient avant le code postal
        city = rest[:postal_match.start()].strip().rstrip(':').strip()
    else:
        # Pas de code postal, prendre la première partie ou tout
        city_parts = re.split(r'[,;]', rest)
        city = city_parts[0].strip() if city_parts else ""

    # Nettoyer la ville
    city = re.sub(r'\s+\d{3}\d*$', '', city).strip()  # Enlever les codes postaux à la fin

    return venue or "Garmonbozia", city or "France"


def _parse_date(date_str: str) -> Optional[str]:
    """
    Parse une date au format DD/MM/YYYY et retourne YYYY-MM-DD
    ou None si le parse échoue.
    """
    if not date_str:
        return None

    # Extraire la date au format DD/MM/YYYY
    match = re.search(r'(\d{1,2})/(\d{1,2})/(\d{4})', date_str)
    if not match:
        return None

    try:
        day, month, year = int(match.group(1)), int(match.group(2)), int(match.group(3))
        dt = datetime(year, month, day)
        return dt.strftime('%Y-%m-%d')
    except ValueError:
        return None


def scrape_garmonbozia_digitick(url: str) -> List[Dict]:
    """
    Scrape la page Garmonbozia sur Digitick et extrait les concerts.

    Structure HTML: <dl> contenant <dt> (titre + date + image) et <dd> (détails détaillés)
    La salle et la ville sont dans <div class="evenementSalle"> à l'intérieur de la <dd>

    Retourne une liste de dictionnaires avec:
    - source_id: "garmonbozia"
    - raw_title: titre brut de l'affiche
    - bands: liste nettoyée des noms de groupes
    - date: date au format YYYY-MM-DD
    - city: ville du concert
    - venue: salle du concert
    - url: URL de la page

    Args:
        url: URL de la page Digitick Garmonbozia

    Returns:
        Liste de dictionnaires de concerts
    """
    try:
        with httpx.Client(headers=HEADERS, follow_redirects=True, timeout=20.0) as client:
            response = client.get(url)
            response.raise_for_status()
    except Exception as e:
        print(f"[ERROR] Garmonbozia Digitick fetch failed: {e}")
        return []

    soup = BeautifulSoup(response.text, 'html.parser')
    concerts: List[Dict] = []

    # Chercher tous les dt (definition term = en-tête de concert)
    dt_elements = soup.find_all('dt')

    for dt in dt_elements:
        # 1. Extraire le titre/nom des groupes depuis le lien <a class="evenementNom">
        nom_link = dt.find('a', class_='evenementNom')
        if not nom_link:
            continue
        artists_text = nom_link.get_text(strip=True)
        detail_url = urljoin(str(response.url), nom_link.get('href', '')) if nom_link.get('href') else str(response.url)
        bands = clean_band_names(artists_text)
        if not bands:
            continue

        # 2. Extraire la date
        date_div = dt.find('div', class_='evenementDate')
        if not date_div:
            continue
        jour_span = date_div.find('span', class_='evenementJour')
        raw_date = jour_span.get_text(strip=True) if jour_span else ""
        date_iso = _parse_date(raw_date)

        if not date_iso:
            continue

        # 3. Chercher la dd suivante pour les détails (salle, ville)
        dd = dt.find_next('dd')
        venue = "Garmonbozia"
        city = "France"

        if dd:
            # Chercher le div avec classe evenementSalle dans la dd
            salle_div = dd.find('div', class_='evenementSalle')
            if salle_div:
                salle_text = salle_div.get_text(strip=True)
                venue, city = _parse_venue_and_city(salle_text)

        # Créer le titre brut
        raw_title = f"{' / '.join(bands[:3])} - {raw_date}"

        # Ajouter le concert à la liste
        concerts.append({
            'source_id': 'garmonbozia',
            'raw_title': raw_title,
            'bands': bands,
            'date': date_iso,
            'city': city,
            'venue': venue,
            'url': detail_url,
            'source_url': detail_url,
        })

    return concerts


if __name__ == "__main__":
    # Test simple
    test_url = "https://web.digitick.com/index-css5-garmonbozia-pg1.html"
    results = scrape_garmonbozia_digitick(test_url)
    print(f"[SUCCESS] {len(results)} concerts extraits\n")
    for concert in results[:5]:
        print(concert)
