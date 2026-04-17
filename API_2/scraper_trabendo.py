from bs4 import BeautifulSoup
from typing import List, Dict

def parse_trabendo_html(html_content: str) -> List[Dict]:
    """
    Extrait les concerts depuis le HTML de la page programmation du Trabendo.
    """
    # 1. On charge le HTML dans BeautifulSoup
    soup = BeautifulSoup(html_content, 'html.parser')
    concerts = []

    # 2. On isole chaque "carte" de concert (en regardant ton code, c'est la balise <a>)
    # L'attribut 'class' est 'link-act event'
    events = soup.find_all('a', class_='link-act event')

    for event in events:
        # --- EXTRACTION SÉCURISÉE ---
        # On utilise .find() et on vérifie si la balise existe avant d'appeler .text
        
        # Le Nom du Groupe
        name_tag = event.find('h3', class_='name-event')
        name = name_tag.text.strip() if name_tag else "Groupe Inconnu"

        # La Date brute (ex: "23 ― avril 2026")
        date_tag = event.find('h2', class_='date-event')
        date_raw = date_tag.text.strip() if date_tag else ""

        # Le Style Musical (Crucial pour ton filtre Metal !)
        style_tag = event.find('h5', class_='style')
        style = style_tag.text.strip().lower() if style_tag else "inconnu"

        # Vérification du Sold Out (La classe 'complet' existe-t-elle ?)
        is_sold_out = bool(event.find('div', class_='complet'))

        # L'URL du concert
        url = event.get('href', '')

        # --- ASSEMBLAGE ---
        concerts.append({
            "groupe": name,
            "date_brute": date_raw, # Il faudra nettoyer cette date dans ton ai_agent
            "genre": style,
            "is_sold_out": is_sold_out,
            "source_url": url,
            "lieu": "Le Trabendo",
            "ville": "Paris"
        })

    return concerts

# --- BLOC DE TEST LOCAL ---
if __name__ == "__main__":
    import requests
    
    # On simule un navigateur pour ne pas se faire bloquer
    headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'}
    url_cible = "https://www.letrabendo.net/programmation/"
    
    print("📡 Téléchargement de la page...")
    response = requests.get(url_cible, headers=headers)
    
    if response.status_code == 200:
        print("✅ Page récupérée. Extraction des données...\n")
        resultats = parse_trabendo_html(response.text)
        
        for c in resultats:
            statut = "🔴 COMPLET" if c['is_sold_out'] else "🟢 DISPO"
            print(f"[{statut}] {c['date_brute']} | {c['groupe']} ({c['genre']})")
    else:
        print(f"❌ Erreur HTTP : {response.status_code}")