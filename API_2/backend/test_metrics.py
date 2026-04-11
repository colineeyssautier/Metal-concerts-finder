#!/usr/bin/env python3
"""
Test rapide du système de metrics Jour 0.

Usage:
    python test_metrics.py
"""

import json
import sys
from pathlib import Path
from datetime import datetime

# Ajouter le backend au path
backend_dir = Path(__file__).parent
sys.path.insert(0, str(backend_dir))

from metrics import (
    log_concert_inserted,
    log_concert_rejected,
    log_concert_skipped,
    log_scraping_error,
    generate_daily_metrics,
    print_today_report,
    export_to_json,
    export_to_csv,
)


def test_logging():
    """Test l'enregistrement d'événements."""
    print("\n" + "="*70)
    print("🧪 TEST 1: LOGGING D'ÉVÉNEMENTS")
    print("="*70)
    
    # Insérer quelques concerts
    print("Enregistrement de 5 concerts insérés...")
    for i in range(5):
        log_concert_inserted(
            source="setlistfm",
            concert_group=f"Metal Band {i+1}",
            concert_city="Paris",
            concert_date="2025-02-15",
            latitude=48.856,
            longitude=2.352,
        )
    print("✅ 5 insertions enregistrées")
    
    # Rejeter quelques concerts
    print("Enregistrement de 8 concerts rejetés...")
    rejection_reasons = [
        ("no_coordinates", "Ville non trouvée", None, None),
        ("outside_france_bounds", "Coordonnées hors France", 35.0, 5.0),
        ("date_in_past", "Concert passé", 48.856, 2.352),
        ("duplicate_concert", "Doublon détecté", 48.856, 2.352),
    ]
    for i, (code, details, lat, lon) in enumerate(rejection_reasons):
        for j in range(2):
            log_concert_rejected(
                source="bandsintown" if j == 0 else "songkick",
                rejection_code=code,
                concert_group=f"Band {i}-{j}",
                concert_city="Lyon",
                concert_date="2025-02-20",
                details=details,
                latitude=lat,
                longitude=lon,
            )
    print("✅ 8 rejets enregistrés")
    
    # Erreur de scraping
    print("Enregistrement d'une erreur de scraping...")
    log_scraping_error(
        source="rss",
        error="Connection timeout",
        details="https://example.com/feed.xml",
    )
    print("✅ 1 erreur enregistrée")


def test_metrics_generation():
    """Test la génération des métriques."""
    print("\n" + "="*70)
    print("🧪 TEST 2: GÉNÉRATION DES MÉTRIQUES")
    print("="*70)
    
    metrics = generate_daily_metrics()
    
    print(f"\n📊 Résultats du dashboard:")
    print(f"  Date: {metrics.get('date')}")
    summary = metrics.get('summary', {})
    print(f"  Total traité: {summary.get('total_processed')}")
    print(f"  Total inséré: {summary.get('total_inserted')}")
    print(f"  Total rejeté: {summary.get('total_rejected')}")
    print(f"  Taux de réussite: {summary.get('overall_success_rate_percent')}%")
    
    print(f"\n📍 Par source:")
    for source, data in metrics.get('by_source', {}).items():
        print(f"  {source}: {data['inserted']} insérés, {data['rejected']} rejetés ({data['success_rate_percent']}%)")
    
    print(f"\n❌ Top rejets:")
    rejection_data = sorted(
        metrics.get('rejection_breakdown', {}).items(),
        key=lambda x: x[1]['count'],
        reverse=True
    )[:3]
    for code, data in rejection_data:
        print(f"  {data['description']}: {data['count']} ({data['percent_of_rejections']}%)")
    
    print(f"\n🏙️  Top villes (insérations):")
    for city, count in list(metrics.get('top_cities', {}).items())[:3]:
        print(f"  {city}: {count}")
    
    return metrics


def test_exports():
    """Test l'export JSON et CSV."""
    print("\n" + "="*70)
    print("🧪 TEST 3: EXPORTS JSON/CSV")
    print("="*70)
    
    json_path = export_to_json()
    print(f"✅ JSON exporté: {json_path}")
    
    csv_path = export_to_csv()
    print(f"✅ CSV exporté: {csv_path}")
    
    # Vérifier que les fichiers existent
    if json_path.exists():
        size_json = json_path.stat().st_size
        print(f"   Taille JSON: {size_json} bytes")
    
    if csv_path.exists():
        size_csv = csv_path.stat().st_size
        print(f"   Taille CSV: {size_csv} bytes")


def test_report():
    """Test l'affichage du rapport console."""
    print("\n" + "="*70)
    print("🧪 TEST 4: RAPPORT CONSOLE")
    print("="*70)
    
    print_today_report()


def main():
    print("\n" + "="*70)
    print("🧪 TESTS DU SYSTÈME DE METRICS JOUR 0")
    print("="*70)
    
    # Test 1: Logging
    test_logging()
    
    # Test 2: Génération de métriques
    metrics = test_metrics_generation()
    
    # Test 3: Exports
    test_exports()
    
    # Test 4: Rapport
    test_report()
    
    print("\n" + "="*70)
    print("✅ TOUS LES TESTS RÉUSSIS !")
    print("="*70)
    print("\nFichiers générés dans: API_2/backend/metrics_data/")
    print("Documentations: DAY0_METRICS_GUIDE.md")
    print("\n")


if __name__ == "__main__":
    main()
