"""Script pour supprimer manuellement les concerts passés de la base de données"""
import sqlite3
from datetime import datetime

# Connexion à la base de données
conn = sqlite3.connect('concerts.db')
cursor = conn.cursor()

# Date actuelle
now = datetime.now().isoformat()

# Compter les concerts passés
cursor.execute('SELECT COUNT(*) FROM concerts WHERE date_concert < ?', (now,))
count_before = cursor.fetchone()[0]

if count_before == 0:
    print("✅ Aucun concert passé à supprimer.")
else:
    print(f"🔍 {count_before} concerts passés détectés.")
    
    # Supprimer les concerts passés
    cursor.execute('DELETE FROM concerts WHERE date_concert < ?', (now,))
    conn.commit()
    
    print(f"✅ {count_before} concerts passés supprimés avec succès !")

# Afficher le nombre de concerts restants
cursor.execute('SELECT COUNT(*) FROM concerts')
count_after = cursor.fetchone()[0]
print(f"\n📊 Concerts à venir dans la base : {count_after}")

conn.close()
