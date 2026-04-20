import httpx
from bs4 import BeautifulSoup
import time
import random

def scrape_razibus_page(url, source_id="razibus"):
    print(f"[*] Scraping de : {url}")
    
    headers = {
        "User-Agent": "MetalFinderBot/1.0 (+https://metal-finder.online - Contact: admin@metal-finder.online)"
    }
    
    try:
        response = httpx.get(url, headers=headers, timeout=15.0)
        response.raise_for_status() 
    except httpx.RequestError as e:
        print(f"[ERREUR CRITIQUE] Connexion échouée : {e}")
        return []

    soup = BeautifulSoup(response.text, 'html.parser')
    
    events = soup.select('div.item[itemscope][itemtype*="MusicEvent"]')
    
    concerts_data = []
    
    for event in events:
        
        name_tag = event.select_one('[itemprop="name"]')
        name = name_tag.get_text(strip=True) if name_tag else "Nom Inconnu"
        
        # URL de la billetterie ou de l'event (très important pour ton business model)
        url_tag = event.select_one('a[itemprop="url"]')
        event_url = url_tag.get('href') if url_tag else ""
        
        
        date_tag = event.select_one('[itemprop="startDate"]')
        date_iso = date_tag.get('content') if date_tag else None
        
        # Localisation
        loc_tag = event.select_one('[itemprop="location"]')
        city = loc_tag.get_text(strip=True) if loc_tag else "Ville Inconnue"
        address = loc_tag.get('content') if loc_tag else ""
        
        # 4. Standardisation de la sortie 
        if date_iso: 
            concerts_data.append({
                "source_id": source_id,
                "name": name,
                "date": date_iso, # Format parfait pour SQLite: 2026-04-10
                "city": city,
                "address": address,
                "source_url": event_url
            })

    return concerts_data

if __name__ == "__main__":
    target_url = "https://razibus.net/evenements-a-venir.php"
    
    # Exécution du scraper
    data = scrape_razibus_page(target_url, source_id="razibus")
    
    for concert in data:
        print(f"-> {concert['date']} | {concert['city']} | {concert['name']}")
    
    print(f"\n[SUCCES] {len(data)} concerts extraits et normalisés.")
    
    sleep_time = random.uniform(1.5, 3.0)
    print(f"[*] Pause de politesse de {sleep_time:.2f} secondes...")
    time.sleep(sleep_time)