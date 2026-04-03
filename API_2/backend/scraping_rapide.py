"""
Script de scraping rapide - Focus sur les groupes populaires
Au lieu de chercher par ville (lent), on cherche les tournées des groupes populaires
"""
from scraper_setlistfm import scraper_setlistfm_par_artiste, METAL_BANDS
from ai_agent import inserer_directement_en_base, get_coordinates
from datetime import datetime
import time
import random

def scraping_rapide():
    """Scraping rapide basé sur les artistes au lieu des villes"""
    print("🚀 Scraping rapide - Focus sur les groupes populaires")
    print("=" * 70)
    
    concerts_bruts = []
    
    # Chercher les tournées des groupes populaires
    for i, band in enumerate(METAL_BANDS[:30], 1):  # Top 30 groupes
        try:
            print(f"\n[{i}/30] Recherche de {band}...")
            concerts = scraper_setlistfm_par_artiste(band, max_results=15)
            
            if concerts:
                concerts_bruts.extend(concerts)
                print(f"  ✅ {len(concerts)} concerts trouvés")
            else:
                print(f"  ℹ️  Aucun concert trouvé")
            
            time.sleep(1)  # Respecter l'API
            
        except KeyboardInterrupt:
            print("\n\n⚠️  Interruption demandée par l'utilisateur")
            break
        except Exception as e:
            print(f"  ❌ Erreur: {e}")
            continue
    
    print(f"\n\n{'=' * 70}")
    print(f"📊 Total: {len(concerts_bruts)} concerts collectés")
    print(f"{'=' * 70}\n")
    
    if not concerts_bruts:
        print("❌ Aucun concert trouvé. Abandon.")
        return
    
    # Dédoublonner
    concerts_uniques = {}
    for concert in concerts_bruts:
        cle = f"{concert['groupe']}_{concert['ville']}_{concert['date']}"
        concerts_uniques[cle] = concert
    
    print(f"📊 {len(concerts_uniques)} concerts uniques après déduplication\n")
    print("💾 Insertion dans la base de données...")
    print("=" * 70 + "\n")
    
    inserted = 0
    skipped = 0
    
    for i, (cle, item) in enumerate(concerts_uniques.items(), 1):
        try:
            print(f"[{i}/{len(concerts_uniques)}] {item['groupe']} - {item['ville']}", end=" ... ")
            
            # Géocodage
            lat, lon = get_coordinates(item["ville"])
            
            if lat is None:
                print("❌ Pas de coordonnées")
                skipped += 1
                continue
            
            # Préparer les données
            try:
                date_obj = datetime.fromisoformat(item["date"].replace('Z', '+00:00'))
            except:
                date_obj = datetime(2026, 6, 1, 20, 0, 0)
            
            donnees_propres = {
                "groupe_nom": item["groupe"],
                "subgenre": item["genre"],
                "date_concert": date_obj,
                "lieu_ville": item["ville"],
                "lieu_lat": lat,
                "lieu_lon": lon,
                "popularite_score": random.randint(10, 100)
            }
            
            # Insérer
            result = inserer_directement_en_base(donnees_propres)
            if result:
                print("✅")
                inserted += 1
            else:
                print("⏭️ (existe déjà)")
                skipped += 1
                
        except KeyboardInterrupt:
            print("\n\n⚠️  Interruption demandée")
            break
        except Exception as e:
            print(f"❌ Erreur: {e}")
            skipped += 1
    
    print(f"\n{'=' * 70}")
    print("✅ SCRAPING TERMINÉ")
    print(f"{'=' * 70}")
    print(f"  ✅ Insérés: {inserted} nouveaux concerts")
    print(f"  ⏭️  Ignorés: {skipped} (doublons ou erreurs)")
    print(f"{'=' * 70}\n")

if __name__ == "__main__":
    from database import engine
    import models
    models.Base.metadata.create_all(bind=engine)
    
    scraping_rapide()
