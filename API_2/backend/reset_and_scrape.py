"""Script tout-en-un pour réinitialiser et remplir la base avec de VRAIS concerts"""
import os
import sys
import sqlite3
import subprocess
import time

# Configuration
DB_PATH = "concerts.db"
MAIN_PY = "main.py"

print("=" * 60)
print("🤖 RESET & SCRAPE - Remplissage avec de VRAIS concerts")
print("=" * 60)

# Étape 1: Arrêter tous les processus Python (serveurs)
print("\n1️⃣ Arrêt des serveurs en cours...")
try:
    subprocess.run(["taskkill", "/F", "/IM", "python.exe"], 
                   capture_output=True, timeout=5)
    time.sleep(2)
    print("   ✅ Serveurs arrêtés")
except:
    print("   ⚠️ Impossible d'arrêter les serveurs (peut-être déjà arrêtés)")

# Étape 2: Supprimer l'ancienne base
print("\n2️⃣ Suppression de l'ancienne base de données...")
if os.path.exists(DB_PATH):
    try:
        os.remove(DB_PATH)
        print("   ✅ Base supprimée")
    except Exception as e:
        print(f"   ❌ Erreur: {e}")
        print("   💡 Fermez manuellement tous les programmes Python et réessayez")
        sys.exit(1)
else:
    print("   ℹ️ Aucune base à supprimer")

# Étape 3: Créer la nouvelle base vide
print("\n3️⃣ Création de la nouvelle base...")
from database import engine
import models
models.Base.metadata.create_all(bind=engine)
print("   ✅ Base créée (vide)")

# Étape 4: Lancer le scraping
print("\n4️⃣ Scraping de VRAIS concerts (Bandsintown API)...")
print("   ⚠️ AUCUNE DONNÉE HARDCODÉE ne sera ajoutée!\n")

from ai_agent import lancer_recherche
lancer_recherche()

# Étape 5: Vérifier le résultat
print("\n5️⃣ Vérification du résultat...")
conn = sqlite3.connect(DB_PATH)
cursor = conn.cursor()
cursor.execute("SELECT COUNT(*) FROM concerts")
count = cursor.fetchone()[0]

if count > 0:
    print(f"   ✅ {count} concerts RÉELS ajoutés!")
    
    cursor.execute("SELECT groupe_nom, lieu_ville, date_concert FROM concerts LIMIT 5")
    print("\n   Exemples:")
    for row in cursor.fetchall():
        print(f"      • {row[0]} à {row[1]} le {row[2][:10]}")
else:
    print("   ⚠️ AUCUN concert trouvé lors du scraping")
    print("   Raisons possibles:")
    print("      - Pas de connexion internet")
    print("      - API Bandsintown bloquée")
    print("      - Pas de concerts annoncés pour les groupes recherchés")

conn.close()

print("\n" + "=" * 60)
print("✅ TERMINÉ! Vous pouvez maintenant:")
print("   1. Lancer le serveur: python main.py")
print("   2. Ouvrir le site web")
print("   3. Faire une recherche (vide = tous les concerts)")
print("=" * 60)
