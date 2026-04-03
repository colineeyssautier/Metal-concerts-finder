import sqlite3
import os

# Nom du fichier base de données
db_path = "concerts.db"

print(f"--- VÉRIFICATION DE LA BASE DE DONNÉES : {db_path} ---")

if not os.path.exists(db_path):
    print(f"❌ Le fichier {db_path} n'existe pas encore.")
else:
    try:
        # Connexion à la base SQLite
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        
        # Récupérer la liste des tables
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table';")
        tables = cursor.fetchall()
        
        for table in tables:
            table_name = table[0]
            print(f"\n📂 TABLE : {table_name}")
            
            # Récupérer tout le contenu
            cursor.execute(f"SELECT * FROM {table_name}")
            rows = cursor.fetchall()
            
            print(f"   Nombre d'entrées : {len(rows)}")
            print("   5 premiers résultats :")
            for row in rows[:5]:
                print(f"   - {row}")
                
        conn.close()
    except Exception as e:
        print(f"❌ Erreur de lecture : {e}")