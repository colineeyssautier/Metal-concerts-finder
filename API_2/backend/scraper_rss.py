import feedparser
import re
import json
from datetime import datetime
import time
import requests
import urllib3
from bs4 import BeautifulSoup
from typing import Any, Dict, List, Optional

# Tolérance SSL pour petites infrastructures mal configurées.
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

SALLES_RSS = {
    # Paris
    "bataclan": {"url": "https://www.bataclan.fr/feed/", "ville": "Paris", "lieu": "Bataclan", "country_code": "FR"},
    "zenith_paris": {"url": "https://www.zenith-paris.com/feed/", "ville": "Paris", "lieu": "Zenith Paris", "country_code": "FR"},
    "elysee_montmartre": {"url": "https://www.elyseemontmartre.com/feed/", "ville": "Paris", "lieu": "Elysee Montmartre", "country_code": "FR"},
    "trabendo": {"url": "https://www.letrabendo.net/feed/", "ville": "Paris", "lieu": "Le Trabendo", "country_code": "FR"},
    "cabaret_sauvage": {"url": "https://www.cabaretsauvage.com/feed/", "ville": "Paris", "lieu": "Cabaret Sauvage", "country_code": "FR"},
    "petit_bain": {"url": "https://www.petitbain.org/feed/", "ville": "Paris", "lieu": "Petit Bain", "country_code": "FR"},
    "la_cigale": {"url": "https://www.lacigale.fr/feed/", "ville": "Paris", "lieu": "La Cigale", "country_code": "FR"},
    "olympia": {"url": "https://www.olympiahall.com/feed/", "ville": "Paris", "lieu": "Olympia", "country_code": "FR"},

    # Lyon / Grenoble / region
    "transbordeur": {"url": "https://www.transbordeur.fr/feed/", "ville": "Lyon", "lieu": "Le Transbordeur", "country_code": "FR"},
    "ninkasi_gerland": {"url": "https://www.ninkasi.fr/feed/", "ville": "Lyon", "lieu": "Ninkasi Gerland", "country_code": "FR"},
    "la_rayonne": {"url": "https://www.larayonne.org/feed/", "ville": "Lyon", "lieu": "La Rayonne", "country_code": "FR"},
    "la_belle_electrique": {"url": "https://www.la-belle-electrique.com/feed/", "ville": "Grenoble", "lieu": "La Belle Electrique", "country_code": "FR"},

    # Lille / Nord
    "aeronef": {"url": "https://aeronef.fr/feed/", "ville": "Lille", "lieu": "Aeronef", "country_code": "FR"},
    "splendid_lille": {"url": "https://www.le-splendid.com/feed/", "ville": "Lille", "lieu": "Le Splendid", "country_code": "FR"},

    # Nantes / Rennes
    "stereolux": {"url": "https://www.stereolux.org/feed/", "ville": "Nantes", "lieu": "Stereolux", "country_code": "FR"},
    "salles_nantes": {"url": "https://www.pickup-prod.com/feed/", "ville": "Nantes", "lieu": "Pickup", "country_code": "FR"},
    "antipode": {"url": "https://www.antipode-rennes.fr/feed/", "ville": "Rennes", "lieu": "Antipode", "country_code": "FR"},
    "ubu_rennes": {"url": "https://www.ubu-rennes.com/feed/", "ville": "Rennes", "lieu": "Ubu", "country_code": "FR"},

    # Bordeaux / Toulouse / Montpellier
    "rocher_palmer": {"url": "https://lerocherdepalmer.fr/feed/", "ville": "Bordeaux", "lieu": "Rocher de Palmer", "country_code": "FR"},
    "rock_school_barbey": {"url": "https://www.rockschool-barbey.com/feed/", "ville": "Bordeaux", "lieu": "Rock School Barbey", "country_code": "FR"},
    "bikini": {"url": "https://www.lebikini.com/feed/", "ville": "Toulouse", "lieu": "Le Bikini", "country_code": "FR"},
    "metronum": {"url": "https://metronum.toulouse.fr/feed/", "ville": "Toulouse", "lieu": "Le Metronum", "country_code": "FR"},
    "rockstore": {"url": "https://www.rockstore.fr/feed/", "ville": "Montpellier", "lieu": "Rockstore", "country_code": "FR"},

    # Strasbourg / Marseille / Nice / Toulon
    "la_laiterie": {"url": "https://artefact.org/feed/", "ville": "Strasbourg", "lieu": "La Laiterie", "country_code": "FR"},
    "molodoi": {"url": "https://molodoi.org/feed/", "ville": "Strasbourg", "lieu": "Le Molodoi", "country_code": "FR"},
    "espace_julien": {"url": "https://www.espace-julien.com/feed/", "ville": "Marseille", "lieu": "Espace Julien", "country_code": "FR"},
    "dock_des_suds": {"url": "https://www.dock-des-suds.org/feed/", "ville": "Marseille", "lieu": "Dock des Suds", "country_code": "FR"},
    "paloma_nimes": {"url": "https://www.paloma-nimes.fr/feed/", "ville": "Nimes", "lieu": "Paloma", "country_code": "FR"},
    "cedac_toulon": {"url": "https://www.le-cedac.com/feed/", "ville": "Toulon", "lieu": "Le Cedac", "country_code": "FR"},
}

PUBLIC_HTML_SOURCES = {
    "hellfest": {"url": "https://hellfest.fr/lineup/", "ville": "Clisson", "lieu": "Hellfest", "country_code": "FR",
                 "genre_hints": ["metal", "rock", "hardcore", "death", "black", "doom", "thrash"],
                 "selectors": [".artist", ".lineup-artist", ".band-name", "h2", "h3", "article"]},
    "motocultor": {"url": "https://www.motocultor-festival.com/", "ville": "Carhaix", "lieu": "Motocultor", "country_code": "FR"},
    "kave_fest": {"url": "https://www.kavefest.com/", "ville": "Gisors", "lieu": "Kave Fest", "country_code": "FR"},
    "plane_r_fest": {"url": "https://plane-r-fest.fr/", "ville": "Montcul", "lieu": "Plane R Fest", "country_code": "FR"},
    "rnrf": {"url": "https://www.rnrf.fr/", "ville": "Paris", "lieu": "Rock'n'Read", "country_code": "FR"},
    "furios_fest": {"url": "https://www.furiosfest.fr/", "ville": "Saint-Flour", "lieu": "Furios Fest", "country_code": "FR"},
    "sylak": {"url": "https://www.sylakopenair.com/", "ville": "Saint-Maurice-de-Gourdans", "lieu": "Sylak Open Air", "country_code": "FR"},
    "xtreme_fest": {"url": "https://xtremefest.fr/", "ville": "Cap Decouverte", "lieu": "Xtreme Fest", "country_code": "FR"},
    "la_maroquinerie": {"url": "https://www.lamaroquinerie.fr/agenda", "ville": "Paris", "lieu": "La Maroquinerie", "country_code": "FR"},
    "le_splendid": {"url": "https://www.le-splendid.com/agenda", "ville": "Lille", "lieu": "Le Splendid", "country_code": "FR"},
    "machine_moulin_rouge": {"url": "https://www.lamachinedumoulinrouge.com/agenda/", "ville": "Paris", "lieu": "La Machine", "country_code": "FR"},
    "bretagne_agenda_rock": {"url": "https://www.sortir-en-bretagne.fr/agenda/", "ville": "Rennes", "lieu": "Agenda Bretagne", "country_code": "FR"},
    "paris_metal_events": {"url": "https://www.paris-move.com/agenda/", "ville": "Paris", "lieu": "Agenda Paris Move", "country_code": "FR"},
    "lyon_agenda_concert": {"url": "https://www.lyonfrance.com/agenda", "ville": "Lyon", "lieu": "Agenda Lyon", "country_code": "FR"},
    "bordeaux_rock": {"url": "https://www.bordeauxrock.com/agenda", "ville": "Bordeaux", "lieu": "Agenda Bordeaux Rock", "country_code": "FR"},
}

# Plateformes demandées pour extension France-first.
# URLs gardées en mode "public agenda/search" pour scraping léger non-auth.
PLATFORM_HTML_SOURCES = {
    "metalorgie": {
        "url": "https://www.metalorgie.com/agenda",
        "ville": "France",
        "lieu": "Metalorgie",
        "country_code": "FR",
        "genre_hints": ["metal", "hardcore", "death", "black", "doom", "thrash"],
        "selectors": ["article", ".event", ".agenda-item", ".item", "li"],
    },
    "spirit_of_metal": {
        "url": "https://www.spirit-of-metal.com/fr/concerts",
        "ville": "France",
        "lieu": "Spirit of Metal",
        "country_code": "FR",
        "genre_hints": ["metal", "death", "black", "folk", "heavy"],
        "selectors": ["article", ".event", "tr", ".line", "li"],
    },
    "hornsup": {
        "url": "https://www.hornsup.fr/agenda",
        "ville": "France",
        "lieu": "Hornsup",
        "country_code": "FR",
        "genre_hints": ["metal", "hardcore", "tour", "concert"],
        "selectors": ["article", ".post", ".entry", ".event", "li"],
    },
    "garmonbozia": {
        "url": "https://www.garmonbozia-inc.com/",
        "ville": "France",
        "lieu": "Garmonbozia Inc",
        "country_code": "FR",
        "genre_hints": ["black", "death", "folk", "metal"],
        "selectors": ["article", ".event", ".concert", ".post", "li"],
    },
    "veryshow": {
        "url": "https://veryshow.fr/",
        "ville": "France",
        "lieu": "Veryshow",
        "country_code": "FR",
        "genre_hints": ["metal", "gojira", "tour", "concert"],
        "selectors": ["article", ".event", ".show", ".post", "li"],
    },
    "base_productions": {
        "url": "https://www.base-productions.fr/",
        "ville": "France",
        "lieu": "Base Productions",
        "country_code": "FR",
        "genre_hints": ["thrash", "heavy", "hard rock", "metal"],
        "selectors": ["article", ".event", ".post", ".agenda-item", "li"],
    },
    "sounds_like_hell": {
        "url": "https://www.sounds-like-hell.com/",
        "ville": "Lyon",
        "lieu": "Sounds Like Hell Productions",
        "country_code": "FR",
        "genre_hints": ["lyon", "metal", "hardcore", "death", "black"],
        "selectors": ["article", ".event", ".post", ".agenda-item", "li"],
    },
    "access_live": {
        "url": "https://www.accesslive.fr/",
        "ville": "France",
        "lieu": "Access Live",
        "country_code": "FR",
        "genre_hints": ["tour", "club", "metal", "europe"],
        "selectors": ["article", ".event", ".tour", ".post", "li"],
    },
    "weezevent_search": {
        "url": "https://weezevent.com/?s=metal",
        "ville": "France",
        "lieu": "Weezevent",
        "country_code": "FR",
        "genre_hints": ["metal", "concert", "festival"],
        "selectors": ["article", ".event", ".search-result", "li", "a"],
    },
    "helloasso_search": {
        "url": "https://www.helloasso.com/recherche?query=metal",
        "ville": "France",
        "lieu": "HelloAsso",
        "country_code": "FR",
        "genre_hints": ["metal", "asso", "concert"],
        "selectors": ["article", ".event", ".search-result", "li", "a"],
    },
    "dice_fm": {
        "url": "https://dice.fm/browse/paris/music",
        "ville": "Paris",
        "lieu": "Dice.fm",
        "country_code": "FR",
        "genre_hints": ["metal", "modern", "heavy", "core"],
        "selectors": ["article", ".event", "li", "a"],
    },
    "see_tickets": {
        "url": "https://www.seetickets.com/fr/search?q=metal",
        "ville": "France",
        "lieu": "See Tickets",
        "country_code": "FR",
        "genre_hints": ["metal", "arena", "tour"],
        "selectors": ["article", ".event", ".search-result", "li", "a"],
    },
    "ticketmaster_fr": {
        "url": "https://www.ticketmaster.fr/fr/resultat?ipSearch=metal",
        "ville": "France",
        "lieu": "Ticketmaster",
        "country_code": "FR",
        "genre_hints": ["metal", "tour", "concert"],
        "selectors": ["article", ".event", ".search-result", "li", "a"],
    },
}

TARGET_COUNTRY_CODE = "FR"

def detecter_genre_metal(titre, description=""):
    """Détecte si c'est un concert metal/rock"""
    texte = (titre + " " + description).lower()
    
    mots_cles = [
        'metal', 'metalcore', 'deathcore', 'hardcore', 
        'death metal', 'black metal', 'thrash', 'doom',
        'core', 'djent', 'progressive', 'symphonic'
    ]
    
    return any(mot in texte for mot in mots_cles)

def extraire_date(entry):
    """Extrait et convertit la date en format ISO"""
    try:
        # Essayer published_parsed
        if hasattr(entry, 'published_parsed') and entry.published_parsed:
            dt = datetime(*entry.published_parsed[:6])
            return dt.isoformat()
        
        # Essayer updated_parsed
        if hasattr(entry, 'updated_parsed') and entry.updated_parsed:
            dt = datetime(*entry.updated_parsed[:6])
            return dt.isoformat()
        
        # Date par défaut future
        return "2026-06-01T20:00:00"
    except:
        return "2026-06-01T20:00:00"


def extraire_date_html(text):
    """Extraction date simple depuis un bloc texte HTML."""
    if not text:
        return "2026-06-01T20:00:00"

    patterns = [
        r"\b(\d{4}-\d{2}-\d{2})\b",
        r"\b(\d{2}/\d{2}/\d{4})\b",
        r"\b(\d{2}-\d{2}-\d{4})\b",
    ]

    for pattern in patterns:
        m = re.search(pattern, text)
        if not m:
            continue
        raw = m.group(1)
        try:
            if "/" in raw:
                dt = datetime.strptime(raw, "%d/%m/%Y")
            elif raw.count("-") == 2 and len(raw.split("-")[0]) == 4:
                dt = datetime.strptime(raw, "%Y-%m-%d")
            else:
                dt = datetime.strptime(raw, "%d-%m-%Y")
            return dt.replace(hour=20, minute=0, second=0).isoformat()
        except Exception:
            continue

    return "2026-06-01T20:00:00"


def extract_universal_events(config: Dict[str, Any], timeout: int = 15) -> List[Dict[str, Any]]:
    """Extracteur Universel : Tente le JSON-LD d'abord, puis le HTML en secours."""
    events: List[Dict[str, Any]] = []
    url = str(config.get("url") or "").strip()
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}

    if not url:
        return events

    try:
        # 1. Télécharger la page en tolérant les petits soucis SSL.
        response = requests.get(url, timeout=timeout, headers=headers, verify=False)
        if response.status_code != 200:
            return events

        soup = BeautifulSoup(response.text, "html.parser")

        # --- PRIORITE 1 : JSON-LD (voie royale) ---
        scripts = soup.find_all("script", attrs={"type": "application/ld+json"})
        for script in scripts:
            raw = script.string or script.get_text("", strip=True)
            if not raw:
                continue

            try:
                payload = json.loads(raw)
            except json.JSONDecodeError:
                continue

            items = payload if isinstance(payload, list) else [payload]
            for item in items:
                if not isinstance(item, dict):
                    continue

                type_event = str(item.get("@type", "")).lower()
                if type_event in ["event", "musicevent", "festivalevent"]:
                    name = str(item.get("name", "")).strip()
                    if not name:
                        continue

                    events.append(
                        {
                            "groupe": name,
                            "ville": config.get("ville", "Inconnue"),
                            "date_brute": str(item.get("startDate", "")).strip(),
                            "lieu": config.get("lieu", "Lieu inconnu"),
                            "source_url": str(item.get("url") or url),
                            "source_id": config.get("id") or config.get("source_key", "universel"),
                        }
                    )

        if len(events) > 0:
            print(f"✅ [JSON-LD] {len(events)} concerts trouves sur {url}")
            return events

        selectors = [
            "article",
            ".event",
            ".agenda-item",
            ".post",
            ".views-row",          
            ".node--type-event",   
            ".type-tribe_events",  
        ]

        candidates = []
        for selector in selectors:
            try:
                candidates.extend(soup.select(selector))
            except Exception:
                continue

        # Supprimer les doublons de noeuds
        candidates = list({id(node): node for node in candidates}.values())

        if not candidates:
            candidates = soup.find_all(["h2", "h3", "article"])[:50]

        for node in candidates:
            text_complet = " ".join(node.get_text(" ", strip=True).split())
            if len(text_complet) < 8:
                continue

            
            group_name = "Concert Inconnu"
            titre_tag = node.find(["h2", "h3", "h4", "strong", "b", "a"])
            if titre_tag:
                group_name = titre_tag.get_text(strip=True)
            else:
                group_name = text_complet.split("-")[0].strip()[:60]

            a_tag = node.find("a", href=True)
            lien = a_tag["href"] if a_tag else url
            if lien and lien.startswith("/"):
                base = re.match(r"https?://[^/]+", url)
                lien = base.group(0) + lien if base else url

            events.append(
                {
                    "groupe": group_name,
                    "ville": config.get("ville", "Inconnue"),
                    "date_brute": text_complet,
                    "lieu": config.get("lieu", "Lieu inconnu"),
                    "source_url": lien,
                    "source_id": config.get("id") or config.get("source_key", "universel_html"),
                }
            )

        print(f"⚠️ [HTML] {len(events)} elements candidats trouves sur {url}")
    except Exception as e:
        print(f"❌ [ERREUR] Impossible de scraper {url}: {e}")

    return events


def _as_list(value: Any) -> List[Any]:
    if isinstance(value, list):
        return value
    if value is None:
        return []
    return [value]


def _is_event_type(raw_type: Any) -> bool:
    for candidate in _as_list(raw_type):
        normalized = str(candidate or "").strip().lower()
        if normalized in {"event", "musicevent"}:
            return True
    return False


def _extract_jsonld_nodes(payload: Any) -> List[Dict[str, Any]]:
    """Extrait tous les objets JSON-LD potentiellement exploitables, y compris @graph."""
    nodes: List[Dict[str, Any]] = []

    def _walk(item: Any) -> None:
        if isinstance(item, list):
            for element in item:
                _walk(element)
            return
        if not isinstance(item, dict):
            return
        nodes.append(item)
        graph = item.get("@graph")
        if isinstance(graph, list):
            for graph_item in graph:
                _walk(graph_item)

    _walk(payload)
    return nodes


def _normalize_date_from_jsonld(item: Dict[str, Any]) -> str:
    """Normalise la date depuis JSON-LD avec fallback robuste."""
    try:
        start_date_raw = str(item.get("startDate") or "").strip()
    except Exception:
        start_date_raw = ""

    if start_date_raw:
        date_value = start_date_raw.replace("Z", "")
        if "T" not in date_value:
            date_value = f"{date_value}T20:00:00"
        return date_value

    try:
        blob = json.dumps(item, ensure_ascii=False)
    except Exception:
        blob = ""
    return extraire_date_html(blob)


def _extract_group_from_html_node(node: Any, fallback_text: str) -> str:
    """Extrait le nom du groupe via balises enfants logiques avant fallback brut."""
    if hasattr(node, "select"):
        for child in node.select("h2, h3, h4, strong, a"):
            child_text = " ".join(child.get_text(" ", strip=True).split())
            if len(child_text) >= 3:
                return child_text[:120]

    cleaned_fallback = " ".join((fallback_text or "").split())
    return cleaned_fallback[:120] if cleaned_fallback else ""


def _extract_html_events(config: Dict[str, Any], timeout: int = 12) -> List[Dict[str, Any]]:
    """Compatibilité interne: adapte extract_universal_events au format historique."""
    raw_events = extract_universal_events(config, timeout=timeout)
    source_key = str(config.get("source_key") or config.get("id") or config.get("lieu", "source")).lower().replace(" ", "-")

    events: List[Dict[str, Any]] = []
    for item in raw_events:
        date_brute = str(item.get("date_brute") or "").strip()
        events.append(
            {
                "groupe": item.get("groupe") or "Concert Inconnu",
                "ville": item.get("ville") or config.get("ville", "Inconnue"),
                "date": extraire_date_html(date_brute) if date_brute else "2026-06-01T20:00:00",
                "genre": ["metal"],
                "lieu": item.get("lieu") or config.get("lieu", "Lieu inconnu"),
                "source": f"html:{source_key}",
                "source_url": item.get("source_url") or config.get("url", ""),
                "date_brute": date_brute,
                "source_id": item.get("source_id") or config.get("id") or source_key,
            }
        )

    return events


def universel(
    url: str,
    source_id: str,
    ville: str = "France",
    lieu: str = "Source universelle",
    genre_hints: Optional[List[str]] = None,
    selectors: Optional[List[str]] = None,
    timeout: int = 12,
) -> List[Dict[str, Any]]:
  
    config: Dict[str, Any] = {
        "url": url,
        "ville": ville,
        "lieu": lieu,
        "source_key": source_id,
    }
    if genre_hints:
        config["genre_hints"] = genre_hints
    if selectors:
        config["selectors"] = selectors

    events = extract_universal_events(config, timeout=timeout)
    normalized_events: List[Dict[str, Any]] = []

    for event in events:
        date_brute = str(event.get("date_brute") or "").strip()
        normalized_date = str(event.get("date") or "").strip()
        if not normalized_date:
            normalized_date = extraire_date_html(date_brute)

        normalized_events.append(
            {
                "groupe": event.get("groupe") or f"Event {lieu}",
                "ville": event.get("ville") or ville,
                "date": normalized_date or "2026-06-01T20:00:00",
                "genre": event.get("genre") or ["metal"],
                "lieu": event.get("lieu") or lieu,
                "source": f"universel:{source_id}",
                "source_id": source_id,
                "source_url": event.get("source_url") or url,
            }
        )

    return normalized_events

def scraper_rss_feeds():
    """Scrape RSS + HTML publics FR-first et renvoie des concerts standardisés."""
    concerts = []
    salles_fr = {
        nom_salle: config
        for nom_salle, config in SALLES_RSS.items()
        if config.get("country_code") == TARGET_COUNTRY_CODE
    }
    html_sources_fr = {
        key: config
        for key, config in PUBLIC_HTML_SOURCES.items()
        if config.get("country_code") == TARGET_COUNTRY_CODE
    }
    platform_sources_fr = {
        key: config
        for key, config in PLATFORM_HTML_SOURCES.items()
        if config.get("country_code") == TARGET_COUNTRY_CODE
    }
    
    print(
        f"[RSS] Scraping France-only ({len(salles_fr)} RSS) + "
        f"HTML salles ({len(html_sources_fr)}) + plateformes ({len(platform_sources_fr)})...\n"
    )
    
    for nom_salle, config in salles_fr.items():
        try:
            print(f"  [RSS] {nom_salle} ({config['ville']})...")
            
            feed = feedparser.parse(config['url'])
            
            if not feed.entries:
                print(f"    [WARN] Aucun evenement trouve")
                continue
            
            concerts_salle = 0
            
            for entry in feed.entries:
                titre = entry.get('title', '')
                description = entry.get('description', '') or entry.get('summary', '')
                
                # Filtrer seulement les concerts metal/rock
                if not detecter_genre_metal(titre, description):
                    continue
                
                # Extraire le nom du groupe (souvent avant " - " ou " | ")
                groupe = titre
                if ' - ' in titre:
                    groupe = titre.split(' - ')[0].strip()
                elif ' | ' in titre:
                    groupe = titre.split(' | ')[0].strip()
                
                # Détecter le sous-genre
                texte_complet = (titre + " " + description).lower()
                genre = ["metal"]
                if 'metalcore' in texte_complet:
                    genre = ["metalcore"]
                elif 'deathcore' in texte_complet:
                    genre = ["deathcore"]
                elif 'hardcore' in texte_complet:
                    genre = ["hardcore"]
                elif 'death metal' in texte_complet:
                    genre = ["death-metal"]
                
                concerts.append({
                    "groupe": groupe,
                    "ville": config['ville'],
                    "date": extraire_date(entry),
                    "genre": genre,
                    "lieu": config.get("lieu", nom_salle),
                    "source": f"rss:{nom_salle}",
                    "source_url": config["url"],
                })
                
                concerts_salle += 1
            
            if concerts_salle > 0:
                print(f"    [OK] {concerts_salle} concerts metal trouves")
            else:
                print(f"    [INFO] Pas de concerts metal")
            
            time.sleep(1)  # Respecter les serveurs
            
        except Exception as e:
            print(f"    [ERROR] Erreur: {e}")
            continue

    print("\n[HTML] Scraping pages publiques...\n")
    for key, config in html_sources_fr.items():
        config = {**config, "source_key": key}
        print(f"  [HTML] {key} ({config['ville']})...")
        events = _extract_html_events(config)
        if events:
            concerts.extend(events)
            print(f"    [OK] {len(events)} evenements metal detectes")
        else:
            print("    [INFO] Aucun evenement exploitable")
        time.sleep(0.8)

    print("\n[PLATFORMS] Scraping plateformes metal/ticketing...\n")
    for key, config in platform_sources_fr.items():
        config = {**config, "source_key": key}
        print(f"  [PLATFORM] {key} ({config['lieu']})...")
        events = _extract_html_events(config)
        if events:
            concerts.extend(events)
            print(f"    [OK] {len(events)} evenements detectes")
        else:
            print("    [INFO] Aucun evenement exploitable")
        time.sleep(0.8)
    
    print(f"\n[TOTAL] {len(concerts)} concerts trouves via RSS+HTML+PLATFORMS\n")
    return concerts
