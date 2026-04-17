import requests
import urllib3
from bs4 import BeautifulSoup
import time
from typing import List, Dict

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

def scrape_lylo_pages(max_pages: int = 5) -> List[Dict]:
    """
    Scrape l'agenda de Lylo.fr sur plusieurs pages.
    Par défaut, limité à 5 pages pour les tests. Pour la prod, tu peux augmenter.
    """
    base_url = "https://www.lylo.fr/agenda-concerts"
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
    }
    
    # On définit les genres qui nous intéressent (les "Chevaux de Troie" + la Niche)
    genres_cibles = ['rock', 'metal', 'hardcore', 'punk', 'stoner', 'doom']
    
    tous_les_concerts = []
    
    print(f"🚀 Lancement de l'aspiration Lylo (Max {max_pages} pages)...")

    for page in range(1, max_pages + 1):
        url = f"{base_url}?page={page}"
        print(f"  -> Aspiration de la page {page}...")
        
        response = requests.get(url, headers=headers, verify=False)

        # Si la page n'existe pas ou bloque, on arrête la boucle
        if response.status_code != 200:
            print(f"❌ Erreur HTTP {response.status_code} sur la page {page}. Arrêt.")
            break
            
        soup = BeautifulSoup(response.text, 'html.parser')
        
        # On attrape tous les blocs "event"
        events = soup.find_all('div', class_='event')
        
        # Si la page est vide d'événements, c'est qu'on a atteint la fin de l'agenda
        if not events:
            print("  ℹ️ Plus de concerts trouvés. Fin de l'aspiration.")
            break
            
        for event in events:
            # 1. Le Filtre Intra-Scraper (VITAL pour la qualité de la donnée)
            category_tag = event.find('span', class_='category')
            genre = category_tag.text.strip().lower() if category_tag else "inconnu"
            
            # Si ce n'est pas notre came, on passe au suivant direct
            if genre not in genres_cibles:
                continue

            # 2. Extraction des données
            title_tag = event.find('h3')
            link_tag = title_tag.find('a') if title_tag else None
            
            groupe = title_tag.text.strip() if title_tag else "Groupe Inconnu"
            
            # Gestion de l'URL absolue
            source_url = link_tag.get('href') if link_tag else ""
            if source_url and source_url.startswith('/'):
                source_url = f"https://www.lylo.fr{source_url}"
                
            lieu_tag = event.find('span', class_='place-name')
            lieu = lieu_tag.text.strip() if lieu_tag else "Lieu Inconnu"
            
            ville_tag = event.find('span', class_='address')
            ville = ville_tag.text.strip() if ville_tag else "Paris" # Par défaut
            
            # 3. Le statut "Complet"
            price_tag = event.find('p', class_='price')
            is_sold_out = False
            if price_tag and "complet" in price_tag.text.lower():
                is_sold_out = True
                
            # 4. Le "Senior Move" : Trouver la date qui est au-dessus du concert
            date_raw = ""
            # find_previous_sibling cherche la première balise <div class="day"> juste au-dessus
            day_div = event.find_previous_sibling('div', class_='day')
            if day_div and day_div.has_attr('data-date'):
                date_raw = day_div['data-date'] # Format YYYY-MM-DD parfait pour SQLite
            
            # On stocke dans notre format standardisé
            tous_les_concerts.append({
                "groupe": groupe,
                "date_brute": date_raw,
                "genre": genre,
                "lieu": lieu,
                "ville": ville,
                "source_url": source_url,
                "is_sold_out": is_sold_out,
                "source_id": "lylo_paris"
            })
            
        # Comportement civique : On ne bombarde pas le serveur pour éviter le ban IP
        time.sleep(1)

    print(f"\n✅ Terminé ! {len(tous_les_concerts)} concerts métal/rock trouvés sur {page} page(s).")
    return tous_les_concerts

# Test local
if __name__ == "__main__":
    resultats = scrape_lylo_pages(max_pages=2) # On teste sur 2 pages
    for r in resultats[:10]: # On affiche les 10 premiers pour vérifier
        statut = "[COMPLET]" if r['is_sold_out'] else ""
        print(f"{r['date_brute']} - {r['groupe']} ({r['genre']}) @ {r['lieu']} {statut}")