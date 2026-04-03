"""
Script de remplissage complet de la base de données européenne
À exécuter UNE FOIS - prend 10-15 min mais remplit toute l'Europe
"""

print("\n" + "="*70)
print("REMPLISSAGE COMPLET DE LA BASE DE DONNÉES EUROPÉENNE")
print("="*70)
print("\n⏱️  Durée estimée : 10-15 minutes")
print("📍 Couverture : Toute l'Europe (50+ villes)")
print("💾 Résultat : Base persistante - ne sera fait qu'UNE FOIS\n")

confirmation = input("Voulez-vous continuer ? (o/n) : ")

if confirmation.lower() != 'o':
    print("\n❌ Annulé")
    exit()

print("\n🚀 Démarrage du scraping complet...\n")

from ai_agent import lancer_recherche
lancer_recherche(auto_mode=True)

print("\n" + "="*70)
print("✅ BASE DE DONNÉES REMPLIE")
print("="*70)
print("\n📊 Vérifiez la couverture avec : python quick_check.py")
print("🌐 Les recherches sont maintenant instantanées !")
print("🔄 Auto-refresh : toutes les 24h pour rester à jour\n")
