# DOCUMENTATION - SCRAPER CONTINU ET GRID GÉOGRAPHIQUE

## Vue d'ensemble

Le système de scraping a été complètement refactorisé pour:
1. **Éliminer les listes de villes hardcodées** - Utilisation d'un grid géographique dynamique
2. **Couvrir l'Europe systématiquement** - Quadrillage en cellules de 100km x 100km
3. **Détecter tous les genres metal** - Amélioration de la détection des subgenres
4. **Scraper en continu** - Processus automatique et itératif

## Architecture

### 1. Module de Grid Géographique (`geographic_grid.py`)

Génère dynamiquement des points de recherche sur l'Europe sans hardcoding de villes.

**Caractéristiques:**
- Divise l'Europe en grille 100km x 100km
- ~80-100 cellules pour couvrir toute l'Europe
- Chaque cellule représente une zone de recherche
- Conversion automatique entre km et degrés de latitude/longitude
- Reverse geocoding pour trouver les villes proches de chaque point

**Limites géographiques:**
- Latitude: 35°N (Sud) à 71°N (Nord)
- Longitude: -10°W (Ouest) à 40°E (Est)

### 2. Scraper Continu (`continuous_scraper.py`)

Lance le scraping du grid complet en boucle infinie avec persistance de l'état.

**Fonctionnement:**
1. Génère le grid géographique (~80 cellules)
2. Pour chaque cellule:
   - Trouve la ville la plus proche (reverse geocoding)
   - Scrape les concerts via Setlist.fm API pour cette ville
   - Filtre automatiquement pour les genres metal uniquement
3. Déduplique les concerts (même groupe, ville, date)
4. Insère dans la base de données
5. Sauvegarde la position actuelle (reprendre en cas d'interruption)
6. Boucle infinie avec intervalle de 24h entre les cycles

**Fichier d'état:**
- `.scraping_state.json` - Persiste la progression
- Permet de reprendre depuis le dernier point en cas d'arrêt

### 3. Détection Améliorée des Genres Metal (`scraper_setlistfm.py`)

Fonction `detecter_genre_metal()` améliorée pour couvrir:
- **Genres core**: metalcore, deathcore, mathcore, grindcore, hardcore
- **Genres progressif/technique**: progressive-metal, djent
- **Genres obscur**: black-metal, death-metal, doom-metal, thrash-metal
- **Genres variés**: folk-metal, symphonic-metal, gothic-metal, industrial-metal, nu-metal
- **Metal générique**: tous les autres subgenres metal

**Logique de détection:**
1. Cherche des mots-clés spécifiques pour identifier le subgenre exact
2. Utilise une liste étendue de noms de groupes metal connus
3. Accepte les thèmes sombres/agressifs comme indicateurs
4. Retourne une liste de subgenres (un artiste peut avoir plusieurs étiquettes)

### 4. Integration au Serveur (`main.py`)

Le serveur FastAPI lance maintenant automatiquement le scraper continu au démarrage:
- Base de données vide → Lance 1 cycle complet au démarrage
- Ensuite → Lance un nouveau cycle toutes les 24h en arrière-plan
- Le serveur continue de répondre aux requêtes pendant le scraping

**Endpoints API** (pas de changement):
- `GET /api/concerts/upcoming` - Concerts à venir (top 9)
- `GET /api/concerts/search` - Recherche avancée par coordonnées, dates, genres
- `GET /api/geocode` - Géocodage ville → lat/lon
- `POST /api/data/update` - Insertion directe (utilisée par le scraper)

**Frontend** (pas d'hardcoding):
- L'utilisateur tape une ville
- Frontend géocode automatiquement (Nominatim)
- Backend retourne les concerts dans le rayon (50km par défaut)

## Utilisation

### Lancer le serveur API (avec scraping automatique)

```bash
cd API_2/backend
python main.py
```

Cela:
1. Lance le serveur FastAPI sur `http://127.0.0.1:8000`
2. Scrape automatiquement au démarrage si la base est vide
3. Relance le scraping toutes les 24h en arrière-plan

### Lancer le scraper continu indépendamment

```bash
cd API_2/backend
python launcher.py --continuous --grid-size 100 --interval 24
```

**Options:**
- `--cycle` - Lance un seul cycle et s'arrête
- `--continuous` - Boucle infinie (24h par défaut)
- `--resume` - Reprendre depuis le dernier point (défaut)
- `--no-resume` - Recommencer du début
- `--grid-size 100` - Taille des cellules en km
- `--interval 24` - Intervalle entre les cycles en heures

### Exemples

```bash
# Lancer un seul cycle (utile pour tester)
python launcher.py --cycle

# Reprendre le scraping depuis où il s'était arrêté
python launcher.py --cycle --resume

# Recommencer du début du grid
python launcher.py --cycle --no-resume

# Boucle continue (24h par défaut)
python launcher.py --continuous

# Boucle rapide (scraper chaque 6h)
python launcher.py --continuous --interval 6

# Grid plus fin (50km x 50km au lieu de 100km)
python launcher.py --continuous --grid-size 50
```

## Configuration

### Limiter le scraping

Dans `launcher.py` ou `main.py`, modifier:
- `grid_size_km` - Taille des cellules (100km par défaut)
- `interval_hours` - Intervalle entre les cycles (24h par défaut)

### Ajouter plus de sources de données

Actuellement utilise:
- **Setlist.fm API** - Source principale (requiert clé API dans `.env`)

Possibilité d'ajouter:
- **Bandsintown** - API des concerts (voir `scraper_bandsintown.py`)
- **Songkick** - Scraping web (voir `scraper_songkick_api.py`)

## Performance

### Estimations

**Avec grid 100km x 100km (~80 cellules):**
- Temps par cellule: ~3-5 secondes (reverse geocoding + scraping + insertion)
- Temps complet par cycle: ~15-20 minutes
- Concerts trouvés par cycle: 500-1000
- Requêtes API par cycle: ~350 (1 géocodage + 1 setlist.fm par cellule)

**Limites API:**
- Setlist.fm: ~5000 requêtes/jour ✅ (on en fait ~350)
- Nominatim (OpenStreetMap): ~1/seconde (on respecte)

## Améliorations futures

1. **Caches intelligents**
   - Mettre en cache les résultats pour éviter les re-scrapes
   - Mettre à jour seulement les anciennes données

2. **Détection de genre améliorée**
   - Intégrer MusicBrainz API pour meilleure classification
   - Utiliser Spotify Web API pour les genres

3. **Base de données des salles**
   - Maintenir une liste des salles de concert principales
   - Coordonnées GPS exactes des lieux

4. **Clustering intelligent**
   - Ajuster la taille du grid selon la densité d'événements
   - Plus fin dans les régions avec beaucoup de concerts
   - Plus large dans les régions avec peu

5. **Filtering avancé**
   - Permettre les recherches par région (Europe de l'Est, Scandinavie, etc.)
   - Filtrer par popularité du groupe

6. **Notifications**
   - Alerter les utilisateurs des nouveaux concerts
   - Suivre les groupes favoris

## Troubleshooting

### Le scraper s'arrête après quelques cellules

Causes possibles:
- Limite API atteinte
- Erreur réseau temporaire
- Fichier `.scraping_state.json` corrompu

Solutions:
- Attendre 1 heure (limite Nominatim), puis relancer avec `--resume`
- Vérifier la connexion internet
- Supprimer `.scraping_state.json` pour recommencer

### Aucun concert trouvé dans une région

Causes possibles:
- La ville trouvée par reverse geocoding n'a pas de concerts
- Setlist.fm n'a pas de données pour cette région

Solutions:
- Essayer avec `--grid-size 50` (grid plus fin)
- Ajouter une source de données supplémentaire

### Concerts en doublon

Le système déduplique automatiquement par:
```
groupe_nom + ville + date
```

Si doublons persisten:
- Vérifier le résultat avec `--no-resume`
- Nettoyer la base: `DELETE FROM concerts;`

## FAQ

**Q: Pourquoi 100km x 100km?**
R: C'est un bon équilibre entre:
- Couverture: ~80 cellules pour toute l'Europe
- Granularité: ~70km de rayon de recherche par cellule
- Performance: ~20 min par cycle

**Q: Peut-on changer la taille du grid?**
R: Oui, mais attention aux conséquences:
- Plus petit (50km) = 2x plus de cellules, 2x plus long
- Plus grand (200km) = moins de cellules, peut manquer de concerts

**Q: Que faire si on ne veut que certaines régions?**
R: Modifier les limites dans `geographic_grid.py`:
```python
EUROPE_BOUNDS = {
    'min_lat': 52.0,  # Scandinavie seulement
    'max_lat': 71.0,
    'min_lon': -10.0,
    'max_lon': 30.0,
}
```

**Q: Peut-on lancer plusieurs scrapers en parallèle?**
R: Non, ils vont entrer en conflit sur `.scraping_state.json`. 
Une meilleure approche serait:
- Diviser le grid entre plusieurs instances
- Modifier `.scraping_state.json` pour supporter plusieurs workers

