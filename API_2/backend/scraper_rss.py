"""Scraper RSS : récupère les concerts depuis des flux RSS de salles France-only."""
import feedparser
import re
import json
from datetime import datetime
import time
import requests
from bs4 import BeautifulSoup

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


def _extract_html_events(config, timeout=12):
    events = []
    try:
        response = requests.get(config["url"], timeout=timeout, headers={"User-Agent": "metal-finder-bot/1.0"})
        if response.status_code != 200:
            return events

        soup = BeautifulSoup(response.text, "html.parser")
        selectors = config.get("selectors") or ["article", ".event", ".agenda-item", "li", ".post"]
        candidates = []
        for selector in selectors:
            candidates.extend(soup.select(selector))
        # dedupe by object id while preserving order
        seen_nodes = set()
        deduped_candidates = []
        for node in candidates:
            node_id = id(node)
            if node_id in seen_nodes:
                continue
            seen_nodes.add(node_id)
            deduped_candidates.append(node)
        candidates = deduped_candidates
        if not candidates:
            candidates = soup.find_all(["a", "h2", "h3", "li"])[:120]

        MERCH_PATTERNS = re.compile(
            r"(?i)\b(t-shirt|hoodie|sweatshirt|mug|poster|tote|cap|beanie|patch|sticker"
            r"|short|polo|jacket|veste|casquette|bonnet|sac|pochette"
            r"|\d+[,\.]\d{2}\s*€|\d+\s*€|\$\d+)\b"
        )
        for node in candidates[:140]:
            text = " ".join(node.get_text(" ", strip=True).split())
            if len(text) < 8:
                continue
            # Exclure les items de merchandising
            if MERCH_PATTERNS.search(text):
                continue
            hints = [h.lower() for h in config.get("genre_hints", [])]
            text_lower = text.lower()
            hint_match = any(h in text_lower for h in hints) if hints else False
            if not detecter_genre_metal(text) and not hint_match:
                continue

            a_tag = node.find("a") if hasattr(node, "find") else None
            url = a_tag.get("href") if a_tag else config["url"]
            if url and url.startswith("/"):
                base = re.match(r"https?://[^/]+", config["url"])
                if base:
                    url = base.group(0) + url

            # Heuristique simple pour nom d'artiste
            group = text.split(" - ")[0].split(" | ")[0].strip()
            if len(group) > 120:
                group = group[:120]

            source_key = config.get("source_key") or config['lieu'].lower().replace(' ', '-')

            events.append({
                "groupe": group or f"Event {config['lieu']}",
                "ville": config["ville"],
                "date": extraire_date_html(text),
                "genre": ["metal"],
                "lieu": config["lieu"],
                "source": f"html:{source_key}",
                "source_url": url or config["url"],
            })

        # Fallback JSON-LD Event schema (utile pour sites modernes)
        for script in soup.find_all("script", attrs={"type": "application/ld+json"}):
            raw = script.string or script.get_text("", strip=True)
            if not raw:
                continue
            try:
                payload = json.loads(raw)
            except Exception:
                continue

            items = payload if isinstance(payload, list) else [payload]
            for item in items:
                if not isinstance(item, dict):
                    continue
                if str(item.get("@type", "")).lower() != "event":
                    continue

                name = str(item.get("name") or "").strip()
                if not name:
                    continue

                text_blob = json.dumps(item, ensure_ascii=False)
                hints = [h.lower() for h in config.get("genre_hints", [])]
                if not detecter_genre_metal(name, text_blob) and not any(h in text_blob.lower() for h in hints):
                    continue

                start_date = str(item.get("startDate") or "").strip()
                if start_date:
                    date_value = start_date.replace("Z", "")
                    if "T" not in date_value:
                        date_value = date_value + "T20:00:00"
                else:
                    date_value = extraire_date_html(text_blob)

                source_key = config.get("source_key") or config['lieu'].lower().replace(' ', '-')
                source_url = str(item.get("url") or config["url"])

                events.append({
                    "groupe": name,
                    "ville": config["ville"],
                    "date": date_value,
                    "genre": ["metal"],
                    "lieu": config["lieu"],
                    "source": f"html:{source_key}",
                    "source_url": source_url,
                })
    except Exception:
        return events

    return events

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
