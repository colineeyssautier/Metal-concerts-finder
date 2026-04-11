#!/usr/bin/env python3
"""
Outil CLI rapide pour consulter les métriques sans démarrer le serveur API.

Usage:
    python metrics_cli.py                  # Rapport d'aujourd'hui
    python metrics_cli.py --json           # Dashboard JSON complet
    python metrics_cli.py --csv            # Exporter en CSV
    python metrics_cli.py --date 2026-04-09 # Dashboard d'une date spécifique
    python metrics_cli.py --last-7         # Tendance 7 jours
    python metrics_cli.py --export-both    # JSON + CSV
"""

import sys
import json
import argparse
from pathlib import Path
from datetime import datetime, timedelta

# Ajouter backend au path
backend_dir = Path(__file__).parent
sys.path.insert(0, str(backend_dir))

from metrics import (
    generate_daily_metrics,
    export_to_json,
    export_to_csv,
    print_today_report,
    get_metrics_summary,
    METRICS_DIR,
)


def print_header(title):
    """Affiche un titre formaté."""
    print(f"\n{'='*70}")
    print(f"📊 {title}")
    print(f"{'='*70}\n")


def cmd_report(args):
    """Affiche le rapport console du jour."""
    print_header("RAPPORT D'AUJOURD'HUI")
    print_today_report()


def cmd_json(args):
    """Affiche le dashboard JSON complet."""
    date_str = args.date or None
    metrics = generate_daily_metrics(date_str)
    
    title = f"DASHBOARD JSON - {metrics.get('date', 'UNKNOWN')}"
    print_header(title)
    
    print(json.dumps(metrics, indent=2, ensure_ascii=False))


def cmd_csv(args):
    """Exporte en CSV."""
    date_str = args.date or None
    path = export_to_csv(date_str)
    
    print_header("EXPORT CSV")
    print(f"✅ Fichier généré : {path}")
    print(f"   Taille : {path.stat().st_size} bytes\n")
    
    # Afficher aperçu
    print("📋 Aperçu (5 premières lignes) :\n")
    with open(path, "r", encoding="utf-8") as f:
        for i, line in enumerate(f):
            if i < 5:
                print(line.rstrip())
            else:
                break


def cmd_json_file(args):
    """Exporte/affiche le JSON generé."""
    date_str = args.date or None
    path = export_to_json(date_str)
    
    print_header("EXPORT JSON")
    print(f"✅ Fichier généré : {path}")
    print(f"   Taille : {path.stat().st_size} bytes\n")
    
    # Afficher contenu
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
        print(json.dumps(data, indent=2, ensure_ascii=False))


def cmd_summary(args):
    """Affiche résumé des 7 derniers jours."""
    print_header("RÉSUMÉ DERNIERS 7 JOURS")
    
    summary = get_metrics_summary()
    
    print("📈 Tendance :\n")
    for date, data in sorted(summary.get('last_7_days', {}).items(), reverse=True):
        inserted = data.get('total_inserted', 0)
        rejected = data.get('total_rejected', 0)
        rate = data.get('overall_success_rate_percent', 0)
        
        bar_length = 30
        bar_filled = int(bar_length * rate / 100) if rate else 0
        bar = "█" * bar_filled + "░" * (bar_length - bar_filled)
        
        print(f"  {date}  [{bar}] {rate:5.1f}%  ({inserted:3d}↑ {rejected:3d}↓)")


def cmd_both(args):
    """Exporte JSON et CSV."""
    print_header("EXPORT COMPLET (JSON + CSV)")
    
    date_str = args.date or None
    
    json_path = export_to_json(date_str)
    csv_path = export_to_csv(date_str)
    
    print(f"✅ JSON : {json_path}")
    print(f"   Taille : {json_path.stat().st_size} bytes")
    print()
    print(f"✅ CSV  : {csv_path}")
    print(f"   Taille : {csv_path.stat().st_size} bytes")
    print()
    print("Fichiers prêts pour analyse dans Excel/Google Sheets")


def cmd_dir(args):
    """Affiche le répertoire des métriques."""
    print_header("RÉPERTOIRE DES MÉTRIQUES")
    
    print(f"📁 Stockage : {METRICS_DIR}\n")
    
    if METRICS_DIR.exists():
        files = sorted(METRICS_DIR.iterdir())
        if files:
            print("📄 Fichiers présents :\n")
            for file in files:
                size = file.stat().st_size
                mod_time = datetime.fromtimestamp(file.stat().st_mtime)
                print(f"   {file.name:30} {size:8} bytes  ({mod_time.strftime('%Y-%m-%d %H:%M')})")
        else:
            print("❌ Aucun fichier trouvé (premiers scraping pas encore exécutés)")
    else:
        print(f"❌ Répertoire inexistant : {METRICS_DIR}")


def cmd_tail(args):
    """Affiche les derniers événements bruts."""
    from metrics import METRICS_LOG_FILE
    
    print_header("DERNIERS ÉVÉNEMENTS BRUTS")
    
    if not METRICS_LOG_FILE.exists():
        print(f"❌ Fichier log inexistant : {METRICS_LOG_FILE}\n")
        return
    
    # Lire le fichier et afficher les N dernières lignes
    n = args.lines or 10
    with open(METRICS_LOG_FILE, "r", encoding="utf-8") as f:
        lines = f.readlines()
    
    print(f"📄 Dernières {n} lignes de {METRICS_LOG_FILE.name}\n")
    
    for line in lines[-n:]:
        try:
            event = json.loads(line)
            ts = event.get('timestamp', '')[:19]  # Truncate timestamp
            event_type = event.get('event_type', '').upper()
            source = event.get('source', '?')
            group = event.get('concert_group', '?')
            status = "✅" if event.get('status') == 'success' else "❌"
            
            print(f"  {ts} {status} {event_type:10} {source:12} {group}")
        except:
            # Fallback si le JSON est mal formaté
            print(f"  {line.rstrip()}")


def cmd_stats(args):
    """Affiche des statistiques globales."""
    print_header("STATISTIQUES GLOBALES")
    
    from metrics import METRICS_LOG_FILE
    from collections import Counter
    
    if not METRICS_LOG_FILE.exists():
        print(f"❌ Pas de données : {METRICS_LOG_FILE}\n")
        return
    
    sources = Counter()
    event_types = Counter()
    statuses = Counter()
    
    try:
        with open(METRICS_LOG_FILE, "r", encoding="utf-8") as f:
            for line in f:
                try:
                    event = json.loads(line)
                    sources[event.get('source', 'unknown')] += 1
                    event_types[event.get('event_type', 'unknown')] += 1
                    statuses[event.get('status', 'unknown')] += 1
                except:
                    pass
    except:
        print("❌ Erreur lecture du log\n")
        return
    
    total = sum(sources.values())
    
    print(f"📊 Total événements : {total}\n")
    
    print("📍 Par source :")
    for source, count in sources.most_common():
        pct = count / total * 100 if total > 0 else 0
        print(f"   {source:15} : {count:5} ({pct:5.1f}%)")
    
    print("\n📈 Par type événement :")
    for event_type, count in event_types.most_common():
        pct = count / total * 100 if total > 0 else 0
        print(f"   {event_type:15} : {count:5} ({pct:5.1f}%)")
    
    print("\n✅/❌ Par statut :")
    for status, count in statuses.most_common():
        pct = count / total * 100 if total > 0 else 0
        print(f"   {status:15} : {count:5} ({pct:5.1f}%)")


def main():
    parser = argparse.ArgumentParser(
        description="Outil CLI pour consulter les métriques Jour 0 sans API",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Exemples :
  python metrics_cli.py                     # Rapport du jour
  python metrics_cli.py --json              # Dashboard JSON
  python metrics_cli.py --date 2026-04-09   # Date spécifique
  python metrics_cli.py --last-7            # Tendance 7 jours
  python metrics_cli.py --tail 20           # Últimos 20 événements
  python metrics_cli.py --stats             # Statistiques globales
        """
    )
    
    parser.add_argument("--json", action="store_true", help="Afficher dashboard JSON complet")
    parser.add_argument("--csv", action="store_true", help="Exporter en CSV")
    parser.add_argument("--export-json", action="store_true", help="Générer fichier JSON")
    parser.add_argument("--export-both", action="store_true", help="Exporter JSON + CSV")
    parser.add_argument("--last-7", action="store_true", help="Tendance 7 derniers jours")
    parser.add_argument("--tail", type=int, metavar="N", help="Afficher N derniers événements")
    parser.add_argument("--stats", action="store_true", help="Statistiques globales")
    parser.add_argument("--dir", action="store_true", help="Voir répertoire des métriques")
    parser.add_argument("--date", type=str, metavar="YYYY-MM-DD", help="Date cible (défaut: aujourd'hui)")
    
    args = parser.parse_args()
    
    # Si aucune option, afficher le rapport par défaut
    if not any([args.json, args.csv, args.export_json, args.export_both, 
                args.last_7, args.tail, args.stats, args.dir]):
        cmd_report(args)
        return
    
    # Exécuter la commande demandée
    if args.json:
        cmd_json(args)
    elif args.csv:
        cmd_csv(args)
    elif args.export_json:
        cmd_json_file(args)
    elif args.export_both:
        cmd_both(args)
    elif args.last_7:
        cmd_summary(args)
    elif args.tail:
        cmd_tail(args)
    elif args.stats:
        cmd_stats(args)
    elif args.dir:
        cmd_dir(args)


if __name__ == "__main__":
    main()
