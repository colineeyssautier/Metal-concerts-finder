"""
Utilitaire de deep scraping pour trouver des liens de billetterie.

Stratégie à deux niveaux :
  1. Visiter la page de détail du concert
  2. Chercher un lien vers une plateforme de billetterie connue
  3. Fallback : retourner l'URL de la fiche si aucun lien trouvé
"""

import re
import time
from typing import Optional
from urllib.parse import urlparse

import httpx
from bs4 import BeautifulSoup

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "fr-FR,fr;q=0.9,en;q=0.8",
}

# Plateformes de billetterie connues — ordre du plus spécifique au plus général
TICKET_DOMAINS = [
    "weezevent.com",
    "helloasso.com",
    "seetickets.com",
    "digitick.com",
    "yurplan.com",
    "fnacspectacles.com",
    "ticketmaster.fr",
    "eventbrite.fr",
    "shotgun.live",
    "billetweb.fr",
    "festik.net",
    "mapado.com",
]

# Mots-clés dans le path/texte pour les liens sans domaine dédié
TICKET_PATH_KEYWORDS = re.compile(
    r"\b(billetteri[e]?|ticket[s]?|billet[s]?|achat|buy|reservation|booking)\b",
    re.IGNORECASE,
)


def _is_ticket_link(href: str) -> bool:
    """Retourne True si href pointe vers une billetterie connue."""
    if not href or href.startswith("#"):
        return False
    href_lower = href.lower()
    if any(domain in href_lower for domain in TICKET_DOMAINS):
        return True
    parsed = urlparse(href)
    path_and_query = (parsed.path or "") + "?" + (parsed.query or "")
    return bool(TICKET_PATH_KEYWORDS.search(path_and_query))


def find_ticket_link(
    detail_url: str,
    client: Optional[httpx.Client] = None,
    sleep_sec: float = 1.0,
) -> str:
    """
    Visite `detail_url` et retourne le premier lien de billetterie trouvé.
    Retourne `detail_url` si aucun lien n'est trouvé ou en cas d'erreur.

    Args:
        detail_url:  URL de la fiche concert à visiter.
        client:      httpx.Client existant (recommandé pour réutiliser la connexion).
                     Si None, une requête one-shot est effectuée.
        sleep_sec:   Pause de politesse APRÈS la requête.
    """
    if not detail_url:
        return detail_url

    try:
        if client is not None:
            response = client.get(detail_url, headers=HEADERS)
        else:
            response = httpx.get(detail_url, headers=HEADERS, timeout=15.0, follow_redirects=True)

        response.raise_for_status()
        soup = BeautifulSoup(response.text, "html.parser")

        # Chercher d'abord les ancres dont le texte ou la classe suggère la billetterie
        for anchor in soup.find_all("a", href=True):
            href = anchor["href"]
            if _is_ticket_link(href):
                # Résolution des URLs relatives
                if href.startswith("/"):
                    parsed_base = urlparse(str(response.url))
                    href = f"{parsed_base.scheme}://{parsed_base.netloc}{href}"
                print(f"    [TICKET] Lien billetterie trouvé : {href}")
                return href

    except httpx.HTTPStatusError as exc:
        print(f"    [WARN] deep-scrape HTTP {exc.response.status_code} pour {detail_url}")
    except httpx.RequestError as exc:
        print(f"    [WARN] deep-scrape connexion échouée pour {detail_url}: {exc}")
    except Exception as exc:
        print(f"    [WARN] deep-scrape erreur inattendue pour {detail_url}: {exc}")
    finally:
        time.sleep(sleep_sec)

    # Fallback : retourner la fiche détaillée (pas l'URL de liste)
    return detail_url
