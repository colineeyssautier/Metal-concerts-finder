"""Script to remove duplicate concerts from the database"""
import sqlite3
from datetime import datetime

DB_PATH = "concerts.db"

print("[CLEANUP] Removing duplicate concerts...\n")

conn = sqlite3.connect(DB_PATH)
cursor = conn.cursor()

# Find duplicates
cursor.execute('''
    SELECT groupe_nom, lieu_ville, date_concert, COUNT(*) as count
    FROM concerts
    GROUP BY groupe_nom, lieu_ville, date_concert
    HAVING COUNT(*) > 1
''')

duplicates = cursor.fetchall()

if not duplicates:
    print("[INFO] No duplicates found. Database is clean!")
else:
    print(f"[FOUND] {len(duplicates)} groups of duplicates\n")
    
    total_removed = 0
    
    for groupe, ville, date, count in duplicates:
        print(f"[DUPLICATE] {groupe} in {ville} on {date} ({count} copies)")
        
        # Keep only the first entry, delete the rest
        cursor.execute('''
            DELETE FROM concerts
            WHERE id NOT IN (
                SELECT MIN(id)
                FROM concerts
                WHERE groupe_nom = ? AND lieu_ville = ? AND date_concert = ?
            )
            AND groupe_nom = ? AND lieu_ville = ? AND date_concert = ?
        ''', (groupe, ville, date, groupe, ville, date))
        
        removed = cursor.rowcount
        total_removed += removed
        print(f"  [REMOVED] {removed} duplicate(s)\n")
    
    conn.commit()
    print(f"\n[SUCCESS] Total duplicates removed: {total_removed}")

# Show final count
cursor.execute('SELECT COUNT(*) FROM concerts')
final_count = cursor.fetchone()[0]
print(f"[INFO] Total concerts in database: {final_count}\n")

conn.close()
