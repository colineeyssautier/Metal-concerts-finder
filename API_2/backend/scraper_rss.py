"""Scraper RSS : récupère les concerts depuis des flux RSS de salles France-only."""
import feedparser
import re
from datetime import datetime
import time

# Salles françaises avec flux RSS publics (100% légal)
SALLES_RSS = {
    # France
    "Bataclan": {"url": "https://www.bataclan.fr/feed/", "ville": "Paris", "country_code": "FR"},
    "Zenith Paris": {"url": "https://www.zenith-paris.com/feed/", "ville": "Paris", "country_code": "FR"},
    
    # Note: La plupart des salles n'ont pas de flux RSS public.
    # Les données principales viendront de Setlist.fm et Bandsintown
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

def scraper_rss_feeds():
    """Scrape les flux RSS des salles de concert (100% légal et gratuit)"""
    concerts = []
    salles_fr = {
        nom_salle: config
        for nom_salle, config in SALLES_RSS.items()
        if config.get("country_code") == TARGET_COUNTRY_CODE
    }
    
    print(f"🔍 Scraping des flux RSS France-only ({len(salles_fr)} salles configurées)...\n")
    
    for nom_salle, config in salles_fr.items():
        try:
            print(f"  📡 {nom_salle} ({config['ville']})...")
            
            feed = feedparser.parse(config['url'])
            
            if not feed.entries:
                print(f"    ⚠️ Aucun événement trouvé")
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
                    "genre": genre
                })
                
                concerts_salle += 1
            
            if concerts_salle > 0:
                print(f"    ✅ {concerts_salle} concerts metal trouvés")
            else:
                print(f"    ℹ️ Pas de concerts metal")
            
            time.sleep(1)  # Respecter les serveurs
            
        except Exception as e:
            print(f"    ❌ Erreur: {e}")
            continue
    
    print(f"\n📊 Total: {len(concerts)} concerts trouvés via RSS\n")
    return concerts
