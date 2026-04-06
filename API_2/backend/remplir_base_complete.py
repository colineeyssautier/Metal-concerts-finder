"""
Script legacy de bootstrap complet de la base.
Conservé pour compatibilité, mais il suit désormais la stratégie France-only actuelle.
"""

print("\n" + "="*70)
print("REMPLISSAGE COMPLET DE LA BASE DE DONNÉES FRANCE")
print("="*70)
print("⚠️  Script legacy conservé pour compatibilité")
print("\n⏱️  Durée estimée : 10-15 minutes")
print("📍 Couverture : France uniquement (stratégie actuelle)")
print("💾 Résultat : Base persistante - ne sera fait qu'UNE FOIS\n")

confirmation = input("Voulez-vous continuer ? (o/n) : ")

if confirmation.lower() != 'o':
    print("\n❌ Annulé")
    exit()

print("\n🚀 Démarrage du bootstrap complet France...\n")

from ai_agent import lancer_recherche
lancer_recherche(auto_mode=True)

print("\n" + "="*70)
print("✅ BASE DE DONNÉES REMPLIE")
print("="*70)
print("\n📊 Vérifiez la couverture avec : python quick_check.py")
print("🇫🇷 Les recherches France sont maintenant instantanées !")
print("🔄 Auto-refresh : toutes les 24h pour rester à jour\n")
