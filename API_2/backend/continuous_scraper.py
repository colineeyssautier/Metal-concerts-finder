"""Scraper continu orienté concerts à venir.

Le cycle continu fonctionne désormais en deux étages :
1. Sources futures globales prioritaires (Bandsintown, RSS, Songkick)
2. Complément local sur un batch de villes issues du grid France via Setlist.fm
"""

import json
import os
import time
import warnings
from datetime import datetime
from typing import Dict, List, Optional, Tuple

from geopy.geocoders import Nominatim

from ai_agent import collect_future_concerts, insert_future_concerts
from geo_constants import DEFAULT_GRID_SIZE_KM
from geographic_grid import generate_france_grid
from scraper_setlistfm import scraper_setlistfm_par_zone_geographique
from metrics import print_today_report

SCRAPING_STATE_FILE = os.path.join(os.path.dirname(__file__), ".scraping_state.json")
GRID_CITY_BATCH_SIZE = 50

TARGET_COUNTRY_CODES = {"FR"}
LEGACY_ALIAS_REMOVAL_NOTE = "Deprecated legacy alias kept temporarily; remove after callers migrate to France-only names."


def load_scraping_state() -> Dict:
    if os.path.exists(SCRAPING_STATE_FILE):
        try:
            with open(SCRAPING_STATE_FILE, "r", encoding="utf-8") as file:
                return json.load(file)
        except Exception:
            pass

    return {
        "last_grid_point_index": 0,
        "last_grid_size_km": DEFAULT_GRID_SIZE_KM,
        "cycles_completed": 0,
        "last_scraping_time": None,
        "concerts_collected_this_cycle": 0,
        "concerts_inserted_this_cycle": 0,
        "last_city_batch": [],
    }


def save_scraping_state(state: Dict):
    try:
        with open(SCRAPING_STATE_FILE, "w", encoding="utf-8") as file:
            json.dump(state, file, indent=2, default=str)
    except Exception as e:
        print(f"⚠️ Erreur sauvegarde d'état: {e}")


def resolve_grid_city(lat: float, lon: float) -> Tuple[Optional[str], Optional[str]]:
    """Résout un point du grid vers une ville française exploitable."""
    try:
        geolocator = Nominatim(user_agent="metal_concert_grid_scheduler")
        time.sleep(1)
        location = geolocator.reverse(f"{lat}, {lon}", language="en", timeout=10)
        if not location:
            return None, None

        raw_address = location.raw.get("address", {}) if hasattr(location, "raw") else {}
        city_name = (
            raw_address.get("city")
            or raw_address.get("town")
            or raw_address.get("village")
            or raw_address.get("municipality")
        )
        country_code = (raw_address.get("country_code") or "").upper()

        if not city_name or country_code not in TARGET_COUNTRY_CODES:
            return None, None

        return city_name, country_code
    except Exception:
        return None, None


def collect_grid_city_batch(grid: List[Tuple[float, float, str]], start_index: int, batch_size: int) -> Tuple[List[Tuple[str, str]], int, int]:
    """Extrait un batch de villes uniques à partir du grid."""
    cities: List[Tuple[str, str]] = []
    seen = set()
    processed_cells = 0
    last_index = start_index - 1

    for idx in range(start_index, len(grid)):
        lat, lon, cell_id = grid[idx]
        processed_cells += 1
        last_index = idx

        print(f"  🔍 Cellule {cell_id}: ({lat:.2f}N, {lon:.2f}E) - Recherche de ville...", end=" ", flush=True)
        city_name, country_code = resolve_grid_city(lat, lon)
        if not city_name:
            print("❌ Aucun centre urbain valide")
            continue

        city_key = (city_name.lower(), country_code)
        if city_key in seen:
            print(f"⏭️ {city_name}, {country_code} déjà planifiée")
            continue

        seen.add(city_key)
        cities.append((city_name, country_code))
        print(f"✅ {city_name}, {country_code}")

        if len(cities) >= batch_size:
            break

    return cities, last_index, processed_cells


def collect_grid_fallback_concerts(city_batch: List[Tuple[str, str]]) -> List[Dict]:
    """Complète la couverture locale via Setlist.fm sur un petit batch de villes."""
    if not city_batch:
        return []

    print(f"\n[GRID] Fallback local sur {len(city_batch)} villes du grid...\n")
    concerts = scraper_setlistfm_par_zone_geographique(villes_cibles=city_batch, pages_par_ville=1)
    for concert in concerts:
        concert["source"] = "setlistfm-grid"
    return concerts


def scrape_france_grid_cycle(grid_size_km: int = DEFAULT_GRID_SIZE_KM, resume: bool = True) -> Dict:
    print("\n" + "=" * 70)
    print("[SCRAPING] FUTURE-FIRST CONTINUOUS SCRAPING CYCLE")
    print("=" * 70 + "\n")

    state = load_scraping_state()
    grid = generate_france_grid(grid_size_km)
    print(f"📊 Grille générée: {len(grid)} cellules de {grid_size_km}km x {grid_size_km}km\n")

    start_index = 0
    if resume and state.get("last_grid_size_km") == grid_size_km:
        start_index = state.get("last_grid_point_index", 0) + 1
        if start_index >= len(grid):
            start_index = 0
            state["cycles_completed"] = state.get("cycles_completed", 0) + 1
            print(f"♻️ Cycle complété. Démarrage du cycle {state['cycles_completed'] + 1}...")

    stats = {
        "start_time": datetime.now(),
        "start_index": start_index,
        "grid_size": len(grid),
        "cells_processed": 0,
        "global_concerts_found": 0,
        "grid_concerts_found": 0,
        "total_concerts_found": 0,
        "total_concerts_inserted": 0,
        "errors": 0,
    }

    # STAGE 1 : Sources globales — inséré immédiatement (résistant aux interruptions)
    print("[STAGE 1] Sources futures globales prioritaires\n")
    global_concerts, _ = collect_future_concerts(include_setlist_fallback=True, target_min_results=80)
    stats["global_concerts_found"] = len(global_concerts)

    print(f"\n[STAGE 1 INSERT] Insertion immédiate de {len(global_concerts)} concerts globaux...\n")
    stage1_metrics = insert_future_concerts(
        global_concerts,
        metrics_extra={
            "mode": "continuous_cycle_stage1",
            "global_concerts_found": len(global_concerts),
        },
        persist_metrics=True,
    )
    stats["total_concerts_inserted"] += stage1_metrics.get("inserted", 0)

    # STAGE 2 : Complément local piloté par le grid
    print("\n[STAGE 2] Complément local piloté par le grid\n")
    city_batch, last_index, processed_cells = collect_grid_city_batch(grid, start_index, GRID_CITY_BATCH_SIZE)
    stats["cells_processed"] = processed_cells

    grid_concerts = collect_grid_fallback_concerts(city_batch)
    stats["grid_concerts_found"] = len(grid_concerts)
    stats["total_concerts_found"] = len(global_concerts) + len(grid_concerts)

    if grid_concerts:
        print(f"\n[STAGE 2 INSERT] Insertion de {len(grid_concerts)} concerts grid...\n")
        stage2_metrics = insert_future_concerts(
            grid_concerts,
            metrics_extra={
                "mode": "continuous_cycle_stage2",
                "grid_size_km": grid_size_km,
                "grid_batch_city_count": len(city_batch),
                "grid_batch_cities": [f"{city},{country}" for city, country in city_batch],
                "grid_concerts_found": len(grid_concerts),
            },
            persist_metrics=True,
        )
        stats["total_concerts_inserted"] += stage2_metrics.get("inserted", 0)

    state["last_grid_point_index"] = last_index if last_index >= 0 else state.get("last_grid_point_index", 0)
    state["last_grid_size_km"] = grid_size_km
    state["last_scraping_time"] = datetime.now().isoformat()
    state["concerts_collected_this_cycle"] = stats["total_concerts_found"]
    state["concerts_inserted_this_cycle"] = stats["total_concerts_inserted"]
    state["last_city_batch"] = [f"{city},{country}" for city, country in city_batch]
    if last_index >= len(grid) - 1:
        state["cycles_completed"] = state.get("cycles_completed", 0) + 1
    save_scraping_state(state)

    print(f"\n{'=' * 70}")
    print("✅ SCRAPING TERMINÉ")
    print(f"{'=' * 70}")
    print(f"  🌐 Concerts globaux trouvés: {stats['global_concerts_found']}")
    print(f"  🗺️ Concerts fallback grid: {stats['grid_concerts_found']}")
    print(f"  ✅ Concerts insérés: {stats['total_concerts_inserted']}")
    print(f"  📍 Villes du batch: {len(city_batch)}")
    print(f"  ♻️ Cycles complétés: {state.get('cycles_completed', 0)}")
    print(f"{'=' * 70}\n")

    stats["end_time"] = datetime.now()
    
    # Print metrics report for today
    print_today_report()
    
    return stats


def scrape_continuous_loop(interval_hours: int = 24, grid_size_km: int = DEFAULT_GRID_SIZE_KM):
    print(f"\n🔄 Scraping continu activé")
    print(f"   Intervalle: {interval_hours}h")
    print(f"   Taille du grid: {grid_size_km}km x {grid_size_km}km")
    print(f"{'=' * 70}\n")

    cycle_count = 0
    while True:
        try:
            cycle_count += 1
            print(f"\n🔁 Cycle de scraping #{cycle_count}")
            stats = scrape_france_grid_cycle(grid_size_km=grid_size_km, resume=True)

            if interval_hours > 0:
                print(f"\n⏳ Prochain scraping dans {interval_hours}h...")
                print(f"{'=' * 70}\n")
                time.sleep(interval_hours * 60 * 60)
            else:
                print("\n⏸️ Scraping unique terminé (interval_hours=0)")
                break
        except KeyboardInterrupt:
            print("\n\n⚠️ Scraping arrêté par l'utilisateur")
            break
        except Exception as e:
            print(f"\n❌ Erreur dans la boucle de scraping: {e}")
            print("⏳ Relance dans 1 heure...")
            time.sleep(60 * 60)


if __name__ == "__main__":
    print("Test du scraper continu future-first\n")
    print("Lancement d'un cycle unique...")
    stats = scrape_france_grid_cycle(grid_size_km=DEFAULT_GRID_SIZE_KM, resume=True)
    print("\nStatistiques finales:")
    print(f"  Temps total: {(stats['end_time'] - stats['start_time']).total_seconds() / 60:.1f} minutes")
    print(f"  Cellules traitées: {stats['cells_processed']}/{stats['grid_size']}")


def scrape_europe_grid_cycle(grid_size_km: int = DEFAULT_GRID_SIZE_KM, resume: bool = True) -> Dict:
    """Alias legacy déprécié vers scrape_france_grid_cycle."""
    warnings.warn(
        f"scrape_europe_grid_cycle() is deprecated; use scrape_france_grid_cycle() instead. {LEGACY_ALIAS_REMOVAL_NOTE}",
        DeprecationWarning,
        stacklevel=2,
    )
    return scrape_france_grid_cycle(grid_size_km=grid_size_km, resume=resume)
