#!/usr/bin/env python3
"""
Launcher pour le scraper continu
Lance le scraping du grid géographique en tant que processus indépendant

Utilisation:
    python launcher.py --cycle          # Lance un seul cycle complet
    python launcher.py --continuous     # Lance la boucle de scraping continu
    python launcher.py --resume         # Reprend depuis le dernier point
"""

import sys
import argparse
from continuous_scraper import scrape_france_grid_cycle, scrape_continuous_loop
from geo_constants import DEFAULT_GRID_SIZE_KM

def main():
    parser = argparse.ArgumentParser(
        description="Scraper continu basé sur le grid géographique de la France"
    )
    
    parser.add_argument(
        '--cycle',
        action='store_true',
        help='Lance un seul cycle complet de scraping du grid'
    )
    
    parser.add_argument(
        '--continuous',
        action='store_true',
        help='Lance la boucle de scraping continu (24h par défaut)'
    )
    
    parser.add_argument(
        '--resume',
        action='store_true',
        default=True,
        help='Reprends depuis le dernier point (par défaut: True)'
    )
    
    parser.add_argument(
        '--no-resume',
        action='store_false',
        dest='resume',
        help='Recommence du début du grid'
    )
    
    parser.add_argument(
        '--grid-size',
        type=int,
        default=DEFAULT_GRID_SIZE_KM,
        help=f'Taille du grid en km (défaut: {DEFAULT_GRID_SIZE_KM}km)'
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
    print("🌍 SCRAPER CONTINU - GRID GÉOGRAPHIQUE FRANCE")
    print("="*70)
    print(f"📊 Taille du grid: {args.grid_size}km x {args.grid_size}km")
    print("="*70 + "\n")
    
    try:
        if args.cycle:
            # Mode cycle unique
            print("🎯 Mode: Cycle unique")
            print(f"   Resume: {args.resume}\n")
            stats = scrape_france_grid_cycle(
                grid_size_km=args.grid_size,
                resume=args.resume
            )
            print(f"\n✅ Cycle complété!")
            print(f"   Temps total: {(stats['end_time'] - stats['start_time']).total_seconds() / 60:.1f} minutes")
            
        elif args.continuous:
            # Mode boucle continue
            print("🔄 Mode: Scraping continu")
            print(f"   Intervalle: {args.interval}h")
            print(f"   Resume: {args.resume}\n")
            scrape_continuous_loop(
                interval_hours=args.interval,
                grid_size_km=args.grid_size
            )
        
        else:
            # Par défaut, lancer un cycle
            print("🎯 Mode par défaut: Cycle unique")
            print(f"   Resume: {args.resume}\n")
            stats = scrape_france_grid_cycle(
                grid_size_km=args.grid_size,
                resume=args.resume
            )
            print(f"\n✅ Cycle complété!")
    
    except KeyboardInterrupt:
        print("\n\n⚠️ Scraping arrêté.")
        sys.exit(0)
    
    except Exception as e:
        print(f"\n❌ Erreur: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)

if __name__ == "__main__":
    main()
