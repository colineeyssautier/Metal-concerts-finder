#!/usr/bin/env python3
"""
Point d'entrée conservé pour compatibilité.

L'ancienne version de ce fichier pilotait continuous_scraper.py,
supprimé lors du passage à l'architecture config-driven.
La commande historique `python launcher.py` redirige désormais
vers launcher_v2.py.
"""

from launcher_v2 import main


if __name__ == "__main__":
    main()
