import sqlite3

conn = sqlite3.connect('concerts.db')
cursor = conn.cursor()

# Compter les concerts
cursor.execute('SELECT COUNT(*) FROM concerts')
count = cursor.fetchone()[0]
print(f'Nombre de concerts dans la base: {count}')

# Afficher quelques exemples
if count > 0:
    cursor.execute('SELECT groupe_nom, lieu_ville, date_concert, subgenre FROM concerts LIMIT 5')
    print('\nExemples de concerts:')
    for row in cursor.fetchall():
        print(f'  - {row[0]} à {row[1]} le {row[2][:10]} ({row[3]})')
else:
    print('\n⚠️ La base de données est VIDE ! Aucun concert à afficher.')
    print('   Vous devez exécuter ai_agent.py pour remplir la base.')

conn.close()
