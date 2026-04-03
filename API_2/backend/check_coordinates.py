"""
Script de vérification des coordonnées GPS dans la base de données
"""
from database import SessionLocal
import models
from datetime import datetime

db = SessionLocal()

# Récupérer tous les concerts à venir
concerts = db.query(models.ConcertDB).filter(
    models.ConcertDB.date_concert >= datetime.now()
).all()

print("\n" + "="*70)
print("VÉRIFICATION DES COORDONNÉES GPS")
print("="*70)
print(f"\nTotal concerts à venir : {len(concerts)}\n")

# Vérifier les coordonnées invalides
concerts_sans_coords = []
concerts_coords_nulles = []
concerts_ok = []

for concert in concerts:
    if concert.lieu_lat is None or concert.lieu_lon is None:
        concerts_coords_nulles.append(concert)
    elif concert.lieu_lat == 0.0 or concert.lieu_lon == 0.0:
        concerts_sans_coords.append(concert)
    else:
        concerts_ok.append(concert)

print(f"✅ Concerts avec coordonnées valides : {len(concerts_ok)}")
print(f"⚠️  Concerts avec coordonnées à 0.0    : {len(concerts_sans_coords)}")
print(f"❌ Concerts avec coordonnées NULL     : {len(concerts_coords_nulles)}")

if concerts_coords_nulles:
    print("\n" + "="*70)
    print("CONCERTS AVEC COORDONNÉES NULL")
    print("="*70)
    for concert in concerts_coords_nulles[:10]:
        print(f"ID {concert.id}: {concert.groupe_nom} à {concert.lieu_ville}")
        print(f"   Lat: {concert.lieu_lat}, Lon: {concert.lieu_lon}")

if concerts_sans_coords:
    print("\n" + "="*70)
    print("CONCERTS AVEC COORDONNÉES À 0.0")
    print("="*70)
    for concert in concerts_sans_coords[:10]:
        print(f"ID {concert.id}: {concert.groupe_nom} à {concert.lieu_ville}")
        print(f"   Lat: {concert.lieu_lat}, Lon: {concert.lieu_lon}")

if concerts_ok:
    print("\n" + "="*70)
    print("EXEMPLES DE CONCERTS AVEC COORDONNÉES VALIDES")
    print("="*70)
    for concert in concerts_ok[:5]:
        print(f"{concert.groupe_nom} à {concert.lieu_ville}")
        print(f"   📍 GPS: {concert.lieu_lat}, {concert.lieu_lon}")

# Statistiques par ville
print("\n" + "="*70)
print("COORDONNÉES PAR VILLE")
print("="*70)

from collections import defaultdict
villes_coords = defaultdict(list)

for concert in concerts:
    villes_coords[concert.lieu_ville].append({
        'lat': concert.lieu_lat,
        'lon': concert.lieu_lon,
        'groupe': concert.groupe_nom
    })

for ville in sorted(villes_coords.keys()):
    coords_list = villes_coords[ville]
    premier = coords_list[0]
    
    if premier['lat'] is None or premier['lon'] is None:
        status = "❌ NULL"
    elif premier['lat'] == 0.0 or premier['lon'] == 0.0:
        status = "⚠️ 0.0"
    else:
        status = f"✅ {premier['lat']:.4f}, {premier['lon']:.4f}"
    
    print(f"{ville:20s} ({len(coords_list):2d} concerts) : {status}")

db.close()

print("\n" + "="*70)
print("RÉSUMÉ")
print("="*70)
if len(concerts_ok) == len(concerts):
    print("✅ Toutes les coordonnées sont valides !")
    print("   La recherche géographique devrait fonctionner correctement.")
elif len(concerts_coords_nulles) > 0 or len(concerts_sans_coords) > 0:
    print("⚠️ Certains concerts ont des coordonnées invalides.")
    print("   Cela peut affecter la recherche géographique.")
    print("\n💡 Solution : Relancer le géocodage pour ces concerts")
print("="*70 + "\n")
