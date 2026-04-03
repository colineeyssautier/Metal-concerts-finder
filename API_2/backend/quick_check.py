from database import SessionLocal
import models
from datetime import datetime

db = SessionLocal()
concerts = db.query(models.ConcertDB).filter(
    models.ConcertDB.date_concert >= datetime.now()
).all()

print(f"\n=== BASE DE DONNÉES ===")
print(f"Total concerts: {len(concerts)}")

if concerts:
    villes = set([c.lieu_ville for c in concerts])
    print(f"\nVilles couvertes ({len(villes)}):")
    for ville in sorted(villes):
        print(f"  - {ville}")
else:
    print("\n⚠️  LA BASE EST VIDE - IL FAUT LANCER LE SCRAPING")
    print("\nPour remplir la base, exécutez:")
    print("  python ai_agent.py")
    print("\nCela prendra 10-15 minutes mais ne sera fait QU'UNE FOIS.")
    print("Ensuite, les recherches seront instantanées !")

db.close()
