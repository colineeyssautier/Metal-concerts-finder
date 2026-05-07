from seleniumbase import SB
from bs4 import BeautifulSoup
import re
import sys
import time
import random

def scrape_concerts_metal(
    base_url="https://www.concerts-metal.com/next_fr.html",
    source_id="metal-concerts-fr",
    max_pages=48,
):
    all_results = []
    print(f"🚀 Démarrage de l'aspiration avec SeleniumBase (Undetected Mode)...")

    # headless=False sur Windows pour mieux tromper Cloudflare, True en production (Docker)
    headless = sys.platform != "win32"
    with SB(uc=True, headless=headless) as sb:
        
        for num_page in range(1, max_pages + 1):
            if num_page == 1:
                url = base_url
            else:
                url = base_url.replace(".html", f"_p{num_page}.html")
                
            print(f"[*] Analyse de la page {num_page} : {url}")
            
            try:
                # Cette commande spéciale contourne activement les blocages
                sb.uc_open_with_reconnect(url, 4) 
                
                # On attend quelques secondes pour laisser la page charger
                time.sleep(3)
                
                # sb.get_current_url() récupère l'URL finale affichée
                if "check_bot" in sb.get_current_url():
                    print("[!] Cloudflare résiste toujours ! Essaie de cocher la case manuellement si elle apparaît.")
                    time.sleep(10) # 10 sec pour te laisser le temps de cliquer si besoin
                    
                    if "check_bot" in sb.get_current_url():
                        print("[!] Échec critique. On arrête tout.")
                        break

                # On récupère le code HTML complet de la page
                html_content = sb.get_page_source()

            except Exception as e:
                print(f"[!] Erreur de connexion à la page {num_page}: {e}")
                break 

            # --- LE PARSING RESTE IDENTIQUE ---
            soup = BeautifulSoup(html_content, 'html.parser')
            
            concerts = soup.find_all('div', attrs={'itemtype': 'https://schema.org/MusicEvent'})
            
            if not concerts:
                print("[*] Plus aucun concert trouvé, fin du scraping.")
                break

            for concert in concerts:
                name_meta = concert.find('meta', attrs={'itemprop': 'name'})
                name = name_meta['content'] if name_meta else "Inconnu"
                
                date_meta = concert.find('meta', attrs={'itemprop': 'startDate'})
                date_iso = date_meta['content'] if date_meta else None
                
                city_meta = concert.find('meta', attrs={'itemprop': 'addressLocality'})
                city = city_meta['content'] if city_meta else "Inconnue"
                
                location_div = concert.find('div', attrs={'itemprop': 'location'})
                venue_meta = location_div.find('meta', attrs={'itemprop': 'name'}) if location_div else None
                venue = venue_meta['content'] if venue_meta else None

                # Prix depuis schema.org Offer
                prix = None
                offer_div = concert.find(attrs={'itemtype': 'https://schema.org/Offer'})
                if not offer_div:
                    offer_div = concert.find(attrs={'itemtype': 'http://schema.org/Offer'})
                if offer_div:
                    price_meta = offer_div.find('meta', attrs={'itemprop': 'price'})
                    currency_meta = offer_div.find('meta', attrs={'itemprop': 'priceCurrency'})
                    if price_meta and price_meta.get('content'):
                        currency = currency_meta['content'] if currency_meta else 'EUR'
                        prix = f"{price_meta['content']} {currency}"
                # Fallback : texte contenant "€" ou "euros" dans la card
                if not prix:
                    card_text = concert.get_text(" ", strip=True)
                    m = re.search(r'(\d+(?:[.,]\d+)?)\s*[€]', card_text)
                    if m:
                        prix = f"{m.group(1)} EUR"
                
                genres_trouves = []
                for li in concert.find_all('li'):
                    a_tag = li.find('a')
                    if a_tag:
                        nom_groupe = a_tag.text
                        texte_complet = li.get_text(strip=True)
                        sous_genre = texte_complet.replace(nom_groupe, '').strip().strip("()")
                        for sg in sous_genre.split(","):
                            sg = sg.strip().strip("()")
                            if sg:
                                genres_trouves.append(sg)

                genre_final = list(set(genres_trouves)) if genres_trouves else ["Metal"]
                
                detail_link = concert.find('a', string=lambda text: text and "Voir le détail" in text)
                if detail_link and detail_link.has_attr('href'):
                    source_url_event = f"https://www.concerts-metal.com/{detail_link['href']}"
                else:
                    source_url_event = url

                event = {
                    "name": name,
                    "date": date_iso,
                    "city": city,
                    "lieu": venue,
                    "lieu_nom": venue,
                    "prix": prix,
                    "genre": genre_final,
                    "source_url": source_url_event,
                    "source_id": source_id,
                    "source": source_id,
                }
                
                all_results.append(event)
            
            temps_pause = random.uniform(2.5, 5.5) # Pause aléatoire entre 2.5 et 5.5 secondes
            print(f"[*] Pause de {temps_pause:.2f} secondes pour imiter un humain...")
            time.sleep(temps_pause)
        return all_results

# BLOC DE TEST
if __name__ == "__main__":
    # Test local sur 2 pages
    resultats = scrape_concerts_metal(max_pages=2)
    
    print("\n--- RÉSULTATS DU TEST ---")
    for r in resultats[:5]:
        print(f"🎸 {r['name']}")
        print(f"    📍 {r['lieu']} ({r['city']}) le {r['date']}")
        print(f"    🤘 Styles: {r['genre']}")
        print(f"    🔗 Lien: {r['source_url']}\n")
        
    print(f"✅ Total récupéré : {len(resultats)} concerts.")