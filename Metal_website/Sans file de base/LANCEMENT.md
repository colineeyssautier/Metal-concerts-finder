# 🎸 GUIDE DE LANCEMENT - METAL CONCERTS

## 🚀 DÉMARRAGE RAPIDE

### Méthode Simple (Recommandée)

**Double-cliquez sur `START_SERVER.bat`** à la racine du projet.

Le serveur démarrera automatiquement et restera actif. Une fois démarré :
1. Ouvrez `Metal website/Metal website.html` dans votre navigateur
2. Le site se connectera automatiquement au serveur

### Méthode Manuelle (Alternative)

```powershell
cd API_2\backend
python main.py
```

Puis ouvrez le fichier HTML dans votre navigateur.

---

## ✅ CORRECTIONS APPORTÉES

### 1. **Suppression de tout le contenu hardcodé**
   - ❌ Supprimé : Cartes hardcodées (Ice Nine Kills, Mister Misery, Motionless in White)
   - ❌ Supprimé : Section "Tours in Europe" hardcodée
   - ✅ Remplacé par : Chargement dynamique depuis la base de données

### 2. **Chargement automatique des concerts**
   - ✅ Nouveau conteneur : `upcoming-concerts-container`
   - ✅ Fonction JavaScript : `loadUpcomingConcerts()`
   - ✅ Chargement au démarrage de la page
   - ✅ Rechargement après chaque scraping

### 3. **Scraping automatique au démarrage**
   - ✅ Détection automatique de base vide
   - ✅ Lancement automatique du scraping initial
   - ✅ Scraping automatique toutes les 24h

### 4. **Indicateurs visuels intelligents**
   - 📭 Si base vide : Message invitant à cliquer sur "Update Database"
   - 🎸 Si concerts disponibles : Affichage des 9 prochains concerts
   - ⚠️ Si API non disponible : Message d'erreur avec instructions

### 5. **Filtrage des concerts passés** ⭐ NOUVEAU
   - 🧹 Nettoyage automatique au démarrage du serveur
   - ✅ Tous les endpoints filtrent par date future
   - ❌ Aucun concert passé ne s'affiche jamais

### 6. **Recherche par sous-genre améliorée** ⭐ NOUVEAU
   - 🌍 Recherche par sous-genre = **tous les concerts de ce genre dans les grandes villes d'Europe**
   - 📊 Jusqu'à 100 résultats pour les recherches par genre
   - 🎯 42 grandes villes européennes couvertes (Paris, Londres, Berlin, Madrid, etc.)
   - 💡 Message informatif affichant le nombre de concerts trouvés

---

## 🎯 FONCTIONNALITÉS DE RECHERCHE

### **Recherche par Sous-Genre** (Nouveau comportement)
Quand vous sélectionnez un sous-genre (ex: "metalcore") et cliquez sur "Start headbanging" :
- ✅ **TOUS** les concerts metalcore dans les grandes villes européennes s'affichent
- ✅ Maximum 100 résultats, triés par date
- ✅ Villes incluses : Paris, Lyon, Marseille, Berlin, Munich, London, Madrid, Barcelona, Amsterdam, Rome, Milan, Stockholm, etc.

### **Recherche par Ville**
- Si vous entrez une ville **sans** sous-genre → Concerts dans un rayon de 50km
- Si vous entrez une ville **avec** un sous-genre → Concerts de ce genre dans cette ville spécifique

### **Recherche par Groupe**
- Recherche tous les concerts du groupe dans la base

### **Recherche par Date**
- Affiche uniquement les concerts à cette date précise

---

## 🚀 COMMENT LANCER LE SITE

### Étape 1 : Lancer le Backend (API)

```powershell
cd "c:\Users\colin\OneDrive\Dokumente\METAL_WEBSITE_COMPLET\API_2\backend"
python main.py
```

**Ce qui se passe :**
- ✅ Le serveur FastAPI démarre sur `http://127.0.0.1:8000`
- ✅ Vérifie si la base de données est vide
- ✅ Si vide → Lance automatiquement un scraping initial
- ✅ Scrape depuis 4 sources :
  - 📡 **RSS Feeds** : Salles de concert européennes (Bataclan, Olympia, etc.)
  - 🎵 **Setlist.fm** : API officielle (18+ villes européennes)
  - 🎸 **Bandsintown** : API officielle (concerts de groupes populaires)
  - 🎤 **Songkick** : Scraping de pages publiques
- ⏱️ Temps estimé : 30 secondes à 2 minutes

**Logs attendus :**
```
============================================================
🚀 DÉMARRAGE DU SERVEUR
============================================================
⚠️  Base de données vide détectée
🤖 Lancement d'un scraping initial automatique...
============================================================

✅ Scraping initial lancé en arrière-plan

📅 Auto-scraping activé : toutes les 24h
============================================================

INFO:     Started server process
INFO:     Uvicorn running on http://127.0.0.1:8000

[SEARCH] Trying RSS scraping...
[SEARCH] Trying Setlist.fm API...
[SUCCESS] Setlist.fm found 45 concerts
...
```

---

### Étape 2 : Ouvrir le Frontend

**Option A : Avec Live Server (VS Code)**
1. Clic droit sur `Metal website.html`
2. Sélectionner "Open with Live Server"
3. Le navigateur s'ouvre automatiquement

**Option B : Double-clic**
1. Double-cliquer sur `Metal website.html`
2. Le site s'ouvre dans votre navigateur par défaut

**URL :** `http://127.0.0.1:5500/Metal website/Metal website.html` ou `file:///...`

---

### Étape 3 : Vérifier le Fonctionnement

**Au chargement de la page :**
1. Section "Upcoming Metal Concerts" affiche :
   - Si scraping terminé : Les 9 prochains concerts 🎸
   - Si scraping en cours : "Loading upcoming concerts..."
   - Si base vide : Message explicatif 📭

2. Bouton "Update Database (Admin)" :
   - Permet de relancer manuellement un scraping
   - Utile pour ajouter plus de concerts

3. Barre de recherche :
   - Recherche par nom de groupe
   - Filtre par date
   - Filtre par ville (avec géolocalisation)
   - Filtre par sous-genre

---

## 🎯 CE QUI EST 100% DYNAMIQUE MAINTENANT

### ✅ Aucun hardcoding
- Tous les concerts proviennent de sources web réelles
- Aucune donnée en dur dans le HTML

### ✅ Sources de données légales
- **RSS Feeds** : Flux publics de salles de concert
- **Setlist.fm API** : Avec clé API gratuite
- **Bandsintown API** : API publique gratuite
- **Songkick** : Scraping de pages publiques

### ✅ Données riches
- Nom du groupe
- Ville
- Date et heure
- Coordonnées GPS (géocodage automatique)
- Sous-genre détecté (metalcore, deathcore, etc.)
- Score de popularité

---

## 🔧 DÉPANNAGE

### Problème : La page affiche "Cannot connect to the API"
**Solution :**
```powershell
cd "c:\Users\colin\OneDrive\Dokumente\METAL_WEBSITE_COMPLET\API_2\backend"
python main.py
```
Vérifiez que le serveur est bien lancé sur le port 8000.

### Problème : Aucun concert ne s'affiche
**Solution 1 : Attendre**
- Le scraping initial prend 30s à 2min
- Rafraîchissez la page après quelques minutes

**Solution 2 : Scraping manuel**
- Cliquez sur "Update Database (Admin)"
- Attendez le message de confirmation

**Solution 3 : Vérifier la base**
```powershell
cd "c:\Users\colin\OneDrive\Dokumente\METAL_WEBSITE_COMPLET\API_2\backend"
python check_db.py
```

### Problème : Erreur "ModuleNotFoundError"
**Solution :**
```powershell
cd "c:\Users\colin\OneDrive\Dokumente\METAL_WEBSITE_COMPLET\API_2\backend"
pip install -r requirements.txt
```

---

## 📊 PERFORMANCE ATTENDUE

### Nombre de concerts scrapés
- **Minimum** : 30-50 concerts (si quelques sources échouent)
- **Typique** : 100-200 concerts (toutes sources actives)
- **Maximum** : 300+ concerts (avec Setlist.fm très actif)

### Villes couvertes
- **France** : Paris, Lyon, Marseille, Toulouse, Nantes, Strasbourg
- **Allemagne** : Berlin, Munich, Hamburg, Cologne
- **UK** : London, Manchester, Birmingham
- **Espagne** : Madrid, Barcelona, Valencia
- **Autres** : Amsterdam, Brussels, Antwerp, Milan, Rome, etc.

### Genres détectés
- Metal, Metalcore, Deathcore, Hardcore
- Death Metal, Black Metal, Thrash Metal
- Djent, Progressive Metal, Doom Metal

---

## 🎉 RÉSULTAT FINAL

**Site 100% dynamique qui :**
- ✅ Trouve automatiquement des concerts sur le web
- ✅ N'utilise AUCUNE donnée hardcodée
- ✅ Se met à jour automatiquement toutes les 24h
- ✅ Permet des recherches avancées (ville, date, genre)
- ✅ Affiche les 9 prochains concerts au chargement
- ✅ Fonctionne avec plusieurs sources légales

**Objectif atteint ! 🤘**
