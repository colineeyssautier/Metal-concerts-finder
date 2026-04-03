# Système de Base de Données Persistante

## Comment ça fonctionne

### 1️⃣ Remplissage initial (UNE FOIS)
```bash
cd API_2/backend
python remplir_base_complete.py
```
- ⏱️ Durée : 10-15 minutes
- 📍 Résultat : ~500-1000 concerts dans toute l'Europe
- 💾 Stockage : Fichier `concerts.db` (SQLite)

### 2️⃣ Recherches utilisateur (INSTANTANÉES)
- Quand un utilisateur cherche "Warsaw" → Lecture dans `concerts.db`
- Quand un utilisateur cherche "Prague" → Lecture dans `concerts.db`
- **Aucun scraping** = Réponse en millisecondes
- La base contient **DÉJÀ** toutes les données

### 3️⃣ Maintenance automatique
- ✅ **Suppression auto** des concerts passés (chaque démarrage du serveur)
- ✅ **Scraping auto** toutes les 24h (maintient la base à jour)
- ✅ **Déduplication** automatique (pas de doublons)

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                    UTILISATEUR                               │
│              Cherche "Prague" ou "Warsaw"                    │
└────────────────────┬────────────────────────────────────────┘
                     │
                     │ HTTP Request
                     ↓
┌─────────────────────────────────────────────────────────────┐
│                   API BACKEND                                │
│            (FastAPI sur port 8000)                           │
│                                                              │
│  1. Géocode "Prague" → lat/lon                              │
│  2. SELECT * FROM concerts                                   │
│     WHERE distance(lat, lon) < 50km                         │
│  3. Retourne JSON                                           │
└────────────────────┬────────────────────────────────────────┘
                     │
                     │ SQL Query (INSTANTANÉ)
                     ↓
┌─────────────────────────────────────────────────────────────┐
│               BASE DE DONNÉES                                │
│                  concerts.db                                 │
│                   (SQLite)                                   │
│                                                              │
│  Table: concerts                                             │
│  - id                                                        │
│  - groupe_nom                                                │
│  - lieu_ville                                                │
│  - lieu_lat, lieu_lon                                        │
│  - date_concert                                              │
│  - subgenre                                                  │
│  - popularite_score                                          │
│                                                              │
│  Contient : 500-1000 concerts en Europe                     │
│  Mise à jour : Toutes les 24h                               │
└─────────────────────────────────────────────────────────────┘
```

## Persistance des données

### ✅ La base NE SE VIDE JAMAIS
- Le fichier `concerts.db` reste sur le disque
- Même si vous arrêtez le serveur
- Même si vous redémarrez l'ordinateur
- Les données restent

### ✅ Quand les données changent
1. **Concerts passés** → Supprimés automatiquement au démarrage
2. **Nouveaux concerts** → Ajoutés toutes les 24h
3. **Doublons** → Détectés et ignorés

## Flux de scraping (toutes les 24h)

```
┌──────────────────────────────────────────────────────────────┐
│              SCRAPING AUTOMATIQUE                             │
│              (Toutes les 24h)                                 │
└──────────┬───────────────────────────────────────────────────┘
           │
           ├──> 1. Setlist.fm API
           │       • Cherche 50 groupes populaires
           │       • Obtient leurs tournées (30 dates/groupe)
           │       • Résultat : ~500-1000 concerts
           │       • Couvre TOUTE l'Europe automatiquement
           │
           ├──> 2. Bandsintown API
           │       • Complète avec d'autres groupes
           │       • Ajoute ~100-200 concerts
           │
           ├──> 3. Songkick (si besoin)
           │       • Scraping de secours
           │
           ↓
    ┌──────────────────────────────┐
    │  GÉOCODAGE                    │
    │  Ville → Coordonnées GPS      │
    └──────────┬───────────────────┘
               │
               ↓
    ┌──────────────────────────────┐
    │  DÉDUPLICATION                │
    │  Ignore les doublons          │
    └──────────┬───────────────────┘
               │
               ↓
    ┌──────────────────────────────┐
    │  INSERT INTO concerts.db      │
    │  Données PERSISTANTES         │
    └──────────────────────────────┘
```

## Pourquoi c'est efficace

### Scraping par tournées (pas par ville)
- ❌ **Ancienne méthode** : Chercher 60 villes une par une = 1h+
- ✅ **Nouvelle méthode** : Chercher 50 groupes en tournée = 15 min
- **Résultat identique** : Couverture complète de l'Europe
- **Pourquoi** : Un groupe en tournée joue dans 20-30 villes

### Exemple concret
```
Architects en tournée 2026:
  - London (GB)
  - Paris (FR)
  - Berlin (DE)
  - Warsaw (PL)      ← Europe de l'Est couvert !
  - Prague (CZ)      ← Europe de l'Est couvert !
  - Budapest (HU)    ← Europe de l'Est couvert !
  - Vienna (AT)
  - Munich (DE)
  - ... (25+ villes)

→ Une seule requête API = 25+ villes couvertes
→ 50 groupes = toutes les villes européennes majeures
```

## Villes automatiquement couvertes

Avec 50 groupes metal populaires, le système couvre naturellement :

### Europe de l'Ouest
✅ Paris, Lyon, Marseille, Toulouse, Nantes, Bordeaux
✅ London, Manchester, Birmingham, Glasgow
✅ Berlin, Munich, Hamburg, Frankfurt, Cologne
✅ Amsterdam, Brussels, Antwerp

### Europe du Sud
✅ Madrid, Barcelona, Valencia, Seville
✅ Rome, Milan, Turin, Bologna
✅ Lisbon, Porto

### Europe de l'Est (automatique via les tournées !)
✅ **Prague** (CZ)
✅ **Warsaw, Krakow** (PL)
✅ **Budapest** (HU)
✅ **Vienna** (AT)
✅ **Bratislava** (SK)
✅ **Bucharest** (RO)
✅ **Sofia** (BG)

### Scandinavie
✅ Stockholm, Gothenburg, Oslo, Copenhagen, Helsinki

## État actuel vs État désiré

### 📊 État ACTUEL (avant scraping complet)
```
Total concerts : 16
Villes : Berlin, Munich, Hamburg, London, Helsinki, etc.
Manque : Warsaw, Prague, Budapest, Barcelone, Madrid...
```

### 🎯 État DÉSIRÉ (après scraping complet)
```
Total concerts : 500-1000
Villes : 50+ villes européennes
Inclut : Warsaw ✅, Prague ✅, Budapest ✅, etc.
```

## Comment passer à l'état désiré

```bash
# 1. Aller dans le dossier backend
cd API_2/backend

# 2. Lancer le remplissage complet (UNE FOIS)
python remplir_base_complete.py

# 3. Attendre 10-15 minutes

# 4. Vérifier le résultat
python quick_check.py

# 5. Tester les recherches
#    → "Warsaw" trouvera des concerts
#    → "Prague" trouvera des concerts
#    → Recherches = instantanées (milliseconds)
```

## Maintenance zéro

Une fois la base remplie :
- ✅ Aucune action manuelle requise
- ✅ Mise à jour automatique toutes les 24h
- ✅ Suppression auto des concerts passés
- ✅ Déduplication automatique
- ✅ Les utilisateurs ont toujours des résultats à jour

## Fichiers importants

```
API_2/backend/
├── concerts.db                    ← BASE DE DONNÉES (persistante)
├── main.py                        ← Serveur API
├── ai_agent.py                    ← Logique de scraping
├── scraper_setlistfm.py          ← Scraper Setlist.fm
├── database.py                    ← Configuration SQLite
├── remplir_base_complete.py      ← Script de remplissage initial
└── quick_check.py                ← Vérification rapide
```

## FAQ

**Q: Combien de temps prend une recherche utilisateur ?**
A: < 100ms (lecture SQL simple)

**Q: Combien de fois faut-il scraper ?**
A: 1 fois manuellement + auto toutes les 24h

**Q: Que se passe-t-il si j'arrête le serveur ?**
A: Rien, `concerts.db` reste intact

**Q: La base va-t-elle grossir indéfiniment ?**
A: Non, concerts passés supprimés auto

**Q: Pourquoi Warsaw/Prague ne donnent rien ?**
A: La base n'a jamais été complètement remplie (scraping interrompu)

**Q: Quel est l'intérêt du scraping par tournées ?**
A: Plus rapide + meilleure couverture + trouve toutes les villes automatiquement
