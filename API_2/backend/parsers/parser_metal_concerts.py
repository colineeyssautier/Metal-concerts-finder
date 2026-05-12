import re
import time
import random
import sys
from bs4 import BeautifulSoup


def scrape_concerts_metal(
    base_url="https://www.concerts-metal.com/next_fr.html",
    source_id="metal-concerts-fr",
    max_pages=60,
):
    from seleniumbase import SB

    all_results = []
    headless = sys.platform != "win32"
    extra_args = "--no-sandbox,--disable-dev-shm-usage,--disable-gpu" if headless else ""

    print(f"Scraping concerts-metal.com (headless={headless}, {max_pages} pages max)...")

    with SB(uc=True, headless=headless, chromium_arg=extra_args) as sb:
        for num_page in range(1, max_pages + 1):
            url = base_url if num_page == 1 else base_url.replace(".html", f"_p{num_page}.html")
            print(f"[*] Page {num_page}: {url}")

            cloudflare_retries = 0
            html_content = None
            while cloudflare_retries < 3:
                try:
                    sb.uc_open_with_reconnect(url, 8)
                    time.sleep(5)

                    current_url = sb.get_current_url()
                    title = sb.get_title()
                    if "check_bot" in current_url or "Human Verification" in title or "Just a moment" in title:
                        cloudflare_retries += 1
                        print(f"[!] Cloudflare blocking (attempt {cloudflare_retries}/3), waiting 15s...")
                        time.sleep(15)
                        continue

                    html_content = sb.get_page_source()
                    break
                except Exception as e:
                    print(f"[!] Error page {num_page}: {e}")
                    html_content = None
                    break

            if html_content is None:
                print("[!] Could not load page, stopping.")
                break

            if len(html_content) < 3000:
                print(f"[!] Page {num_page} suspiciously small ({len(html_content)} chars), likely blocked.")
                break

            soup = BeautifulSoup(html_content, "html.parser")
            concerts = soup.find_all("div", attrs={"itemtype": "https://schema.org/MusicEvent"})

            if not concerts:
                print(f"[*] No more concerts at page {num_page}, done.")
                break

            print(f"[*] {len(concerts)} concerts found page {num_page}")

            for concert in concerts:
                name_meta = concert.find("meta", attrs={"itemprop": "name"})
                name = name_meta["content"] if name_meta else "Inconnu"

                date_meta = concert.find("meta", attrs={"itemprop": "startDate"})
                date_iso = date_meta["content"] if date_meta else None

                city_meta = concert.find("meta", attrs={"itemprop": "addressLocality"})
                city = city_meta["content"] if city_meta else "Inconnue"

                location_div = concert.find("div", attrs={"itemprop": "location"})
                venue_meta = location_div.find("meta", attrs={"itemprop": "name"}) if location_div else None
                venue = venue_meta["content"] if venue_meta else None

                prix = None
                for offer_type in ["https://schema.org/Offer", "http://schema.org/Offer"]:
                    offer_div = concert.find(attrs={"itemtype": offer_type})
                    if offer_div:
                        price_meta = offer_div.find("meta", attrs={"itemprop": "price"})
                        currency_meta = offer_div.find("meta", attrs={"itemprop": "priceCurrency"})
                        if price_meta and price_meta.get("content"):
                            currency = currency_meta["content"] if currency_meta else "EUR"
                            prix = f"{price_meta['content']} {currency}"
                        break
                if not prix:
                    card_text = concert.get_text(" ", strip=True)
                    m = re.search(r"(\d+(?:[.,]\d+)?)\s*[€]", card_text)
                    if m:
                        prix = f"{m.group(1)} EUR"

                groupes_trouves = []
                genres_trouves = []
                for li in concert.find_all("li"):
                    a_tag = li.find("a")
                    if a_tag:
                        nom_groupe = a_tag.text.strip()
                        if nom_groupe:
                            groupes_trouves.append(nom_groupe)
                        texte_complet = li.get_text(strip=True)
                        sous_genre = texte_complet.replace(nom_groupe, "").strip().strip("()")
                        for sg in sous_genre.split(","):
                            sg = sg.strip().strip("()")
                            if sg:
                                genres_trouves.append(sg)

                genre_final = list(set(genres_trouves)) if genres_trouves else ["Metal"]

                detail_link = concert.find("a", string=lambda t: t and "Voir le détail" in t)
                source_url_event = (
                    f"https://www.concerts-metal.com/{detail_link['href']}"
                    if detail_link and detail_link.has_attr("href")
                    else url
                )

                groupe_nom = groupes_trouves[0] if groupes_trouves else name

                all_results.append({
                    "groupe": groupe_nom,
                    "date": date_iso,
                    "ville": city,
                    "lieu": venue,
                    "lieu_nom": venue,
                    "prix": prix,
                    "genre": genre_final,
                    "source_url": source_url_event,
                    "source_id": source_id,
                    "source": source_id,
                })

            time.sleep(random.uniform(2.5, 4.0))

    print(f"Total retrieved: {len(all_results)} concerts.")
    return all_results


if __name__ == "__main__":
    resultats = scrape_concerts_metal(max_pages=2)
    print("\n--- RESULTS ---")
    for r in resultats[:5]:
        print(f"  {r['name']} | {r['city']} | {r['date']} | {r['genre']}")
    print(f"\nTotal: {len(resultats)} concerts.")
