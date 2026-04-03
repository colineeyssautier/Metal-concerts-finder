# =========================================
# CONFIGURATION BANDSINTOWN API
# =========================================

## Obtenir votre App ID Bandsintown (GRATUIT)

Bandsintown permet 10,000 requêtes gratuites par mois.

### Étapes :

1. **Visitez** : https://www.bandsintown.com/api/requests/new
2. **Remplissez le formulaire** :
   - App Name: Metal Concert Finder
   - Email: votre@email.com
   - Description: Application pour trouver des concerts metal en Europe
3. **Recevez votre App ID par email** (instantané)
4. **Ajoutez-le dans votre fichier `.env`** :
   ```
   BANDSINTOWN_APP_ID=votre_email@example.com
   ```

### Alternative : Utiliser votre email directement

Bandsintown accepte aussi simplement votre email comme app_id :

```env
BANDSINTOWN_APP_ID=votre.email@gmail.com
```

## Avantages de l'intégration Bandsintown

- ✅ **×2 à ×3 plus de résultats** que Setlist.fm seul
- ✅ **SANS hardcoding** : Découverte automatique via Setlist.fm
- ✅ **Gratuit** : 10,000 req/mois
- ✅ **Couverture mondiale** : Toutes les villes automatiquement

## Comment ça fonctionne

1. **Setlist.fm** découvre les artistes metal dans les grandes villes européennes
2. **Bandsintown** enrichit en récupérant TOUS les concerts de chaque artiste découvert
3. **Résultat** : Couverture complète de toutes les villes (y compris Nice, Rennes, etc.)
