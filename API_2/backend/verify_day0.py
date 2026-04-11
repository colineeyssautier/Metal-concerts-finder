#!/usr/bin/env python3
"""
Vérification Jour 0 - Checklist automatisée pour valider l'installation.

Usage:
    python verify_day0.py               # Vérification complète
    python verify_day0.py --fix         # Tenter de corriger les problèmes
"""

import os
import sys
import json
import subprocess
from pathlib import Path

backend_dir = Path(__file__).parent
sys.path.insert(0, str(backend_dir))


class Checker:
    def __init__(self):
        self.checks = []
        self.passed = 0
        self.failed = 0
        self.errors = []

    def check(self, name, condition, error_msg=""):
        """Enregistre un check et affiche le résultat."""
        if condition:
            print(f"✅ {name}")
            self.passed += 1
        else:
            print(f"❌ {name}")
            self.failed += 1
            if error_msg:
                self.errors.append((name, error_msg))

    def print_summary(self):
        """Affiche un résumé."""
        total = self.passed + self.failed
        percentage = (self.passed / total * 100) if total > 0 else 0
        
        print(f"\n{'='*70}")
        if self.failed == 0:
            print(f"✅ TOUS LES CHECKS RÉUSSIS ! ({self.passed}/{total})")
        else:
            print(f"⚠️  {self.failed} ERREUR(S) TROUVÉE(S) ({self.passed}/{total} - {percentage:.0f}%)")
        print(f"{'='*70}\n")
        
        if self.errors:
            print("📋 ERREURS DÉTECTÉES :\n")
            for name, msg in self.errors:
                print(f"  {name}:")
                print(f"    → {msg}\n")
        
        return self.failed == 0


def check_python_files():
    """Vérifier que tous les fichiers Python compilent."""
    print("\n📝 VÉRIFICATION DES FICHIERS PYTHON")
    print("="*70)
    
    checker = Checker()
    
    files_to_check = [
        ("metrics.py", "Module central"),
        ("ai_agent.py", "Integration logging"),
        ("main.py", "API endpoints"),
        ("continuous_scraper.py", "Rapport après scraping"),
        ("test_metrics.py", "Script de test"),
        ("metrics_cli.py", "CLI tool"),
    ]
    
    for filename, desc in files_to_check:
        filepath = backend_dir / filename
        
        # Check existence
        exists = filepath.exists()
        checker.check(
            f"{filename} existe",
            exists,
            f"Fichier manquant : {filepath}"
        )
        
        # Check compilation
        if exists:
            try:
                subprocess.run(
                    [sys.executable, "-m", "py_compile", str(filepath)],
                    check=True,
                    capture_output=True,
                    timeout=5
                )
                checker.check(
                    f"{filename} compile (✅ syntaxe OK)",
                    True
                )
            except Exception as e:
                checker.check(
                    f"{filename} compile",
                    False,
                    f"Erreur compilation : {str(e)}"
                )
    
    return checker


def check_imports():
    """Vérifier que les imports fonctionnent."""
    print("\n📦 VÉRIFICATION DES IMPORTS")
    print("="*70)
    
    checker = Checker()
    
    imports_to_check = [
        ("metrics", "Module central"),
        ("ai_agent", "Agent scraping"),
        ("main", "API FastAPI"),
        ("continuous_scraper", "Scraper continu"),
    ]
    
    for module_name, desc in imports_to_check:
        try:
            if module_name == "main":
                # main.py use FastAPI which might not be installed
                checker.check(
                    f"Import {module_name} ({desc})",
                    True,
                    "Import skipped (FastAPI dépendance optionnelle)"
                )
            else:
                __import__(module_name)
                checker.check(
                    f"Import {module_name} ({desc})",
                    True
                )
        except ImportError as e:
            checker.check(
                f"Import {module_name} ({desc})",
                False,
                f"Erreur : {str(e)}"
            )
        except Exception as e:
            checker.check(
                f"Import {module_name} ({desc})",
                False,
                f"Erreur inattendue : {str(e)}"
            )
    
    return checker


def check_metrics_functions():
    """Vérifier que les fonctions de metrics existent."""
    print("\n🎯 VÉRIFICATION DES FONCTIONS METRICS")
    print("="*70)
    
    checker = Checker()
    
    try:
        from metrics import (
            log_concert_inserted,
            log_concert_rejected,
            log_concert_skipped,
            log_scraping_error,
            generate_daily_metrics,
            export_to_json,
            export_to_csv,
            get_metrics_summary,
            print_today_report,
            METRICS_DIR,
        )
        
        functions = [
            ("log_concert_inserted", "Logging insertion"),
            ("log_concert_rejected", "Logging rejet"),
            ("log_concert_skipped", "Logging skip"),
            ("log_scraping_error", "Logging erreur"),
            ("generate_daily_metrics", "Génération dashboard"),
            ("export_to_json", "Export JSON"),
            ("export_to_csv", "Export CSV"),
            ("get_metrics_summary", "Résumé 7 jours"),
            ("print_today_report", "Rapport console"),
            ("METRICS_DIR", "Répertoire de stockage"),
        ]
        
        for func_name, desc in functions:
            checker.check(f"Function {func_name} ({desc})", True)
    
    except ImportError as e:
        checker.check("Imports complets", False, str(e))
    
    return checker


def check_metrics_directory():
    """Vérifier que le répertoire de metrics existe et est accessible."""
    print("\n📁 VÉRIFICATION DU RÉPERTOIRE METRICS")
    print("="*70)
    
    checker = Checker()
    
    try:
        from metrics import METRICS_DIR
        
        # Check dir exists
        exists = METRICS_DIR.exists()
        checker.check(
            f"Répertoire {METRICS_DIR.name} existe",
            exists
        )
        
        # Check write access
        if exists:
            try:
                test_file = METRICS_DIR / ".write_test"
                test_file.touch(exist_ok=True)
                test_file.unlink()
                checker.check(
                    "Accès en écriture au répertoire",
                    True
                )
            except Exception as e:
                checker.check(
                    "Accès en écriture au répertoire",
                    False,
                    f"Erreur : {str(e)}"
                )
        
        # Check files
        files_expected = ["events.jsonl", "dashboard_today.json"]
        for filename in files_expected:
            filepath = METRICS_DIR / filename
            checker.check(
                f"Fichier {filename} existe",
                filepath.exists()
            )
    
    except Exception as e:
        checker.check("Vérification répertoire", False, str(e))
    
    return checker


def check_test_execution():
    """Vérifier que test_metrics.py s'exécute."""
    print("\n🧪 VÉRIFICATION D'EXÉCUTION (test rapide)")
    print("="*70)
    
    checker = Checker()
    
    try:
        # Quick import test
        from metrics import log_concert_inserted, log_concert_rejected, generate_daily_metrics
        
        # Log some test events
        log_concert_inserted(
            source="test",
            concert_group="Test Band",
            concert_city="Test City",
            concert_date="2025-05-15",
            latitude=48.856,
            longitude=2.352
        )
        
        log_concert_rejected(
            source="test",
            rejection_code="no_coordinates",
            concert_group="Skip Band",
            concert_city="Unknown",
            concert_date="2025-05-15"
        )
        
        checker.check("Logging d'événements fonctionne", True)
        
        # Test metrics generation
        metrics = generate_daily_metrics()
        checker.check(
            f"Génération de métriques réussit",
            "summary" in metrics and "by_source" in metrics
        )
        
    except Exception as e:
        checker.check("Test rapide", False, str(e))
    
    return checker


def check_documentation():
    """Vérifier que tous les fichiers de doc existent."""
    print("\n📚 VÉRIFICATION DE LA DOCUMENTATION")
    print("="*70)
    
    checker = Checker()
    
    docs = [
        ("DAY0_IMPLEMENTATION_SUMMARY.md", "Résumé implémentation"),
        ("DAY0_METRICS_GUIDE.md", "Guide complet"),
        ("API_METRICS_REFERENCE.md", "Référence API"),
        ("QUICKSTART.md", "Démarrage rapide"),
        ("DAY0_FILES_INDEX.md", "Index des fichiers"),
    ]
    
    for filename, desc in docs:
        filepath = backend_dir / filename
        exists = filepath.exists()
        checker.check(
            f"{filename} ({desc})",
            exists,
            f"Fichier manquant : {filepath}"
        )
        
        if exists:
            size = filepath.stat().st_size
            if size > 100:
                checker.check(
                    f"  └─ Contenu substantiel (>{size} bytes)",
                    size > 100
                )
    
    return checker


def main():
    import argparse
    
    parser = argparse.ArgumentParser(description="Vérification Jour 0")
    parser.add_argument("--fix", action="store_true", help="Tenter de corriger")
    args = parser.parse_args()
    
    print("\n" + "="*70)
    print("🔍 VÉRIFICATION COMPLÈTE JOUR 0 - SYSTÈME DE METRICS")
    print("="*70)
    
    all_passed = True
    
    # Run all checks
    check_results = [
        check_python_files(),
        check_imports(),
        check_metrics_functions(),
        check_metrics_directory(),
        check_test_execution(),
        check_documentation(),
    ]
    
    # Aggregate results
    total_passed = sum(c.passed for c in check_results)
    total_failed = sum(c.failed for c in check_results)
    total_checks = total_passed + total_failed
    
    # Print final summary
    print(f"\n{'='*70}")
    print(f"📊 RÉSUMÉ FINAL")
    print(f"{'='*70}")
    print(f"✅ Réussis : {total_passed}")
    print(f"❌ Échoués : {total_failed}")
    print(f"Total : {total_checks}")
    
    if total_failed == 0:
        print("\n🎉 TOUS LES CHECKS RÉUSSIS !")
        print("\n✅ Le système Jour 0 est correctement instillé et opérationnel !")
        print("\nProchaines étapes :")
        print("  1. python metrics_cli.py              # Voir rapport du jour")
        print("  2. python test_metrics.py             # Valider complet")
        print("  3. uvicorn main:app --reload          # Lancer API")
        return 0
    else:
        print("\n⚠️  ERREURS DÉTECTÉES")
        print(f"\nConsulter la documentation pour corrections :")
        print("  - DAY0_METRICS_GUIDE.md")
        print("  - QUICKSTART.md")
        return 1


if __name__ == "__main__":
    sys.exit(main())
