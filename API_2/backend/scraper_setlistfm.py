import requests
import time
import os
import math
from datetime import datetime
from dotenv import load_dotenv
from metrics import get_city_setlist_scores

load_dotenv()  # On charge les variables

# On récupère la clé depuis le fichier .env
SETLIST_API_KEY = os.getenv("SETLIST_FM_KEY")

# Mapping des genres pour détecter le metal
METAL_KEYWORDS = [
    'metal', 'metalcore', 'deathcore', 'hardcore', 'death metal', 
    'black metal', 'thrash', 'doom', 'progressive metal', 'djent',
    'core', 'grindcore', 'mathcore', 'melodic death'
]

METAL_SIGNATURE_ARTISTS = [
    'slayer', 'priest', 'maiden', 'sabbath', 'pantera', 'sepultura', 'anthrax',
    'megadeth', 'testament', 'exodus', 'metallica', 'gojira', 'meshuggah',
    'architects', 'parkway drive', 'bring me the horizon', 'asking alexandria',
    'knocked loose', 'spiritbox', 'lorna shore', 'jinjer', 'veil of maya',
    'wage war', 'northlane', 'polaris', 'bury tomorrow', 'fit for a king',
    'thy art is murder', 'born of osiris', 'make them suffer', 'the ghost inside',
    'silent planet', 'erra', 'periphery', 'while she sleeps', 'bleed from within',
    'carnifex', 'whitechapel', 'amon amarth', 'behemoth', 'mastodon', 'opeth',
    'trivium', 'in flames', 'dark tranquillity', 'at the gates', 'kreator',
    'blind guardian', 'sabaton', 'nightwish', 'within temptation', 'electric callboy'
]

FRANCE_CITY_TIERS = {
    "A": [
        "Paris", "Lyon", "Lille", "Nantes", "Bordeaux",
        "Marseille", "Toulouse", "Strasbourg", "Rennes", "Montpellier",
    ],
    "B": [
        "Grenoble", "Nice", "Toulon", "Clermont-Ferrand", "Nancy",
        "Metz", "Rouen", "Le Havre", "Caen", "Reims",
        "Angers", "Dijon", "Amiens", "Saint-Etienne", "Brest",
    ],
    "C": [
        "Poitiers", "Perpignan", "Avignon", "Nimes", "Tours",
        "Orleans", "Mulhouse", "Besancon", "Annecy", "Limoges",
    ],
}

DEFAULT_FRANCE_TARGET_CITIES = [
    (city, "FR")
    for tier in ("A", "B", "C")
    for city in FRANCE_CITY_TIERS[tier]
]

TIER_MULTIPLIERS = {
    "A": 1.35,
    "B": 1.0,
    "C": 0.8,
}


def _tier_for_city(city):
    city_lower = (city or "").strip().lower()
    for tier, cities in FRANCE_CITY_TIERS.items():
        if city_lower in [c.lower() for c in cities]:
            return tier
    return "C"


def _clamp(value, min_value, max_value):
    return max(min_value, min(max_value, value))


def _compute_city_pages(city, base_pages, city_scores, min_pages=1, max_pages=6):
    """pages(ville)=clamp(1,6,floor(base*score(ville)))"""
    tier = _tier_for_city(city)
    tier_multiplier = TIER_MULTIPLIERS.get(tier, 1.0)

    payload = city_scores.get(city) or city_scores.get(city.lower()) or {}
    metrics_score = float(payload.get("score", 1.0))

    global_score = tier_multiplier * metrics_score
    pages = int(math.floor(base_pages * global_score))
    return _clamp(pages, min_pages, max_pages), tier, global_score


# PLUS DE WHITELIST ! On utilise les tags des APIs pour détecter le metal
# Cette approche est plus scalable et ne nécessite aucune maintenance

def detecter_genre_metal(nom_artiste, nom_lower=None):
    """Détecte si un artiste est metal et retourne le sous-genre
    
    Sous-genres supportés: metalcore, djent, deathcore, folk-metal, black-metal,
                          metal, thrash-metal, doom-metal, progressive-metal, 
                          power-metal, symphonic-metal, gothic-metal, hardcore,
                          grindcore, industrial-metal, nu-metal, et autres
    """
    if nom_lower is None:
        nom_lower = nom_artiste.lower()
    
    # Mots-clés METAL ÉLARGIS - COMPLETS pour meilleure détection
    # Inclut tous les subgenres possibles
    keywords_metal = {
        # Genres core
        'deathcore': ['deathcore', 'deathcore'],
        'metalcore': ['metalcore', 'easycore', 'melodic core', 'metalcore'],
        'mathcore': ['mathcore', 'math core'],
        'grindcore': ['grindcore', 'goregrind'],
        'hardcore': ['hardcore', 'beatdown', 'screamo', 'emocore', 'screamo core'],
        
        # Genres progressif/technique
        'progressive-metal': ['progressive', 'prog metal', 'djent', 'tech metal', 'progressive metal'],
        'djent': ['djent', 'djento'],
        
        # Genres obscur/agressif
        'black-metal': ['black metal', 'black-metal', 'black', 'atmospheric black', 'symphonic black'],
        'death-metal': ['death metal', 'melodic death', 'technical death'],
        'doom-metal': ['doom', 'doom metal', 'stoner', 'sludge'],
        'thrash-metal': ['thrash', 'trash metal', 'bay area'],
        
        # Genres variés
        'folk-metal': ['folk-metal', 'folk metal', 'viking metal', 'pagan metal', 'celtic'],
        'symphonic-metal': ['symphonic', 'symphonic metal', 'symphonic black'],
        'gothic-metal': ['gothic', 'gothic metal', 'dark wave'],
        'industrial-metal': ['industrial', 'industrial metal', 'industrial rock'],
        'nu-metal': ['nu-metal', 'nu metal', 'nü-metal', 'rap metal'],
        'alternative-metal': ['alternative metal', 'alt-metal'],
        'heavy-metal': ['heavy metal', 'classic heavy', 'traditional heavy'],
        'power-metal': ['power metal', 'speed metal', 'epic metal'],
        
        # Mots-clés génériques metal
        'metal': ['metal', 'metal band', 'metal music'],
        
        # Mots dans les noms de groupes metal (signature groups)
        'metal-signature': METAL_SIGNATURE_ARTISTS,
        
        # Mots génériques sombres/agressifs
        'dark-keywords': [
            'death', 'blood', 'kill', 'murder', 'gore', 'corpse',
            'grave', 'tomb', 'crypt', 'necro', 'morbid',
            'dark', 'darkness', 'shadow', 'black', 'evil',
            'demon', 'devil', 'satan', 'hell', 'infernal',
            'chaos', 'mayhem', 'destruction', 'carnage', 'massacre',
            'war', 'battle', 'steel', 'iron', 'thunder',
            'storm', 'fury', 'rage', 'wrath', 'vengeance', 'apocalypse'
        ],
    }
    
    # Chercher les mots-clés dans l'ordre de spécificité
    detected_subgenres = []
    
    # D'abord chercher les subgenres très spécifiques
    specific_checks = [
        ('deathcore', ['deathcore']),
        ('metalcore', ['metalcore']),
        ('grindcore', ['grindcore']),
        ('mathcore', ['mathcore']),
        ('djent', ['djent']),
        ('black-metal', ['black metal', 'black-metal']),
        ('death-metal', ['death metal', 'melodic death', 'technical death']),
        ('doom-metal', ['doom', 'sludge', 'stoner']),
        ('thrash-metal', ['thrash', 'bay area']),
        ('progressive-metal', ['progressive', 'prog metal', 'tech metal']),
        ('folk-metal', ['folk-metal', 'folk metal', 'viking metal', 'pagan metal']),
        ('symphonic-metal', ['symphonic']),
        ('gothic-metal', ['gothic metal', 'gothic']),
        ('industrial-metal', ['industrial metal', 'industrial']),
        ('nu-metal', ['nu-metal', 'nu metal', 'nü-metal', 'rap metal']),
        ('power-metal', ['power metal', 'speed metal']),
        ('heavy-metal', ['heavy metal', 'classic heavy']),
        ('metal-signature', METAL_SIGNATURE_ARTISTS),
    ]
    
    for subgenre, keywords_list in specific_checks:
        if any(keyword in nom_lower for keyword in keywords_list):
            if subgenre == 'metal-signature':
                detected_subgenres.append('metal')
            else:
                detected_subgenres.append(subgenre)
    
    # Si aucun subgenre spécifique trouvé, vérifier le mot "metal" générique
    if not detected_subgenres:
        if 'metal' in nom_lower or 'core' in nom_lower:
            detected_subgenres.append('metal')
    
    # Vérifier s'il y a des mots clés dark/agressif (pour validations)
    has_dark_keyword = any(keyword in nom_lower for keyword in keywords_metal['dark-keywords'])
    dark_keyword_count = sum(1 for keyword in keywords_metal['dark-keywords'] if keyword in nom_lower)
    
    # Si on a trouvé des subgenres OU des mots clés metal, retourner les résultats
    if detected_subgenres:
        return list(set(detected_subgenres))  # Dédoublonner

    if has_dark_keyword or any(keyword in nom_lower for keyword in keywords_metal['metal-signature']):
        return ['metal']

    # Fallback plus permissif: plusieurs marqueurs agressifs/metal dans le nom
    if dark_keyword_count >= 2:
        return ['metal']

    token_hits = sum(1 for keyword in METAL_KEYWORDS if keyword in nom_lower)
    if token_hits >= 1:
        return ['metal']
    
    # Pas de metal détecté
    return None

def scraper_setlistfm_avance(
    ville=None, 
    artiste=None, 
    country_code=None, 
    date_debut=None, 
    date_fin=None,
    subgenre=None,
    page=1,
    max_results=50
):
    """
    Scraper Setlist.fm avec recherche avancée
    
    Args:
        ville: Nom de la ville (ex: "Paris")
        artiste: Nom de l'artiste (ex: "Gojira")
        country_code: Code pays ISO (ex: "FR", "DE", "US")
        date_debut: Date de début (format "dd-MM-yyyy")
        date_fin: Date de fin (format "dd-MM-yyyy")
        subgenre: Filtrer par sous-genre metal après récupération
        page: Numéro de page (défaut: 1)
        max_results: Nombre maximum de résultats (défaut: 50)
    
    Returns:
        Liste de concerts au format standardisé
    """
    
    if not SETLIST_API_KEY:
        print("[ERROR] Cle API Setlist.fm manquante dans .env")
        return []
    
    url = "https://api.setlist.fm/rest/1.0/search/setlists"
    headers = {
        "x-api-key": SETLIST_API_KEY,
        "Accept": "application/json"
    }
    
    params = {"p": page}
    
    # Construction des paramètres de recherche
    if artiste:
        params["artistName"] = artiste
    if ville:
        params["cityName"] = ville
    if country_code:
        params["countryCode"] = country_code
    if date_debut:
        params["date"] = date_debut  # Format: dd-MM-yyyy
    
    concerts_trouves = []
    
    try:
        print(f"Recherche Setlist.fm: ville={ville}, artiste={artiste}, pays={country_code}")
        
        response = requests.get(url, headers=headers, params=params, timeout=10)
        
        if response.status_code == 200:
            data = response.json()
            setlists = data.get('setlist', [])
            
            print(f"   [INFO] {len(setlists)} evenements trouves")
            
            for setlist in setlists[:max_results]:
                try:
                    # Extraction des données
                    artist_data = setlist.get('artist', {})
                    artist_name = artist_data.get('name', 'Unknown')
                    
                    venue = setlist.get('venue', {})
                    city_data = venue.get('city', {})
                    city_name = city_data.get('name', 'Unknown')
                    country_data = city_data.get('country', {})
                    
                    event_date = setlist.get('eventDate')  # Format: "dd-MM-yyyy"
                    
                    # Détection de genre basée sur le nom et les tags
                    genre_detecte = detecter_genre_metal(artist_name)
                    
                    # FILTRAGE : Ignorer les non-metal
                    if not genre_detecte:
                        continue
                    
                    # Filtrer par sous-genre si demandé
                    if subgenre and subgenre.lower() not in [g.lower() for g in genre_detecte]:
                        continue
                    
                    # Convertir la date au format ISO
                    try:
                        if event_date:
                            date_parts = event_date.split('-')
                            if len(date_parts) == 3:
                                jour, mois, annee = date_parts
                                date_iso = f"{annee}-{mois}-{jour}T20:00:00"
                            else:
                                date_iso = "2026-06-01T20:00:00"
                        else:
                            date_iso = "2026-06-01T20:00:00"
                    except:
                        date_iso = "2026-06-01T20:00:00"
                    
                    # Filtrer par date si demandé
                    if date_debut or date_fin:
                        try:
                            concert_date = datetime.fromisoformat(date_iso.replace('T', ' ').replace(':00:00', ''))
                            if date_debut:
                                debut = datetime.strptime(date_debut, "%d-%m-%Y")
                                if concert_date < debut:
                                    continue
                            if date_fin:
                                fin = datetime.strptime(date_fin, "%d-%m-%Y")
                                if concert_date > fin:
                                    continue
                        except:
                            pass
                    
                    concert = {
                        "groupe": artist_name,
                        "ville": city_name,
                        "date": date_iso,
                        "genre": genre_detecte
                    }
                    
                    concerts_trouves.append(concert)
                    print(f"   [OK] {artist_name} a {city_name} ({', '.join(genre_detecte)})")
                
                except Exception as e:
                    print(f"   [WARN] Erreur parsing setlist: {e}")
                    continue
            
            print(f"   [INFO] {len(concerts_trouves)} concerts metal trouves\n")
        
        elif response.status_code == 404:
            print(f"   [INFO] Aucun resultat trouve")
        elif response.status_code == 401:
            print(f"   [ERROR] Erreur d'authentification - Verifiez votre cle API")
        else:
            print(f"   [WARN] Erreur API: {response.status_code}")
            print(f"   Message: {response.text[:200]}")
    
    except Exception as e:
        print(f"[ERROR] Erreur Setlist.fm: {e}")
    
    return concerts_trouves


def scraper_setlistfm_par_ville(ville, country_code="FR", pages=2):
    """Cherche tous les concerts metal dans une ville"""
    tous_concerts = []
    
    for page in range(1, pages + 1):
        concerts = scraper_setlistfm_avance(
            ville=ville, 
            country_code=country_code, 
            page=page
        )
        tous_concerts.extend(concerts)
        time.sleep(1)  # Respecter l'API
    
    return tous_concerts


def scraper_setlistfm_par_artiste(artiste, max_results=20):
    """Cherche les concerts d'un artiste spécifique"""
    return scraper_setlistfm_avance(artiste=artiste, max_results=max_results)


def scraper_setlistfm_par_zone_geographique(
    villes_cibles=None,
    pages_par_ville=3,
    dynamic_paging=True,
    setlist_quota=None,
    min_pages=1,
    max_pages=6,
):
    """
    NOUVELLE STRATÉGIE : Recherche géographique exhaustive
    Scrape TOUS les concerts dans des zones géographiques définies
    Utilise la pagination pour obtenir le maximum de résultats
    
    Args:
        villes_cibles: Liste de tuples (ville, country_code). Si omise,
            le scraper cible uniquement la France par défaut.
        pages_par_ville: Nombre de pages à scraper par ville (20 résultats/page)
    
    Returns:
        Liste de concerts uniques trouvés
    """
    
    if villes_cibles is None:
        villes_cibles = list(DEFAULT_FRANCE_TARGET_CITIES)
    
    tous_concerts = []
    
    country_codes = sorted({country for _, country in villes_cibles})
    zone_label = "France" if country_codes == ["FR"] else "/".join(country_codes)
    city_scores = get_city_setlist_scores(days=14) if dynamic_paging else {}

    print(f"[SETLIST] Recherche geographique sur {len(villes_cibles)} villes ({zone_label})...")
    print(f"[PAGES] base={pages_par_ville} | dynamic={dynamic_paging} | quota={setlist_quota}\n")
    
    for ville, country in villes_cibles:
        if dynamic_paging:
            pages_for_city, tier, score = _compute_city_pages(
                ville,
                base_pages=pages_par_ville,
                city_scores=city_scores,
                min_pages=min_pages,
                max_pages=max_pages,
            )
        else:
            pages_for_city, tier, score = pages_par_ville, _tier_for_city(ville), 1.0

        print(f"[CITY] Scraping {ville}, {country} | tier={tier} | score={score:.2f} | pages={pages_for_city}")
        concerts = scraper_setlistfm_par_ville(ville, country, pages=pages_for_city)
        if concerts:
            print(f"   [OK] {len(concerts)} concerts trouves")

        for concert in concerts:
            concert.setdefault("source", f"setlistfm:tier-{tier.lower()}")

        tous_concerts.extend(concerts)

        if setlist_quota is not None and len(tous_concerts) >= setlist_quota:
            print(f"🛑 Quota Setlist atteint ({setlist_quota}), arrêt du batch")
            break

        time.sleep(1)  # Respecter les limites API
    
    # Dédoublonner
    concerts_uniques = []
    concerts_vus = set()
    
    for concert in tous_concerts:
        cle = f"{concert['groupe']}_{concert['ville']}_{concert['date']}"
        if cle not in concerts_vus:
            concerts_vus.add(cle)
            concerts_uniques.append(concert)
    
    print(f"\n[TOTAL] {len(concerts_uniques)} concerts uniques trouves sur {len(tous_concerts)} resultats bruts")
    return concerts_uniques


# Alias pour compatibilité
def scraper_setlistfm_metal_populaire(villes_cibles=None, limit_per_city=None):
    """Alias pour la nouvelle fonction géographique"""
    # limit_per_city n'est plus utilisé, mais gardé pour compatibilité
    return scraper_setlistfm_par_zone_geographique(villes_cibles, pages_par_ville=2)
