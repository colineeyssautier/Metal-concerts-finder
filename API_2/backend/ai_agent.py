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
from scraping_metrics import save_scraping_metrics
from geo_constants import is_in_france_bounds
from database import SessionLocal
import models

# --- CONFIGURATION ---
API_URL = "http://127.0.0.1:8000/api/data/update"
API_KEY = "changeme"  # Doit être la même que dans main.py

# On initialise le géocodeur (l'outil cartographique) [cite: 81]
geolocator = Nominatim(user_agent="metal_concert_scraper_v1")
CITY_COORDINATES_CACHE = {}
logger = logging.getLogger(__name__)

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
            print(f"⚠️ Cache DB ignoré hors bornes France pour {ville}: ({coords[0]:.3f}, {coords[1]:.3f})")
    except Exception as e:
        print(f"⚠️ Erreur lecture cache géocodage pour {ville}: {e}")
        logger.exception("Geocode cache read failed for %s", ville)
    finally:
        db.close()

    try:
        # On ajoute une petite pause pour respecter le service gratuit OpenStreetMap
        time.sleep(1)
        # Restreint explicitement Nominatim à la France pour éviter les homonymes hors cible.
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
        if location:
            raw_address = location.raw.get("address", {}) if hasattr(location, "raw") else {}
            country_code = str(raw_address.get("country_code", "")).lower()
            if country_code and country_code != "fr":
                print(f"⚠️ Résultat Nominatim rejeté hors France pour {ville}: {country_code}")
                return None, None

            coords = (location.latitude, location.longitude)
            if not is_in_france_bounds(*coords):
                print(f"⚠️ Résultat Nominatim rejeté hors bornes France pour {ville}: ({coords[0]:.3f}, {coords[1]:.3f})")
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
                print(f"⚠️ Erreur écriture cache géocodage pour {ville}: {e}")
                logger.exception("Geocode cache write failed for %s", ville)
            finally:
                db.close()

            CITY_COORDINATES_CACHE[cache_key] = coords
            return coords
    except Exception as e:
        print(f"⚠️ Erreur de géocodage pour {ville}: {e}")
        logger.exception("Geocoding failed for %s", ville)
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

def inserer_directement_en_base(concert_data):
    """Insère directement dans la base SQLite sans passer par l'API"""
    db = None
    try:
        db = SessionLocal()
        
        # Check if concert already exists (same band, city, and date)
        existing = db.query(models.ConcertDB).filter(
            models.ConcertDB.groupe_nom == concert_data['groupe_nom'],
            models.ConcertDB.lieu_ville == concert_data['lieu_ville'],
            models.ConcertDB.date_concert == concert_data['date_concert']
        ).first()
        
        if existing:
            print(f"[SKIP] {concert_data['groupe_nom']} in {concert_data['lieu_ville']} already exists")
            return False
        
        # Créer l'objet concert
        db_concert = models.ConcertDB(**concert_data)
        
        # Sauvegarder
        db.add(db_concert)
        db.commit()
        db.refresh(db_concert)
        
        print(f"[SUCCESS] {concert_data['groupe_nom']} added (ID: {db_concert.id})")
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
                print(f"⚠️ Seed Songkick ignoré hors France ou non résolu: {target_city}")
                continue

            print(f"🔍 Scraping Songkick France: {target_city} ({url})")
            headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'}
            response = requests.get(url, headers=headers, timeout=10)
            
            if response.status_code != 200:
                print(f"⚠️ Erreur {response.status_code} pour {url}")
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
                    print(f"✅ Trouvé: {nom_groupe} à {venue_name} ({ville})")
                    
                except Exception as e:
                    print(f"⚠️ Erreur parsing événement: {e}")
                    logger.exception("Songkick event parsing failed for %s (%s)", target_city, url)
                    continue
            
            time.sleep(2)  # Pause entre les requêtes
            
        except Exception as e:
            print(f"❌ Erreur scraping {url}: {e}")
            logger.exception("Songkick scraping failed for %s", url)
            continue
    
    return concerts_trouves

def scraper_bandsintown(max_artists=None, max_events_per_artist=5):
    """Scrape les concerts à venir via Bandsintown pour un large catalogue d'artistes metal."""
    concerts_trouves = []

    artist_catalog = BANDSINTOWN_ARTISTS[:max_artists] if max_artists else BANDSINTOWN_ARTISTS

    print(f"🔍 Recherche de concerts via Bandsintown API pour {len(artist_catalog)} groupes...")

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
                    print(f"✅ Trouvé: {band} à {ville}")
                
            time.sleep(0.3)  # Respecter les limites de l'API
            
        except Exception as e:
            print(f"⚠️ Erreur pour {band}: {e}")
            logger.exception("Bandsintown scraping failed for %s", band)
            continue
    
    return concerts_trouves


def dedupe_concerts(concerts_bruts):
    """Déduplique les concerts bruts en conservant la source la plus fiable."""
    deduped_concerts = {}
    source_priority = {"bandsintown": 4, "songkick": 3, "rss": 2, "setlistfm": 1, "setlistfm-grid": 1}

    for item in concerts_bruts:
        source = item.get("source", "unknown")
        key = f"{item.get('groupe', '')}|{item.get('ville', '')}|{item.get('date', '')}"
        existing = deduped_concerts.get(key)
        if not existing:
            deduped_concerts[key] = item
            continue

        if source_priority.get(source, 0) > source_priority.get(existing.get("source", "unknown"), 0):
            deduped_concerts[key] = item

    return list(deduped_concerts.values())


def collect_future_concerts(include_setlist_fallback=True, setlist_cities=None, target_min_results=80):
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

    if include_setlist_fallback and len(concerts_bruts) < target_min_results:
        print("[SEARCH] Trying Setlist.fm fallback (coverage boost)...\n")
        try:
            concerts_setlist = scraper_setlistfm_par_zone_geographique(
                villes_cibles=setlist_cities,
                pages_par_ville=2
            )
            if concerts_setlist:
                for concert in concerts_setlist:
                    concert.setdefault("source", "setlistfm")
                concerts_bruts.extend(concerts_setlist)
                source_counter["setlistfm"] += len(concerts_setlist)
                print(f"[SUCCESS] Setlist.fm fallback found {len(concerts_setlist)} concerts\n")
        except Exception as e:
            print(f"[WARNING] Setlist.fm error: {e}\n")
            logger.exception("Setlist.fm fallback collection failed")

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

    for item in concerts_bruts:
        print(f"Processing: {item['groupe']} in {item['ville']}...")

        lat = item.get("lieu_lat")
        lon = item.get("lieu_lon")
        if lat is None or lon is None:
            lat, lon = get_coordinates(item["ville"])

        if lat is None or lon is None:
            print(f"[SKIP] No coordinates found for {item['ville']}")
            skipped_count += 1
            continue

        if not is_in_france_bounds(lat, lon):
            print(f"[SKIP] Outside France bounds for {item['ville']} ({lat:.3f}, {lon:.3f})")
            skipped_count += 1
            continue

        date_obj = parse_concert_datetime(item.get("date"))
        if not date_obj:
            print(f"[SKIP] Invalid date for {item['groupe']}")
            skipped_count += 1
            continue

        if date_obj < datetime.now():
            print(f"[SKIP] Past concert for {item['groupe']} ({date_obj.isoformat()})")
            skipped_count += 1
            continue

        donnees_propres = {
            "groupe_nom": item["groupe"],
            "subgenre": item["genre"],
            "date_concert": date_obj,
            "lieu_ville": item["ville"],
            "lieu_lat": lat,
            "lieu_lon": lon,
            "popularite_score": random.randint(10, 100)
        }

        try:
            result = inserer_directement_en_base(donnees_propres)
            if result:
                inserted_count += 1
                inserted_cities.add(item["ville"])
            else:
                skipped_count += 1
        except Exception as e:
            logger.exception(
                "Insert pipeline failed for %s in %s from source %s",
                item.get("groupe"),
                item.get("ville"),
                item.get("source", "unknown"),
            )
            error_count += 1
            skipped_count += 1
            if len(error_samples) < 5:
                error_samples.append({
                    "groupe": item.get("groupe"),
                    "ville": item.get("ville"),
                    "source": item.get("source", "unknown"),
                    "error": str(e),
                })

    print(f"\n[COMPLETE] Scraping finished!")
    print(f"  - Inserted: {inserted_count} new concerts")
    print(f"  - Skipped: {skipped_count} (duplicates or errors)")
    if error_count:
        print(f"  - Errors: {error_count} unexpected failures")
    print(f"[DATABASE] Total concerts available for search\n")

    metrics = {
        "last_run": datetime.now().isoformat(),
        "raw_concerts": len(concerts_bruts),
        "inserted": inserted_count,
        "skipped": skipped_count,
        "errors": error_count,
        "unique_cities_inserted": len(inserted_cities),
        "sources": dict(source_counter),
        "status": "partial_failure" if error_count else "ok"
    }
    if error_samples:
        metrics["error_samples"] = error_samples
    if metrics_extra:
        metrics.update(metrics_extra)

    if persist_metrics:
        save_scraping_metrics(metrics)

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
        save_scraping_metrics({
            "last_run": datetime.now().isoformat(),
            "raw_concerts": 0,
            "inserted": 0,
            "skipped": 0,
            "errors": 1,
            "sources": {},
            "status": "failed"
        })
        return

    insert_future_concerts(concerts_bruts, metrics_extra={"mode": "bootstrap"}, raise_on_error=True)

# --- LANCEMENT ---
if __name__ == "__main__":
    # Création des tables si elles n'existent pas (nécessaire si concerts.db a été supprimé)
    from database import engine
    import models
    models.Base.metadata.create_all(bind=engine)
    
    lancer_recherche()
