import feedparser
import re
import json
import os
import sys
from datetime import datetime
import time
import requests
import urllib3
from bs4 import BeautifulSoup
from typing import Any, Dict, List, Optional

try:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

# Tolérance SSL pour petites infrastructures mal configurées.
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

SOURCES_FILE = os.path.join(os.path.dirname(__file__), "..", "sources.json")
TARGET_COUNTRY_CODE = "FR"


def _load_sources_catalog() -> List[Dict[str, Any]]:
    try:
        with open(SOURCES_FILE, "r", encoding="utf-8") as handle:
            payload = json.load(handle)
        return payload if isinstance(payload, list) else []
    except FileNotFoundError:
        print(f"[WARN] Fichier sources introuvable: {SOURCES_FILE}")
    except json.JSONDecodeError as exc:
        print(f"[WARN] JSON invalide dans {SOURCES_FILE}: {exc}")
    except Exception as exc:
        print(f"[WARN] Impossible de charger {SOURCES_FILE}: {exc}")
    return []


def _source_country_code(source: Dict[str, Any]) -> str:
    return str(source.get("country_code") or source.get("country") or "").strip().upper()


def _infer_source_city(source: Dict[str, Any]) -> str:
    for field_name in ["ville", "city"]:
        raw_value = str(source.get(field_name) or "").strip()
        if raw_value:
            return raw_value

    name = str(source.get("name") or "").strip()
    match = re.search(r"\(([^()]+)\)", name)
    if match:
        return match.group(1).strip()

    country_code = _source_country_code(source)
    if country_code == TARGET_COUNTRY_CODE:
        return "France"

    fallback_country = str(source.get("country") or source.get("country_code") or "France").strip()
    return fallback_country or "France"


def _build_runtime_source_config(source: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    source_id = str(source.get("id") or "").strip()
    url = str(source.get("url") or "").strip()

    if not source_id or not url:
        return None

    return {
        "id": source_id,
        "url": url,
        "ville": _infer_source_city(source),
        "lieu": str(source.get("lieu") or source.get("venue") or source.get("name") or source_id).strip(),
        "country_code": _source_country_code(source) or TARGET_COUNTRY_CODE,
        "genre_hints": source.get("genre_hints") if isinstance(source.get("genre_hints"), list) else None,
        "selectors": source.get("selectors") if isinstance(source.get("selectors"), list) else None,
        "parser_type": str(source.get("parser_type") or "").strip().lower(),
    }


def _load_scraper_source_groups() -> tuple[Dict[str, Dict[str, Any]], Dict[str, Dict[str, Any]]]:
    rss_sources: Dict[str, Dict[str, Any]] = {}
    universal_sources: Dict[str, Dict[str, Any]] = {}

    for source in _load_sources_catalog():
        config = _build_runtime_source_config(source)
        if not config:
            continue
        if config.get("country_code") != TARGET_COUNTRY_CODE:
            continue

        source_id = config["id"]
        parser_type = config.get("parser_type")

        if parser_type == "rss_feed":
            rss_sources[source_id] = config
        elif parser_type in {"universel", "universal", "generic_html", "wix"}:
            universal_sources[source_id] = config

    return rss_sources, universal_sources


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
    salles_fr, universal_sources_fr = _load_scraper_source_groups()

    if not salles_fr and not universal_sources_fr:
        print("[WARN] Aucune source RSS/universelle chargee depuis sources.json")
        return concerts
    
    print(
        f"[RSS] Scraping config-driven ({len(salles_fr)} RSS) + "
        f"{len(universal_sources_fr)} sources universelles...\n"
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

    print("\n[UNIVERSEL] Scraping pages HTML configurees...\n")
    for key, config in universal_sources_fr.items():
        config = {**config, "source_key": key}
        print(f"  [UNIVERSEL] {key} ({config['lieu']})...")
        events = _extract_html_events(config)
        if events:
            concerts.extend(events)
            print(f"    [OK] {len(events)} evenements detectes")
        else:
            print("    [INFO] Aucun evenement exploitable")
        time.sleep(0.8)
    
    print(f"\n[TOTAL] {len(concerts)} concerts trouves via RSS+UNIVERSEL\n")
    return concerts


if __name__ == "__main__":
    print("[RUN] Lancement manuel du scraper RSS/HTML universel...")
    results = scraper_rss_feeds()
    print(f"[DONE] {len(results)} concerts recuperes")
    for row in results[:5]:
        group = row.get("groupe") or row.get("name") or "Unknown"
        city = row.get("ville") or row.get("city") or "Unknown"
        date = row.get("date") or row.get("date_brute") or "Unknown"
        print(f"  - {group} | {city} | {date}")
