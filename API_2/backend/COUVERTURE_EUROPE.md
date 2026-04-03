# Couverture Géographique Européenne - Documentation

## Problème Initial

Le système de scraping ne couvrait que quelques villes européennes (principalement France, Allemagne de l'Ouest et Royaume-Uni), ce qui causait des recherches infructueuses pour de nombreuses villes comme Prague, Varsovie, Budapest, Vienne, etc.

## Solution Implémentée

### 1. Extension de la liste des villes cibles

Le fichier `ai_agent.py` a été modifié pour inclure **60+ villes européennes** couvrant :

#### Europe de l'Ouest
- **France** : Paris, Lyon, Marseille, Toulouse, Nantes, Strasbourg, Bordeaux, Lille
- **Allemagne** : Berlin, Munich, Hamburg, Frankfurt, Cologne, Stuttgart, Dortmund, Leipzig, Dresden, Hanover, Nuremberg, Bremen
- **Royaume-Uni** : London, Manchester, Birmingham, Glasgow, Bristol, Leeds
- **Benelux** : Amsterdam, Rotterdam, Utrecht, Brussels, Antwerp

#### Europe du Sud
- **Espagne** : Madrid, Barcelona, Valencia, Seville, Bilbao
- **Italie** : Rome, Milan, Turin, Bologna, Florence
- **Portugal** : Lisbon, Porto

#### Europe de l'Est
- **République Tchèque** : Prague
- **Pologne** : Warsaw, Krakow
- **Hongrie** : Budapest
- **Autriche** : Vienna, Salzburg
- **Slovaquie** : Bratislava
- **Roumanie** : Bucharest
- **Bulgarie** : Sofia

#### Europe du Nord (Scandinavie)
- **Suède** : Stockholm, Gothenburg
- **Norvège** : Oslo
- **Danemark** : Copenhagen
- **Finlande** : Helsinki

#### Autres
- **Suisse** : Zurich, Geneva

### 2. Stratégies de scraping multiples

Le système utilise plusieurs sources pour maximiser la couverture :

1. **Setlist.fm API** (source principale)
   - Recherche par ville pour chaque ville cible
   - Recherche par artiste pour les groupes populaires
   - Combine les deux approches pour maximiser les résultats

2. **Bandsintown API**
   - Recherche par artiste
   - Complète les données de Setlist.fm

3. **RSS Feeds** (limité)
   - Quelques salles européennes majeures
   - Difficile à étendre (peu de salles ont des flux RSS publics)

4. **Songkick** (scraping de secours)
   - Utilisé si les autres sources ne donnent pas assez de résultats

### 3. Gestion des doublons

Le système déduplique automatiquement les concerts trouvés par plusieurs sources en utilisant la clé :
```
groupe_nom + ville + date
```

## Comment ça fonctionne maintenant

Quand un utilisateur cherche "Prague" :

1. **Frontend** : Le site géocode "Prague" via OpenStreetMap → obtient les coordonnées GPS
2. **Backend** : L'API recherche dans la base de données les concerts dans un rayon de 50km
3. **Scraping** : Si la base est vide ou périmée, le scraping automatique :
   - Interroge Setlist.fm pour Prague (code pays CZ)
   - Cherche aussi les groupes populaires qui jouent en Europe
   - Trouve tous les concerts à Prague et les enregistre avec leurs coordonnées GPS

## Limitations actuelles

### API Limits
- **Setlist.fm** : Limitée à ~5000 requêtes/jour (devrait suffire)
- **Bandsintown** : Pas de limite stricte mais nécessite des pauses entre requêtes
- **OpenStreetMap** : Géocodage limité, d'où la pause de 1 seconde entre requêtes

### Couverture géographique
- Petites villes : Peuvent avoir moins de concerts car les APIs se concentrent sur les grandes villes
- Festivals : Pas toujours bien détectés (certains sont dans des petits villages)

### Qualité des données
- Genres musicaux : Détection automatique basique (mots-clés)
- Dates : Parfois approximatives si non spécifiées par l'API source
- Coordonnées GPS : Centrées sur la ville, pas l'adresse exacte de la salle

## Maintenance

Pour ajouter de nouvelles villes :

1. Éditer `ai_agent.py` ligne 216
2. Ajouter le tuple `("Nom_Ville", "CODE_PAYS")` à la liste `villes_europe`
3. Utiliser les codes pays ISO 3166-1 alpha-2 (FR, DE, CZ, PL, etc.)

Exemple :
```python
("Zagreb", "HR"),  # Croatie
("Ljubljana", "SI"), # Slovénie
```

## Auto-scraping

Le système effectue un scraping automatique :
- **Au démarrage** si la base de données est vide
- **Toutes les 24h** pour maintenir les données à jour
- Supprime automatiquement les concerts passés

## Tests

Pour tester une ville spécifique :

```python
# Test manuel
from ai_agent import lancer_recherche
lancer_recherche(auto_mode=True)

# Vérifier dans la base
from database import SessionLocal
import models

db = SessionLocal()
concerts = db.query(models.ConcertDB).filter(
    models.ConcertDB.lieu_ville.ilike('%prague%')
).all()
print(f"Concerts à Prague : {len(concerts)}")
```

## Performance

Avec 60+ villes et limite de 20 concerts par ville :
- Temps de scraping complet : ~10-15 minutes
- Concerts potentiels : 1000-1500 concerts
- Après déduplication : ~500-800 concerts uniques en Europe

## Recommandations futures

1. **Ajouter une base de données de salles** : Maintenir une liste des salles de concert principales avec leurs coordonnées GPS exactes
2. **Améliorer la détection de genres** : Utiliser MusicBrainz ou Spotify API pour des genres plus précis
3. **Ajouter des filtres régionaux** : Permettre à l'utilisateur de choisir une région (Europe de l'Est, Scandinavie, etc.)
4. **Cache intelligent** : Éviter de re-scraper les mêmes villes trop souvent
