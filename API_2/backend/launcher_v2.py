#!/usr/bin/env python3
"""
Launcher v2 pour le scraper configuration-driven
Lance le scraping des sources configurées dans sources.json

Utilisation:
    python launcher_v2.py --cycle          # Lance un seul cycle
    python launcher_v2.py --continuous     # Lance la boucle continue
"""

import sys
import argparse
import asyncio
from scraper_service import scraper_service

def main():
    parser = argparse.ArgumentParser(
        description="Scraper piloté par sources.json"
    )
    
    parser.add_argument(
        '--cycle',
        action='store_true',
        help='Lance un seul cycle de scraping'
    )
    
    parser.add_argument(
        '--continuous',
        action='store_true',
        help='Lance la boucle de scraping continu (24h par défaut)'
    )
    
    parser.add_argument(
        '--interval',
        type=int,
        default=24,
        help='Intervalle entre les cycles en heures (défaut: 24h)'
    )
    
    args = parser.parse_args()
    
    # Afficher l'intro
    print("\n" + "="*70)
    print("🔄 SCRAPER CONFIG-DRIVEN - Configuration-based Orchestration")
    print("="*70)
    print(f"📡 Sources configurées: {len(scraper_service.sources)}")
    print(f"✅ Sources actives: {len(scraper_service.get_active_sources())}")
    print("="*70 + "\n")
    
    try:
        if args.cycle:
            # Mode cycle unique
            print("🎯 Mode: Cycle unique\n")
            stats = asyncio.run(scraper_service.run_scraping_cycle())
            print(f"\n✅ Cycle terminé!")
            print(f"   Concerts trouvés: {stats.get('total_concerts_found', 0)}")
            print(f"   Concerts insérés: {stats.get('total_concerts_inserted', 0)}")
            
        elif args.continuous:
            # Mode boucle continue
            print(f"🔄 Mode: Scraping continu")
            print(f"   Intervalle: {args.interval}h\n")
            
            cycle_count = 0
            while True:
                try:
                    cycle_count += 1
                    print(f"\n🔁 Cycle de scraping #{cycle_count}")
                    stats = asyncio.run(scraper_service.run_scraping_cycle())
                    
                    if args.interval > 0:
                        print(f"\n⏳ Prochain scraping dans {args.interval}h...")
                        print("="*70 + "\n")
                        import time
                        time.sleep(args.interval * 60 * 60)
                    else:
                        print("\n⏸️ Scraping unique terminé (interval=0)")
                        break
                except KeyboardInterrupt:
                    print("\n\n⚠️ Scraping arrêté par l'utilisateur")
                    break
        
        else:
            # Par défaut, lancer un cycle
            print("🎯 Mode par défaut: Cycle unique\n")
            stats = asyncio.run(scraper_service.run_scraping_cycle())
            print(f"\n✅ Cycle terminé!")
            print(f"   Concerts trouvés: {stats.get('total_concerts_found', 0)}")
            print(f"   Concerts insérés: {stats.get('total_concerts_inserted', 0)}")

    except Exception as e:
        print(f"\n❌ Erreur: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)

if __name__ == "__main__":
    main()
