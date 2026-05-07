import re
import time
import random

import httpx
from bs4 import BeautifulSoup

from ticket_finder import HEADERS, find_ticket_link


def scrape_razibus_page(url, source_id="razibus"):
    print(f"[*] Scraping de : {url}")

    concerts_data = []

    with httpx.Client(headers=HEADERS, follow_redirects=True, timeout=15.0) as client:
        try:
            response = client.get(url)
            response.raise_for_status()
        except httpx.HTTPStatusError as exc:
            print(f"[ERREUR] HTTP {exc.response.status_code} pour {url}")
            return []
        except httpx.RequestError as exc:
            print(f"[ERREUR CRITIQUE] Connexion échouée : {exc}")
            return []

        soup = BeautifulSoup(response.text, "html.parser")
        # Razibus utilise <li itemscope itemtype="http://www.schema.org/MusicEvent">
        events = soup.select('[itemscope][itemtype*="MusicEvent"]')
        print(f"[*] {len(events)} événements trouvés sur la page de liste")

        for event in events:
            name_tag = event.select_one('[itemprop="name"]')
            name = name_tag.get_text(strip=True) if name_tag else "Nom Inconnu"

            # URL de la fiche détaillée (niveau 1)
            url_tag = event.select_one('a[itemprop="url"]')
            detail_url = url_tag.get("href") if url_tag else ""

            # Résolution URL relative → absolue
            if detail_url and detail_url.startswith("/"):
                import re
                base_match = re.match(r"https?://[^/]+", str(response.url))
                detail_url = (base_match.group(0) if base_match else "") + detail_url

            date_tag = event.select_one('[itemprop="startDate"]')
            date_iso = date_tag.get("content") if date_tag else None

            # La ville est dans le title du lien : "... à Montreuil (93)"
            city = "Ville Inconnue"
            address = ""
            url_tag_title = url_tag.get("title", "") if url_tag else ""
            m_city = re.search(r"\s+[aà]\s+([^(]+?)(?:\s*\(\d+\))?$", url_tag_title, re.IGNORECASE)
            if m_city:
                city = m_city.group(1).strip()

            if not date_iso:
                continue

            # Deep scraping (niveau 2) : chercher le lien de billetterie sur la fiche
            ticket_url = detail_url
            if detail_url:
                print(f"    [->] Deep scrape : {name} ({detail_url})")
                ticket_url = find_ticket_link(detail_url, client=client, sleep_sec=1.0)

            concerts_data.append(
                {
                    "source_id": source_id,
                    "name": name,
                    "date": date_iso,
                    "city": city,
                    "address": address,
                    "source_url": ticket_url,
                }
            )

    return concerts_data


if __name__ == "__main__":
    target_url = "https://razibus.net/evenements-a-venir.php"

    data = scrape_razibus_page(target_url, source_id="razibus")

    for concert in data:
        print(f"-> {concert['date']} | {concert['city']} | {concert['name']} | {concert['source_url']}")

    print(f"\n[SUCCES] {len(data)} concerts extraits et normalisés.")

    sleep_time = random.uniform(1.5, 3.0)
    print(f"[*] Pause finale de {sleep_time:.2f} secondes...")
    time.sleep(sleep_time)
