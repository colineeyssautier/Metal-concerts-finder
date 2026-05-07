"""
Orchestrateur de scraping piloté par sources.json

Rôle : Lire sources.json, boucler sur les sources actives,
et router chaque source vers le bon parser selon parser_type.

Architecture :
  1. ScraperService lit sources.json
  2. get_active_sources() retourne les sources actives
  3. run_scraping_cycle() boucle et scrape toutes les sources
  4. _scrape_source() route vers le bon parser (razibus, wordpress, etc.)
  5. _insert_concerts() insère les résultats dans la BD
"""

import json
import logging
import re
import sys
import uuid
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Optional, Set, Any
from sqlalchemy.orm import Session

try:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

# Import de la layer de base de données
from database import SessionLocal
import models

from scraper_razibus import scrape_razibus_page
from scraper_metalorgie import scrape_metalorgie_page
from scraper_lylo import scrape_lylo_pages
from scraper_setlistfm import scraper_setlistfm_par_ville
from parsers.parser_france_metal import scrape_france_metal
from parsers.parser_wordpress import scrape_wordpress_events
from parsers.parser_digitick import scrape_digitick_widget
from parsers.parser_metal_concerts import scrape_concerts_metal
from scraper_rss import universel as scrape_universel
from parsers.parser_hellfest import scrape_hellfest

logger = logging.getLogger(__name__)


class ScraperService:
    """
    Orchestrateur central de scraping.
    Responsabilités :
      • Charger sources.json
      • Filtrer les sources actives
      • Router chaque source vers son parser
      • Insérer les concerts dans la BD
    """

    def __init__(self):
        current_dir = Path(__file__).resolve().parent
        self.sources_file = current_dir / "sources.json"
        self.sources = self._load_sources()
        self.stats = {
            "sources_processed": 0,
            "total_concerts_found": 0,
            "total_concerts_inserted": 0,
            "errors": [],
        }
        self.last_parser_meta: Dict[str, Dict[str, Any]] = {}

    def _load_sources(self) -> List[Dict]:
        try:
            with open(self.sources_file, "r", encoding="utf-8-sig") as f:
                data = json.load(f)

            if not isinstance(data, list):
                raise ValueError(
                    f"Format invalide pour {self.sources_file}: racine JSON attendue de type list, reçu {type(data).__name__}."
                )

            print(f"📄 {len(data)} sources chargées depuis {self.sources_file.name}")
            return data

        except FileNotFoundError:
            logger.critical(
                "Erreur critique: impossible de lire sources.json (fichier introuvable: %s)",
                self.sources_file,
                exc_info=True,
            )
            raise
        except json.JSONDecodeError as e:
            logger.critical(
                "Erreur critique: impossible de parser sources.json (%s): %s",
                self.sources_file,
                e,
                exc_info=True,
            )
            raise
        except ValueError as e:
            logger.critical(
                "Erreur critique: contenu invalide dans sources.json (%s): %s",
                self.sources_file,
                e,
                exc_info=True,
            )
            raise

    def get_active_sources(self) -> List[Dict]:
        """Retourne only les sources avec is_active = true"""
        active = [s for s in self.sources if s.get("is_active", False)]
        return sorted(active, key=lambda x: x.get("priority", 0), reverse=True)

    def _normalize_concert(self, concert: Dict, source: Dict) -> Optional[Dict]:
        source_id = source.get("id", "unknown")

        group_name = (
            concert.get("groupe")
            or concert.get("name")
            or concert.get("raw_title")
            or (" + ".join(concert.get("bands", [])) if isinstance(concert.get("bands"), list) else None)
        )
        city = concert.get("ville") or concert.get("city")
        date_value = concert.get("date")

        if not group_name or not city or not date_value:
            return None

        genre_value = concert.get("genre")
        if not genre_value:
            # Si la source est métal-spécialisée, on propage ses genre_hints comme genre par défaut
            # pour éviter que le filtre métal rejette des concerts faute de tags
            raw_hints = source.get("genre_hints")
            genre_value = raw_hints if isinstance(raw_hints, list) and raw_hints else []
        elif isinstance(genre_value, str):
            genre_value = [genre_value]

        source_url = concert.get("source_url") or concert.get("url") or concert.get("ticket_url")

        normalized = {
            "groupe": group_name,
            "ville": city,
            "date": date_value,
            "genre": genre_value,
            "source": concert.get("source") or concert.get("source_id") or source_id,
            "source_url": source_url,
        }

        venue = concert.get("lieu") or concert.get("venue") or concert.get("address")
        if venue:
            normalized["lieu"] = venue
            normalized["lieu_nom"] = venue

        prix = concert.get("prix") or concert.get("price")
        if prix:
            normalized["prix"] = str(prix)

        if concert.get("lieu_lat") is not None and concert.get("lieu_lon") is not None:
            normalized["lieu_lat"] = concert.get("lieu_lat")
            normalized["lieu_lon"] = concert.get("lieu_lon")

        return normalized

    def _normalize_concerts(self, concerts: List[Dict], source: Dict) -> List[Dict]:
        normalized: List[Dict] = []
        for concert in concerts:
            converted = self._normalize_concert(concert, source)
            if converted:
                normalized.append(converted)
        return normalized

    def _infer_city_from_source(self, source: Dict) -> str:
        """
        Aligne les champs attendus par le scraper universel avec le schéma réel de sources.json.

        Priorité:
          1. city
          2. ville
          3. contenu entre parenthèses dans name
          4. country -> France si code FR
          5. valeur littérale de country
        """
        for field_name in ["city", "ville"]:
            raw_value = str(source.get(field_name) or "").strip()
            if raw_value:
                return raw_value

        name = str(source.get("name") or "").strip()
        if name:
            match = re.search(r"\(([^()]+)\)", name)
            if match:
                return match.group(1).strip()

        country = str(source.get("country") or "").strip()
        if country.upper() == "FR":
            return "France"
        if country:
            return country

        return "France"

    def run_scraping_cycle(self, skip_source_ids: Optional[Set[str]] = None) -> Dict:
        run_id = f"run-{datetime.now().strftime('%Y%m%d-%H%M%S')}-{uuid.uuid4().hex[:8]}"
        self.last_parser_meta = {}
        
        active_sources = self.get_active_sources()
        if skip_source_ids:
            active_sources = [
                src
                for src in active_sources
                if str(src.get("id") or "").strip() not in skip_source_ids
            ]
            print(f"⏭️  Sources exclues pour ce cycle: {sorted(skip_source_ids)}")

        if not active_sources:
            print("⚠️  Aucune source active dans sources.json!")
            return self.stats

        print(f"\n{'='*70}")
        print(f"🔄 SCRAPING CONFIG-DRIVEN CYCLE")
        print(f"{'='*70}")
        print(f"🧪 Run ID: {run_id}")
        print(f"📡 {len(active_sources)} source(s) active(s) à scraper\n")

        cycle_concerts_found = 0
        cycle_concerts_inserted = 0

        # Boucle sur chaque source
        for source in active_sources:
            source_id = source.get("id", "unknown")
            source_name = source.get("name", "Unknown Source")

            print(f"📡 Scraping: {source_name}")
            print(f"   Parser: {source['parser_type']} | Priority: {source.get('priority', 0)}")

            try:
                # Appel du parser approprié
                raw_concerts = self._scrape_source(source, run_id=run_id)
                raw_found = len(raw_concerts)
                concerts = self._normalize_concerts(raw_concerts, source)
                source_parser_meta = self.last_parser_meta.get(str(source_id), {})
                parser_funnel = dict(source_parser_meta.get("parser_funnel") or {})
                parser_samples = list(source_parser_meta.get("parser_rejection_samples") or [])
                if raw_found and "normalized_ok" not in parser_funnel:
                    parser_funnel["normalized_ok"] = len(concerts)
                if raw_found and "missing_required_fields" not in parser_funnel:
                    parser_funnel["missing_required_fields"] = max(raw_found - len(concerts), 0)

                if concerts:
                    print(f"   ✅ {len(concerts)} concerts trouvés")
                    cycle_concerts_found += raw_found
                    try:
                        inserted_count = self._insert_concerts(
                            concerts,
                            source=source,
                            raw_found=raw_found,
                            run_id=run_id,
                            parser_funnel=parser_funnel,
                            parser_rejection_samples=parser_samples,
                            parser_type=str(source.get("parser_type") or ""),
                        )
                        cycle_concerts_inserted += inserted_count
                        print(f"   💾 {inserted_count} concerts sauvegardés")
                    except Exception as db_error:
                        error_msg = f"❌ {source_name} (insertion DB): {str(db_error)}"
                        print(f"   {error_msg}")
                        self.stats["errors"].append(error_msg)
                    self.stats["sources_processed"] += 1
                else:
                    cycle_concerts_found += raw_found
                    print(f"   ℹ️  Aucun concert trouvé")
                    self.stats["sources_processed"] += 1

            except Exception as e:
                error_msg = f"❌ {source_name}: {str(e)}"
                print(f"   {error_msg}")
                self.stats["errors"].append(error_msg)

            print()

        self.stats["total_concerts_found"] = cycle_concerts_found
        self.stats["total_concerts_inserted"] = cycle_concerts_inserted

        # Afficher résumé
        print(f"{'='*70}")
        print(f"✅ SCRAPING TERMINÉ")
        print(f"{'='*70}")
        print(f"  📡 Sources traitées: {self.stats['sources_processed']}/{len(active_sources)}")
        print(f"  🎵 Concerts trouvés: {self.stats['total_concerts_found']}")
        print(f"  💾 Concerts insérés: {self.stats['total_concerts_inserted']}")
        if self.stats["errors"]:
            print(f"  ⚠️  Erreurs: {len(self.stats['errors'])}")
        print(f"{'='*70}\n")

        return self.stats

    def _scrape_source(self, source: Dict, run_id: Optional[str] = None) -> List[Dict]:
        """
        Route vers le bon parser selon parser_type.

        Formats de retour attendus (standardisés) :
          {
            "source_id": str,
            "name": str,
            "date": str (ISO ou dd-MM-yyyy),
            "city": str,
            "address": str (optionnel),
            "source_url": str (optionnel)
          }
        """
        parser_type = source.get("parser_type", "").strip().lower()
        url = source.get("url", "").strip()
        source_id = str(source.get("id") or "unknown")
        source_name = str(source.get("name") or source_id)

        if not url:
            raise ValueError(f"URL manquante pour source {source.get('id')}")

        if parser_type == "digitick_widget":
            return scrape_digitick_widget(url, source_id)

        if parser_type == "france_metal":
            return self._scrape_france_metal(url)

        if parser_type in ["metal_concerts", "concerts_metal", "concerts-metal"]:
            return self._scrape_metal_concerts(source)

        if parser_type == "hellfest":
            return self._scrape_hellfest(source)

        # Router vers le bon parser
        if parser_type == "metalorgie_news":
            return self._scrape_metalorgie(url)

        if parser_type == "lylo":
            raw_lylo = scrape_lylo_pages(max_pages=3)
            concerts: List[Dict] = []
            for item in raw_lylo:
                concerts.append(
                    {
                        "source_id": source_id,
                        "groupe": item.get("groupe") or item.get("name") or "Unknown",
                        "ville": item.get("ville") or self._infer_city_from_source(source),
                        "date": item.get("date") or item.get("date_brute") or "2026-06-01T20:00:00",
                        "genre": [item.get("genre")] if isinstance(item.get("genre"), str) else (item.get("genre") or []),
                        "lieu": item.get("lieu") or source_name,
                        "source_url": item.get("source_url") or url,
                    }
                )
            return concerts

        if parser_type in ["razibus_schema", "razibus_spider"]:
            return self._scrape_razibus(url, source.get("id"))

        elif parser_type in ["wordpress_events", "wordpress-event", "wp_events"]:
            return self._scrape_wordpress(url, source.get("id"))

        elif parser_type in ["rss_feed", "universel", "universal", "generic_html", "wix"]:
            return self._scrape_rss(source, run_id=run_id)

        elif parser_type == "setlist_fm":
            ville = self._infer_city_from_source(source)
            country_code = str(source.get("country") or "FR")
            return scraper_setlistfm_par_ville(ville=ville, country_code=country_code, pages=2)

        else:
            print(f"WARNING: parser_type '{parser_type}' inconnu pour la source '{source_name}'")
            return []

    def _scrape_razibus(self, url: str, source_id: str) -> List[Dict]:
        
        try:
            concerts = scrape_razibus_page(url, source_id=source_id)
            # Forcer le source_id configuré pour garder la traçabilité sources.json
            for c in concerts:
                c["source_id"] = source_id
            return concerts
        except Exception as e:
            print(f"      [ERROR] Razibus parser failed: {e}")
            raise

    def _scrape_metalorgie(self, url: str) -> List[Dict]:
        try:
            return scrape_metalorgie_page(url)
        except Exception as e:
            print(f"      [ERROR] Metalorgie parser failed: {e}")
            raise

    def _scrape_france_metal(self, url: str) -> List[Dict]:
        """Wrapper pour le parser France Metal (france-metal.fr)."""
        try:
            return scrape_france_metal(url)
        except Exception as e:
            print(f"      [ERROR] France Metal parser failed: {e}")
            raise

    def _scrape_hellfest(self, source: Dict) -> List[Dict]:
        """Wrapper pour le parser Hellfest JSON officiel."""
        url = str(source.get("url") or "").strip()
        source_id = str(source.get("id") or "hellfest")
        source_name = str(source.get("name") or "Hellfest")

        if not url:
            print("      [WARN] URL manquante pour parser hellfest")
            return []

        try:
            concerts = scrape_hellfest(url, source_id=source_id, source_name=source_name)
            for c in concerts:
                c["source_id"] = source_id
                c["source"] = source_id
                c.setdefault("source_url", url)
            return concerts
        except Exception as e:
            print(f"      [ERROR] Hellfest parser failed: {e}")
            raise

    def _scrape_metal_concerts(self, source: Dict) -> List[Dict]:
        """Wrapper pour le parser dédié concerts-metal.com."""
        url = str(source.get("url") or "").strip()
        source_id = str(source.get("id") or "metal-concerts-fr")

        if not url:
            print("      [WARN] URL manquante pour parser metal_concerts")
            return []

        try:
            concerts = scrape_concerts_metal(base_url=url, source_id=source_id)
            for c in concerts:
                c["source_id"] = source_id
                c["source"] = source_id
                c.setdefault("source_url", url)
            return concerts
        except Exception as e:
            print(f"      [ERROR] Metal Concerts parser failed: {e}")
            raise

    def _scrape_wordpress(self, url: str, source_id: str) -> List[Dict]:
                """Wrapper pour parser WordPress (The Events Calendar)."""
                try:
                        return scrape_wordpress_events(url, source_id)
                except Exception as e:
                        print(f"      [ERROR] WordPress parser failed: {e}")
                        raise

    def _scrape_rss(self, source: Dict, run_id: Optional[str] = None) -> List[Dict]:
        """Route les sources atypiques vers le scraper universel de scraper_rss.py."""
        url = str(source.get("url") or "").strip()
        source_id = str(source.get("id") or "unknown").strip()
        ville = self._infer_city_from_source(source)
        lieu = str(source.get("lieu") or source.get("name") or source_id).strip()

        raw_hints = source.get("genre_hints")
        genre_hints = raw_hints if isinstance(raw_hints, list) else None

        if not genre_hints and source.get("strict_metal_filter"):
            genre_hints = ["metal", "hardcore", "black", "death", "doom", "thrash"]

        raw_selectors = source.get("selectors")
        selectors = raw_selectors if isinstance(raw_selectors, list) else None

        if not url:
            print("      [WARN] URL manquante pour parser universel")
            return []

        events, parser_meta = scrape_universel(
            url=url,
            source_id=source_id,
            ville=ville,
            lieu=lieu,
            genre_hints=genre_hints,
            selectors=selectors,
            strict_metal_filter=bool(source.get("strict_metal_filter")),
            run_id=run_id,
            parser_type=str(source.get("parser_type") or "universel"),
            return_meta=True,
        )
        self.last_parser_meta[source_id] = parser_meta or {}
        return events

    def _scrape_setlistfm(self, url: str, source_id: str) -> List[Dict]:
        
        print(f"      ⚠️  Parser Setlist.fm pas yet implémenté")
        return []

    def _insert_concerts(
        self,
        concerts: List[Dict],
        source: Optional[Dict] = None,
        raw_found: Optional[int] = None,
        run_id: Optional[str] = None,
        parser_funnel: Optional[Dict] = None,
        parser_rejection_samples: Optional[List] = None,
        parser_type: Optional[str] = None,
    ) -> int:
        
        db = SessionLocal()
        inserted_count = 0

        try:
            from ai_agent import insert_future_concerts
            source_name = str(source.get("name") or source.get("id") or "Unknown Source") if source else "Unknown Source"
            source_id = str(source.get("id") or "unknown") if source else "unknown"

            # Utiliser la fonction d'insertion existante qui gère
            # la déduplication et enrichissement
            metrics = insert_future_concerts(
                concerts,
                metrics_extra={
                    "mode": "scraper_service_cycle",
                    "source_name": source_name,
                    "source_id": source_id,
                    "raw_found": raw_found if raw_found is not None else len(concerts),
                    "sources_count": 1,  # À améliorer si besoin
                },
                persist_metrics=True,
            )
            inserted_count = metrics.get("inserted", 0)

        except ImportError:
            # Si ai_agent non disponible, fallback à insertion simple
            print("      ⚠️  ai_agent non disponible, insertion simple")
            try:
                for concert_data in concerts:
                    # Conversion minimale
                    db_concert = models.ConcertDB(
                        groupe_nom=concert_data.get("groupe") or concert_data.get("name", "Unknown"),
                        date_concert=datetime.fromisoformat(
                            concert_data.get("date")
                        ),
                        lieu_ville=concert_data.get("ville") or concert_data.get("city", "Unknown"),
                        source=concert_data.get("source") or concert_data.get("source_id", "scraper"),
                        source_url=concert_data.get("source_url") or concert_data.get("url") or concert_data.get("ticket_url"),
                    )
                    db.add(db_concert)
                    inserted_count += 1

                db.commit()
            except Exception as e:
                db.rollback()
                print(f"      ❌ Erreur insertion fallback: {e}")
                raise

        finally:
            db.close()

        return inserted_count


scraper_service = ScraperService()


def scrape_all_active_sources() -> Dict:
    """
    Wrapper synchrone pour lancer un cycle de scraping.
    """
    return scraper_service.run_scraping_cycle()


if __name__ == "__main__":
    # Test en standalone
    import asyncio

    print("🔧 Test du ScraperService en standalone\n")

    service = ScraperService()
    print(f"\n📋 Sources trouvées: {len(service.sources)}")
    print(f"✅ Sources actives: {len(service.get_active_sources())}\n")

    # Afficher les sources actives
    for src in service.get_active_sources():
        print(f"  • {src['name']} ({src['parser_type']})")

    print("\n💡 Pour lancer le scraping, appelez:")
    print("   service.run_scraping_cycle() ou scrape_all_active_sources()")
