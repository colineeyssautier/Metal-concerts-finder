import requests
from bs4 import BeautifulSoup
from geopy.geocoders import Nominatim
from datetime import datetime
import time
import random
import logging
from collections import Counter
from sqlalchemy.exc import IntegrityError

# Import scrapers
from scraper_setlistfm import detecter_genre_metal, scraper_setlistfm_par_zone_geographique, scraper_setlistfm_avance
from metrics import (
    log_concert_inserted,
    log_concert_rejected,
    log_concert_skipped,
    log_scraping_error,
)
from geo_constants import is_in_france_bounds
from database import SessionLocal, ensure_database_schema
import models
from scraping_diagnostic import ScrapingDiagnostic

# --- CONFIGURATION ---
API_URL = "http://127.0.0.1:8000/api/data/update"
API_KEY = "changeme"  # Doit être la même que dans main.py

# On initialise le géocodeur (l'outil cartographique) [cite: 81]
geolocator = Nominatim(user_agent="metal_concert_scraper_v1")
CITY_COORDINATES_CACHE = {}
_ARTIST_IMAGE_CACHE: dict = {}
logger = logging.getLogger(__name__)


def fetch_artist_image(band_name: str) -> str | None:
    """Cherche l'image d'un artiste via l'API Deezer (gratuite, sans clé).
    Retourne l'URL de l'image 250x250, ou None si introuvable.
    Résultats mis en cache en mémoire pour éviter les appels redondants."""
    if not band_name:
        return None
    cache_key = band_name.strip().lower()
    if cache_key in _ARTIST_IMAGE_CACHE:
        return _ARTIST_IMAGE_CACHE[cache_key]
    try:
        time.sleep(0.3)
        resp = requests.get(
            "https://api.deezer.com/search/artist",
            params={"q": band_name, "limit": 1},
            timeout=5,
        )
        if resp.status_code == 200:
            data = resp.json().get("data", [])
            if data:
                url = data[0].get("picture_medium") or data[0].get("picture")
                _ARTIST_IMAGE_CACHE[cache_key] = url
                return url
    except Exception as e:
        logger.debug("fetch_artist_image failed for %s: %s", band_name, e)
    _ARTIST_IMAGE_CACHE[cache_key] = None
    return None

BANDSINTOWN_ARTISTS = [
    "Gojira", "Architects", "Parkway Drive", "Lorna Shore", "Spiritbox",
    "While She Sleeps", "Knocked Loose", "Thy Art Is Murder", "Fit For An Autopsy",
    "Jinjer", "Veil of Maya", "Born of Osiris", "Northlane", "Polaris",
    "The Ghost Inside", "Wage War", "Currents", "Invent Animate", "Silent Planet",
    "Erra", "After The Burial", "Make Them Suffer", "Periphery", "Meshuggah",
    "Trivium", "Amon Amarth", "Behemoth", "Opeth", "Mastodon", "In Flames",
    "Dark Tranquillity", "At The Gates", "Kreator", "Heaven Shall Burn", "Bleed From Within",
    "Bury Tomorrow", "Whitechapel", "Carnifex", "Chelsea Grin", "Signs of the Swarm",
    "Electric Callboy", "Sabaton", "Blind Guardian", "Nightwish", "Within Temptation",
    "Epica", "Powerwolf", "Amorphis", "Orbit Culture", "Fit For A King",
    "August Burns Red", "Miss May I", "Unearth", "As I Lay Dying", "Killswitch Engage",
    "Lamb of God", "Machine Head", "Testament", "Exodus", "Sepultura"
]

SONGKICK_FRANCE_TARGETS = [
    {"city": "Paris", "url": "https://www.songkick.com/metro-areas/28909-france-paris"},
    {"city": "Lyon", "url": "https://www.songkick.com/metro-areas/28889-france-lyon"},
    {"city": "Toulouse", "url": "https://www.songkick.com/metro-areas/28930-france-toulouse"},
]

# Ciblage explicite pour augmenter le volume utile sans ouvrir trop large.
EXTRA_ACCEPTED_GENRE_TOKENS = {
    "hard rock",
    "hardrock",
    "heavy rock",
    "heavy psych",
}

EXTRA_ACCEPTED_TRIBUTE_ARTISTS = {
    "slipknot",
    "system of a down",
    "soad",
    "machine head",
}

# Canonicalisation : token brut (minuscules) → format stocké en DB
GENRE_CANONICAL: dict = {
    # nu-metal
    "nu metal":              "nu-metal",
    "nu-metal":              "nu-metal",
    "nü-metal":              "nu-metal",
    "nü metal":              "nu-metal",
    "rap metal":             "nu-metal",
    # metalcore
    "metalcore":             "metalcore",
    "melodic metalcore":     "metalcore",
    # deathcore
    "deathcore":             "deathcore",
    # hardcore / post-hardcore
    "hardcore":              "hardcore",
    "post-hardcore":         "hardcore",
    "post hardcore":         "hardcore",
    "beatdown hardcore":     "hardcore",
    # death metal
    "death metal":           "death-metal",
    "melodic death metal":   "death-metal",
    "technical death metal": "death-metal",
    "brutal death metal":    "death-metal",
    "melodic death":         "death-metal",
    # black metal
    "black metal":           "black-metal",
    "atmospheric black metal": "black-metal",
    "raw black metal":       "black-metal",
    "symphonic black metal": "symphonic-metal",
    # doom / sludge / stoner
    "doom metal":            "doom-metal",
    "sludge metal":          "doom-metal",
    "stoner metal":          "doom-metal",
    "funeral doom":          "doom-metal",
    "doom":                  "doom-metal",
    "stoner":                "doom-metal",
    "sludge":                "doom-metal",
    "doom rock":             "doom-metal",
    # thrash
    "thrash metal":          "thrash-metal",
    "thrash":                "thrash-metal",
    "bay area thrash":       "thrash-metal",
    "crossover thrash":      "thrash-metal",
    # progressive
    "progressive metal":     "progressive-metal",
    "prog metal":            "progressive-metal",
    "technical metal":       "progressive-metal",
    "tech metal":            "progressive-metal",
    # folk / viking / pagan
    "folk metal":            "folk-metal",
    "viking metal":          "folk-metal",
    "pagan metal":           "folk-metal",
    "celtic metal":          "folk-metal",
    # symphonic
    "symphonic metal":       "symphonic-metal",
    # gothic
    "gothic metal":          "gothic-metal",
    # industrial
    "industrial metal":      "industrial-metal",
    # power / speed
    "power metal":           "power-metal",
    "speed metal":           "power-metal",
    # heavy / classic
    "heavy metal":           "heavy-metal",
    "nwobhm":                "heavy-metal",
    "traditional metal":     "heavy-metal",
    # alternative
    "alternative metal":     "alternative-metal",
    "alt-metal":             "alternative-metal",
    "alternative-metal":     "alternative-metal",
    # djent
    "djent":                 "djent",
    # grindcore / powerviolence
    "grindcore":             "grindcore",
    "goregrind":             "grindcore",
    "powerviolence":         "grindcore",
    # crossover (thrash/punk)
    "crossover":             "thrash-metal",
    # mathcore
    "mathcore":              "mathcore",
    "math core":             "mathcore",
    # hard rock
    "hard rock":             "hard-rock",
    "hard-rock":             "hard-rock",
    "heavy rock":            "hard-rock",
    "heavy psych":           "hard-rock",
    # glam / sleaze
    "glam metal":            "heavy-metal",
    "glam":                  "heavy-metal",
    "sleaze rock":           "hard-rock",
    # black-death composite
    "black death":           "black-metal",
    "blackened death":       "death-metal",
    "blackened":             "black-metal",
    # générique
    "metal":                 "metal",
}

# Ensemble des genres canoniques reconnus comme "métal confirmé"
SPECIFIC_METAL_GENRES = {
    "metal",
    "metalcore", "deathcore", "hardcore", "death-metal", "black-metal",
    "doom-metal", "thrash-metal", "progressive-metal", "folk-metal",
    "symphonic-metal", "gothic-metal", "industrial-metal", "nu-metal",
    "power-metal", "heavy-metal", "alternative-metal", "djent",
    "grindcore", "mathcore",
}


def _canonicalize_genre_tokens(genre_tokens: list) -> list:
    """Convertit les tokens bruts (ex: 'Nu Metal') en format canonique (ex: 'nu-metal').
    Gère aussi les tokens composés comme 'nu metal indus' en cherchant la sous-chaîne la plus longue."""
    # Tri décroissant par longueur pour prioriser les clés les plus spécifiques
    _sorted_keys = sorted(GENRE_CANONICAL.keys(), key=len, reverse=True)
    result = []
    for t in genre_tokens:
        key = t.lower().strip()
        if key in GENRE_CANONICAL:
            result.append(GENRE_CANONICAL[key])
        else:
            # Recherche de la sous-chaîne canonique la plus longue dans le token
            matched = None
            for canonical_key in _sorted_keys:
                if canonical_key in key:
                    matched = GENRE_CANONICAL[canonical_key]
                    break
            result.append(matched if matched else key)
    return list(set(result))


def parse_concert_datetime(date_value):
    """Parse plusieurs formats de date et retourne un datetime valide ou None."""
    if not date_value:
        return None

    # Format ISO (avec ou sans timezone)
    try:
        dt = datetime.fromisoformat(str(date_value).replace('Z', '+00:00'))
        if dt.tzinfo is not None:
            dt = dt.replace(tzinfo=None)
        return dt
    except (TypeError, ValueError):
        pass

    # Format setlist.fm: dd-MM-yyyy
    try:
        dt = datetime.strptime(str(date_value), "%d-%m-%Y")
        return dt.replace(hour=20, minute=0, second=0)
    except (TypeError, ValueError):
        return None


def _normalize_genre_values(raw_value):
    if isinstance(raw_value, list):
        return [str(item).strip() for item in raw_value if str(item).strip()]
    if raw_value is None:
        return []
    normalized = str(raw_value).strip()
    return [normalized] if normalized else []


def _split_genre_tokens(genre_values):
    tokens = []
    for value in genre_values:
        normalized = str(value or "").strip().lower()
        if not normalized:
            continue
        # Split on comma, pipe, and slash (e.g. "GRINDCORE / POWERVIOLENCE")
        parts = [part.strip() for part in normalized.replace("|", ",").replace("/", ",").split(",") if part.strip()]
        if parts:
            tokens.extend(parts)
        else:
            tokens.append(normalized)
    return tokens


def _resolve_metal_genres(item):
    group_name = str(item.get("groupe") or item.get("groupe_nom") or "").strip()
    genre_values = _normalize_genre_values(item.get("genre") or item.get("subgenre"))
    genre_tokens = _split_genre_tokens(genre_values)
    canonical_tokens = _canonicalize_genre_tokens(genre_tokens)

    # 1. Genres spécifiques hard/heavy rock autorisés (vérification sur tokens bruts ET canoniques)
    if (any(token in EXTRA_ACCEPTED_GENRE_TOKENS for token in genre_tokens) or
            any(ct == "hard-rock" for ct in canonical_tokens)):
        return ["hard-rock"], True, "Matched targeted allowlist genre (hard/heavy rock)"

    # 2. Tribute explicite à un artiste metal
    for token in genre_tokens:
        if "tribute to" not in token:
            continue
        if any(artist in token for artist in EXTRA_ACCEPTED_TRIBUTE_ARTISTS):
            return ["metal-tribute"], True, "Matched targeted allowlist tribute to a metal artist"

    # 3. Genre explicitement spécifique — on travaille sur les tokens canoniques
    # pour éviter les faux négatifs dus aux espaces/tirets (ex: "nu metal" vs "nu-metal")
    specific_canonical = [t for t in canonical_tokens if t in SPECIFIC_METAL_GENRES]
    if specific_canonical:
        # On ajoute "metal" si l'artiste n'a que des sous-genres trop nichés (ex: mathcore sans "metal")
        genres_out = list(set(specific_canonical))
        return genres_out, True, f"Matched specific metal genre: {', '.join(genres_out)}"

    # 4. Détection par nom d'artiste + description (sans les genre_values dans le haystack
    # pour éviter les faux positifs du genre par défaut "metal")
    description_parts = [
        str(item.get("description") or "").strip(),
        str(item.get("summary") or "").strip(),
        str(item.get("raw_text") or "").strip(),
    ]
    detection_haystack = " ".join([group_name] + [v for v in description_parts if v]).lower()

    detected = detecter_genre_metal(group_name or detection_haystack, detection_haystack)
    if detected:
        # Canonicaliser aussi les genres détectés par la fonction de setlistfm
        canonical_detected = _canonicalize_genre_tokens(detected)
        return canonical_detected or detected, True, f"Matched metal filter on artist name/description: {', '.join(detected)}"

    return [], False, f"Artist '{group_name}' did not match metal filter (genre: {genre_values})"

def get_coordinates(ville):
    """Transforme un nom de ville en latitude/longitude [cite: 107]"""
    if not ville:
        return None, None

    cache_key = ville.strip().lower()
    if cache_key in CITY_COORDINATES_CACHE:
        return CITY_COORDINATES_CACHE[cache_key]

    db = SessionLocal()
    try:
        cached = db.query(models.GeocodeCache).filter(
            models.GeocodeCache.city_query == cache_key
        ).first()
        if cached:
            coords = (cached.latitude, cached.longitude)
            if is_in_france_bounds(*coords):
                CITY_COORDINATES_CACHE[cache_key] = coords
                return coords
            print(f"[WARN] Cache DB ignore hors bornes France pour {ville}: ({coords[0]:.3f}, {coords[1]:.3f})")
    except Exception as e:
        print(f"[WARN] Erreur lecture cache geocodage pour {ville}: {e}")
        logger.exception("Geocode cache read failed for %s", ville)
    finally:
        db.close()

    location = None
    for attempt in range(3):
        try:
            time.sleep(1 + attempt * 5)
            location = geolocator.geocode(
                f"{ville}, France",
                country_codes="fr",
                addressdetails=True,
                timeout=10
            )
            if not location:
                location = geolocator.geocode(
                    ville,
                    country_codes="fr",
                    addressdetails=True,
                    timeout=10
                )
            break
        except Exception as e:
            if "429" in str(e) and attempt < 2:
                wait = 15 + attempt * 15
                print(f"[WARN] Nominatim 429 pour {ville}, retry {attempt + 1}/3 dans {wait}s...")
                time.sleep(wait)
                continue
            print(f"[WARN] Erreur de geocodage pour {ville}: {e}")
            logger.exception("Geocoding failed for %s", ville)
            return None, None

    if location:
        raw_address = location.raw.get("address", {}) if hasattr(location, "raw") else {}
        country_code = str(raw_address.get("country_code", "")).lower()
        if country_code and country_code != "fr":
            print(f"[WARN] Resultat Nominatim rejete hors France pour {ville}: {country_code}")
            return None, None

        coords = (location.latitude, location.longitude)
        if not is_in_france_bounds(*coords):
            print(f"[WARN] Resultat Nominatim rejete hors bornes France pour {ville}: ({coords[0]:.3f}, {coords[1]:.3f})")
            return None, None

        db = SessionLocal()
        try:
            cached = db.query(models.GeocodeCache).filter(
                models.GeocodeCache.city_query == cache_key
            ).first()
            if cached:
                cached.latitude = coords[0]
                cached.longitude = coords[1]
                cached.display_name = getattr(location, "address", ville)
                cached.cached_at = datetime.now()
            else:
                db.add(models.GeocodeCache(
                    city_query=cache_key,
                    latitude=coords[0],
                    longitude=coords[1],
                    display_name=getattr(location, "address", ville),
                    cached_at=datetime.now()
                ))
            db.commit()
        except IntegrityError:
            db.rollback()
        except Exception as e:
            db.rollback()
            print(f"[WARN] Erreur ecriture cache geocodage pour {ville}: {e}")
            logger.exception("Geocode cache write failed for %s", ville)
        finally:
            db.close()

        CITY_COORDINATES_CACHE[cache_key] = coords
        return coords
    return None, None


def resolve_collection_coordinates(ville, source, latitude=None, longitude=None):
    """Résout et valide la localisation France dès la collecte."""
    if latitude is not None and longitude is not None:
        try:
            lat = float(latitude)
            lon = float(longitude)
        except (TypeError, ValueError):
            print(f"[SKIP:{source}] Coordonnées invalides pour {ville}: {latitude}, {longitude}")
            return None, None

        if not is_in_france_bounds(lat, lon):
            print(f"[SKIP:{source}] Hors France pendant la collecte: {ville} ({lat:.3f}, {lon:.3f})")
            return None, None
        return lat, lon

    lat, lon = get_coordinates(ville)
    if lat is None or lon is None:
        print(f"[SKIP:{source}] Impossible de résoudre la ville pendant la collecte: {ville}")
        return None, None

    if not is_in_france_bounds(lat, lon):
        print(f"[SKIP:{source}] Hors France pendant la collecte: {ville} ({lat:.3f}, {lon:.3f})")
        return None, None

    return lat, lon

def inserer_directement_en_base(concert_data, source="unknown", diagnostic=None, raw_item=None):
    """Insère directement dans la base SQLite sans passer par l'API"""
    db = None
    try:
        ensure_database_schema()
        db = SessionLocal()
        
        # Check if concert already exists (same band, city, and date)
        existing = db.query(models.ConcertDB).filter(
            models.ConcertDB.groupe_nom == concert_data['groupe_nom'],
            models.ConcertDB.lieu_ville == concert_data['lieu_ville'],
            models.ConcertDB.date_concert == concert_data['date_concert']
        ).first()
        
        if existing:
            duplicate_reason = (
                f"Concert already exists in DB for {concert_data['lieu_ville']} "
                f"on {concert_data['date_concert']}"
            )
            if diagnostic is not None:
                diagnostic.record_duplicate(raw_item or concert_data, duplicate_reason)
            log_concert_rejected(
                source=source,
                rejection_code="duplicate_concert",
                concert_group=concert_data['groupe_nom'],
                concert_city=concert_data['lieu_ville'],
                concert_date=str(concert_data['date_concert']),
                details=duplicate_reason,
            )
            return False
        
        # Créer l'objet concert
        db_payload = {**concert_data, "source": source}
        db_concert = models.ConcertDB(**db_payload)
        
        # Sauvegarder
        db.add(db_concert)
        db.commit()
        db.refresh(db_concert)
        
        print(f"[SUCCESS] {concert_data['groupe_nom']} added (ID: {db_concert.id})")
        
        # Log insertion success
        log_concert_inserted(
            source=source,
            concert_group=concert_data['groupe_nom'],
            concert_city=concert_data['lieu_ville'],
            concert_date=str(concert_data['date_concert']),
            latitude=concert_data['lieu_lat'],
            longitude=concert_data['lieu_lon'],
        )
        if diagnostic is not None:
            diagnostic.record_inserted()
        
        return True
    except Exception as e:
        if db is not None:
            db.rollback()
        logger.exception(
            "Database insert failed for %s in %s at %s",
            concert_data.get("groupe_nom"),
            concert_data.get("lieu_ville"),
            concert_data.get("date_concert"),
        )
        
        log_scraping_error(
            source=source,
            error="Database insert failed",
            details=str(e),
        )
        raise
    finally:
        if db is not None:
            db.close()

# --- LA PARTIE "INTELLIGENCE" (SCRAPING) ---
def scraper_songkick():
    """Scrape les concerts metal depuis des pages Songkick France-only."""
    concerts_trouves = []

    genres_metal = ["metal", "metalcore", "death metal", "black metal", "heavy metal", 
                    "doom metal", "thrash metal", "progressive metal", "deathcore"]

    for target in SONGKICK_FRANCE_TARGETS:
        target_city = target["city"]
        url = target["url"]
        try:
            target_lat, target_lon = resolve_collection_coordinates(target_city, "songkick-seed")
            if target_lat is None or target_lon is None:
                print(f"[WARN] Seed Songkick ignore hors France ou non resolu: {target_city}")
                continue

            print(f"[SONGKICK] Scraping France: {target_city} ({url})")
            headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'}
            response = requests.get(url, headers=headers, timeout=10)
            
            if response.status_code != 200:
                print(f"[WARN] Erreur {response.status_code} pour {url}")
                continue
                
            soup = BeautifulSoup(response.text, 'html.parser')
            
            # Recherche des événements
            events = soup.find_all('li', class_='event-listing')
            
            for event in events[:5]:  # Limiter à 5 concerts par ville
                try:
                    # Extraction du nom du groupe
                    nom_groupe = event.find('strong', class_='summary').text.strip()
                    
                    # Vérifier si c'est un concert metal
                    nom_lower = nom_groupe.lower()
                    if not any(genre in nom_lower for genre in ["arch", "metal", "core", "death", "gore", "doom", "slayer"]):
                        continue
                    
                    # Extraction de la ville
                    venue = event.find('span', class_='venue-name')
                    venue_name = venue.text.strip() if venue else "Salle inconnue"
                    ville = target_city
                    
                    # Extraction de la date
                    date_elem = event.find('time')
                    date_str = date_elem.get('datetime') if date_elem else None
                    
                    if not date_str:
                        continue
                    
                    # Déterminer le genre
                    genre_detecte = ["metal"]
                    for genre in genres_metal:
                        if genre.replace(" ", "") in nom_lower.replace(" ", ""):
                            genre_detecte = [genre.replace(" ", "-")]
                            break
                    
                    parsed_date = parse_concert_datetime(date_str)
                    if not parsed_date or parsed_date < datetime.now():
                        continue

                    concerts_trouves.append({
                        "groupe": nom_groupe,
                        "ville": ville,
                        "date": date_str,
                        "genre": genre_detecte,
                        "source": "songkick",
                        "lieu_lat": target_lat,
                        "lieu_lon": target_lon,
                    })
                    print(f"[OK] Trouve: {nom_groupe} a {venue_name} ({ville})")
                    
                except Exception as e:
                    print(f"[WARN] Erreur parsing evenement: {e}")
                    logger.exception("Songkick event parsing failed for %s (%s)", target_city, url)
                    continue
            
            time.sleep(2)  # Pause entre les requêtes
            
        except Exception as e:
            print(f"[ERROR] Erreur scraping {url}: {e}")
            logger.exception("Songkick scraping failed for %s", url)
            continue
    
    return concerts_trouves

def scraper_bandsintown(max_artists=None, max_events_per_artist=5, artists_override=None):
    """Scrape les concerts à venir via Bandsintown pour un large catalogue d'artistes metal."""
    concerts_trouves = []

    if artists_override is not None:
        artist_catalog = artists_override
    else:
        artist_catalog = BANDSINTOWN_ARTISTS[:max_artists] if max_artists else BANDSINTOWN_ARTISTS

    print(f"[BANDSINTOWN] Recherche de concerts API pour {len(artist_catalog)} groupes...")

    for band in artist_catalog:
        try:
            # API officielle Bandsintown (gratuite)
            url = f"https://rest.bandsintown.com/artists/{band.replace(' ', '%20')}/events"
            params = {"app_id": "metal_concert_finder_2026"}
            
            response = requests.get(url, params=params, timeout=8)
            
            if response.status_code == 200:
                events = response.json()
                
                # Si c'est une erreur (pas une liste), passer au suivant
                if not isinstance(events, list):
                    continue
                
                for event in events[:max_events_per_artist]:
                    venue = event.get('venue', {})
                    ville = venue.get('city', 'Unknown')
                    country = str(venue.get('country', '')).strip()
                    event_date = event.get('datetime')
                    
                    # Ignorer si pas de ville valide
                    if ville == 'Unknown' or not ville or not event_date:
                        continue

                    if country and country not in {"France", "FR"}:
                        print(f"[SKIP:bandsintown] Pays hors France pendant la collecte: {ville} ({country})")
                        continue
                    
                    parsed_date = parse_concert_datetime(event_date)
                    if not parsed_date or parsed_date < datetime.now():
                        continue

                    lat, lon = resolve_collection_coordinates(
                        ville,
                        "bandsintown",
                        latitude=venue.get('latitude'),
                        longitude=venue.get('longitude')
                    )
                    if lat is None or lon is None:
                        continue

                    genre_detecte = detecter_genre_metal(band.lower(), band.lower())
                    if not genre_detecte:
                        genre_detecte = ["metal"]

                    concerts_trouves.append({
                        "groupe": band,
                        "ville": ville,
                        "date": event_date,
                        "genre": genre_detecte,
                        "source": "bandsintown",
                        "lieu_lat": lat,
                        "lieu_lon": lon,
                    })
                    print(f"[OK] Trouve: {band} a {ville}")
                
            time.sleep(0.3)  # Respecter les limites de l'API
            
        except Exception as e:
            print(f"[WARN] Erreur pour {band}: {e}")
            logger.exception("Bandsintown scraping failed for %s", band)
            continue
    
    return concerts_trouves


def dedupe_concerts(concerts_bruts):
    """Déduplique les concerts bruts en conservant la source la plus fiable."""
    deduped_concerts = {}

    def source_rank(source_name):
        source_name = str(source_name or "unknown").strip().lower()
        if source_name.startswith("bandsintown"):
            return 4
        if source_name.startswith("songkick"):
            return 3
        if source_name.startswith("rss") or source_name.startswith("html"):
            return 2
        if source_name.startswith("setlistfm"):
            return 1
        return 0

    for item in concerts_bruts:
        source = item.get("source", "unknown")
        key = f"{item.get('groupe', '')}|{item.get('ville', '')}|{item.get('date', '')}"
        existing = deduped_concerts.get(key)
        if not existing:
            deduped_concerts[key] = item
            continue

        if source_rank(source) > source_rank(existing.get("source", "unknown")):
            deduped_concerts[key] = item

    return list(deduped_concerts.values())


def collect_future_concerts(
    include_setlist_fallback=True,
    setlist_cities=None,
    target_min_results=80,
    early_setlist_threshold=220,
    setlist_quota=350,
    setlist_base_pages=3,
):
    """Collecte des concerts à venir en priorisant les sources agenda."""
    concerts_bruts = []
    source_counter = Counter()

    print("[SEARCH] Trying RSS scraping...\n")
    from scraper_rss import scraper_rss_feeds
    concerts_rss = scraper_rss_feeds()
    if concerts_rss:
        filtered_rss = []
        for concert in concerts_rss:
            concert.setdefault("source", "rss")
            lat, lon = resolve_collection_coordinates(concert.get("ville"), "rss")
            if lat is None or lon is None:
                continue
            concert["lieu_lat"] = lat
            concert["lieu_lon"] = lon
            filtered_rss.append(concert)
        concerts_bruts.extend(filtered_rss)
        source_counter["rss"] += len(filtered_rss)
        print(f"[SUCCESS] RSS found {len(filtered_rss)} concerts after France filter\n")

    print("[SEARCH] Trying Bandsintown API...\n")
    try:
        concerts_bandsintown = scraper_bandsintown(max_artists=60, max_events_per_artist=4)
        if concerts_bandsintown:
            concerts_bruts.extend(concerts_bandsintown)
            source_counter["bandsintown"] += len(concerts_bandsintown)
            print(f"[SUCCESS] Bandsintown found {len(concerts_bandsintown)} concerts\n")
    except Exception as e:
        print(f"[WARNING] Bandsintown error: {e}\n")
        logger.exception("Bandsintown collection failed")

    if len(concerts_bruts) < 50:
        print("[SEARCH] Trying Songkick scraping...\n")
        try:
            concerts_songkick = scraper_songkick()
            if concerts_songkick:
                concerts_bruts.extend(concerts_songkick)
                source_counter["songkick"] += len(concerts_songkick)
                print(f"[SUCCESS] Songkick found {len(concerts_songkick)} concerts\n")
        except Exception as e:
            print(f"[WARNING] Songkick error: {e}\n")
            logger.exception("Songkick collection failed")

    # --- ARTIST DISCOVERY PIPELINE ---
    # Setlist.fm contient uniquement des setlists PASSÉS (archive historique).
    # On l'utilise donc pour découvrir quels artistes ont joué en France récemment,
    # puis on interroge Bandsintown pour LEURS prochains concerts.
    should_discover_artists = include_setlist_fallback and (
        len(concerts_bruts) < early_setlist_threshold
        or source_counter.get("bandsintown", 0) < 25
    )

    if should_discover_artists:
        print("[SEARCH] Artist discovery via Setlist.fm (recent FR gigs) -> Bandsintown upcoming...\n")
        try:
            # Étape 1 : découvrir les artistes actifs en France (setlists 3 derniers mois)
            recent_setlists = scraper_setlistfm_par_zone_geographique(
                villes_cibles=setlist_cities,
                pages_par_ville=2,
                dynamic_paging=False,
                setlist_quota=200,
            )
            discovered_artists = list({
                c.get("groupe") for c in recent_setlists if c.get("groupe")
            })[:60]

            if discovered_artists:
                print(f"[DISCOVERY] {len(discovered_artists)} artistes actifs en France trouves via Setlist.fm")
                print("[SEARCH] Querying Bandsintown for upcoming shows of discovered artists...\n")
                # Étape 2 : concerts futurs de ces artistes via Bandsintown
                concerts_discovered = scraper_bandsintown(
                    artists_override=discovered_artists,
                    max_events_per_artist=5,
                )
                if concerts_discovered:
                    concerts_bruts.extend(concerts_discovered)
                    source_counter["bandsintown_discovered"] += len(concerts_discovered)
                    print(f"[SUCCESS] Artist discovery pipeline: {len(concerts_discovered)} upcoming concerts\n")
                else:
                    print("[INFO] No upcoming concerts found for discovered artists\n")
            else:
                print("[INFO] No artists discovered from Setlist.fm\n")
        except Exception as e:
            print(f"[WARNING] Artist discovery pipeline error: {e}\n")
            logger.exception("Artist discovery pipeline failed")

    return dedupe_concerts(concerts_bruts), source_counter


def insert_future_concerts(concerts_bruts, metrics_extra=None, persist_metrics=True, raise_on_error=False):
    """Géocode, filtre et insère un batch de concerts futurs."""
    print(f"\n[TOTAL] {len(concerts_bruts)} concerts collected from all sources!\n")
    print("[PROCESSING] Geocoding and inserting into database...\n")

    inserted_count = 0
    skipped_count = 0
    error_count = 0
    error_samples = []
    inserted_cities = set()
    source_counter = Counter(item.get("source", "unknown") for item in concerts_bruts)
    diagnostic_source_name = "Multi-source batch"
    raw_found = len(concerts_bruts)

    if metrics_extra:
        diagnostic_source_name = (
            metrics_extra.get("source_name")
            or metrics_extra.get("diagnostic_source_name")
            or diagnostic_source_name
        )
        if metrics_extra.get("raw_found") is not None:
            raw_found = int(metrics_extra.get("raw_found") or 0)

    diagnostic = ScrapingDiagnostic(source_name=diagnostic_source_name, raw_found=raw_found)

    for item in concerts_bruts:
        source = item.get("source", "unknown")
        concert_group = item.get("groupe")
        concert_city = item.get("ville")
        concert_date = item.get("date")
        
        print(f"Processing: {concert_group} in {concert_city}...")

        date_obj = parse_concert_datetime(concert_date)
        if not date_obj:
            reason = f"Unreadable or missing date value: {concert_date!r}"
            diagnostic.record_rejected_date(item, reason)
            log_concert_rejected(
                source=source,
                rejection_code="invalid_date",
                concert_group=concert_group,
                concert_city=concert_city,
                concert_date=concert_date,
                details=reason,
            )
            skipped_count += 1
            continue

        if date_obj < datetime.now():
            reason = f"Past concert date: {date_obj.isoformat()}"
            diagnostic.record_rejected_date(item, reason)
            log_concert_rejected(
                source=source,
                rejection_code="date_in_past",
                concert_group=concert_group,
                concert_city=concert_city,
                concert_date=str(date_obj),
                details=reason,
            )
            skipped_count += 1
            continue

        lat = item.get("lieu_lat")
        lon = item.get("lieu_lon")
        if lat is not None and lon is not None:
            try:
                lat = float(lat)
                lon = float(lon)
            except (TypeError, ValueError):
                lat = None
                lon = None
        if lat is None or lon is None:
            lat, lon = get_coordinates(concert_city)

        if lat is None or lon is None:
            reason = f"Geocoding failed for city: {concert_city}"
            diagnostic.record_rejected_geo(item, reason)
            log_concert_rejected(
                source=source,
                rejection_code="no_coordinates",
                concert_group=concert_group,
                concert_city=concert_city,
                concert_date=concert_date,
                details=reason,
            )
            skipped_count += 1
            continue

        if not is_in_france_bounds(lat, lon):
            reason = f"Coordinates outside France bounds: ({lat:.3f}, {lon:.3f})"
            diagnostic.record_rejected_geo(item, reason)
            log_concert_rejected(
                source=source,
                rejection_code="outside_france_bounds",
                concert_group=concert_group,
                concert_city=concert_city,
                concert_date=concert_date,
                details=reason,
                latitude=lat,
                longitude=lon,
            )
            skipped_count += 1
            continue

        resolved_genres, genre_is_metal, genre_reason = _resolve_metal_genres(item)
        if not genre_is_metal:
            diagnostic.record_rejected_genre(item, genre_reason)
            log_concert_rejected(
                source=source,
                rejection_code="no_metal_genre",
                concert_group=concert_group,
                concert_city=concert_city,
                concert_date=str(date_obj),
                details=genre_reason,
                latitude=lat,
                longitude=lon,
            )
            skipped_count += 1
            continue

        donnees_propres = {
            "groupe_nom": concert_group,
            "subgenre": resolved_genres or _normalize_genre_values(item.get("genre")) or ["metal"],
            "date_concert": date_obj,
            "lieu_ville": concert_city,
            "lieu_lat": lat,
            "lieu_lon": lon,
            "popularite_score": random.randint(10, 100),
            "source_url": item.get("source_url") or item.get("url") or item.get("ticket_url"),
            "image_url": fetch_artist_image(concert_group),
            "lieu_nom": item.get("lieu_nom") or item.get("lieu") or item.get("venue"),
            "prix": item.get("prix") or item.get("price"),
        }

        try:
            result = inserer_directement_en_base(
                donnees_propres,
                source=source,
                diagnostic=diagnostic,
                raw_item=item,
            )
            if result:
                inserted_count += 1
                inserted_cities.add(concert_city)
            else:
                skipped_count += 1
        except Exception as e:
            logger.exception(
                "Insert pipeline failed for %s in %s from source %s",
                concert_group,
                concert_city,
                source,
            )
            error_count += 1
            skipped_count += 1
            if len(error_samples) < 5:
                error_samples.append({
                    "groupe": concert_group,
                    "ville": concert_city,
                    "source": source,
                    "error": str(e),
                })

    print(f"\n[COMPLETE] Scraping finished!")
    print(f"  - Inserted: {inserted_count} new concerts")
    print(f"  - Skipped: {skipped_count} (duplicates or errors)")
    if error_count:
        print(f"  - Errors: {error_count} unexpected failures")
    print(f"[DATABASE] Total concerts available for search\n")
    audit_report = diagnostic.render_audit()
    print(audit_report)

    diagnostic_payload = diagnostic.to_dict()
    metrics = {
        "last_run": datetime.now().isoformat(),
        "raw_concerts": raw_found,
        "inserted": inserted_count,
        "skipped": skipped_count,
        "errors": error_count,
        "unique_cities_inserted": len(inserted_cities),
        "sources": dict(source_counter),
        "status": "partial_failure" if error_count else "ok",
        "diagnostic": diagnostic_payload,
        "diagnostic_report": audit_report,
        "rejection_samples": diagnostic_payload["rejection_samples"],
    }
    if error_samples:
        metrics["error_samples"] = error_samples
    if metrics_extra:
        metrics.update(metrics_extra)

    if error_count and raise_on_error:
        raise RuntimeError(f"{error_count} unexpected insert errors occurred; inspect logs and metrics for details.")

    return metrics

def lancer_recherche(auto_mode=False):
    """Lance une collecte bootstrap de concerts à venir et les insère en base."""
    print("[AI] Starting concert search - maximizing results...")

    concerts_bruts, _ = collect_future_concerts(include_setlist_fallback=True)

    if not concerts_bruts:
        print("[ERROR] All sources failed\n")
        print("\n[INFO] Database will remain empty. Try again later.")
        return

    insert_future_concerts(concerts_bruts, metrics_extra={"mode": "bootstrap"}, raise_on_error=True)

# --- LANCEMENT ---
if __name__ == "__main__":
    # Création des tables si elles n'existent pas (nécessaire si concerts.db a été supprimé)
    from database import engine
    import models
    models.Base.metadata.create_all(bind=engine)
    
    lancer_recherche()
