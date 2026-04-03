# Configuration Songkick API

## Obtenir votre clé API Songkick (GRATUIT)

Songkick offre **5,000 requêtes gratuites par jour** - largement suffisant pour votre application.

### Étapes :

1. **Visitez** : https://www.songkick.com/api_key_requests/new

2. **Remplissez le formulaire** :
   - Name: Metal Concert Finder
   - Email: votre@email.com
   - Website: http://localhost (ou votre site)
   - Description: Application pour trouver des concerts metal en Europe

3. **Recevez votre clé API par email** (généralement sous 24h, souvent instantané)

4. **Ajoutez-la dans votre fichier `.env`** :
   ```env
   SONGKICK_API_KEY=votre_cle_api_ici
   ```

## Avantages de l'intégration Songkick

- ✅ **Découverte automatique** : Pas de hardcoding nécessaire
- ✅ **Grande base de données** : Des millions de concerts
- ✅ **Couverture mondiale** : Toutes les villes européennes
- ✅ **Détection metal automatique** : Réutilise votre système existant
- ✅ **Gratuit** : 5,000 requêtes/jour (suffisant pour scraper 200+ villes)

## Comment ça fonctionne

1. **Recherche par ville** : Songkick trouve tous les concerts dans une zone géographique
2. **Détection automatique** : Votre fonction `detecter_genre_metal()` filtre les concerts metal
3. **Enrichissement** : Les concerts découverts s'ajoutent à ceux de Setlist.fm
4. **Résultat** : ×1.5 à ×2 plus de concerts trouvés automatiquement

## Impact Attendu

**Sans Songkick :**
- Setlist.fm seul : ~400-500 concerts

**Avec Songkick :**
- Setlist.fm + Songkick : **~600-1000 concerts**
- Meilleure couverture des petites salles
- Plus de concerts pour les villes moyennes (Nice, Rennes, etc.)

## Limites API

- 5,000 requêtes/jour
- ~200 requêtes/heure recommandées
- Avec 85 villes × 2 pages = 170 requêtes (bien en dessous de la limite)

## Test

Une fois la clé ajoutée, testez avec :

```bash
cd API_2/backend
python scraper_songkick_api.py
```

Vous devriez voir des concerts metal découverts automatiquement !
