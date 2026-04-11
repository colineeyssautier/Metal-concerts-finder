# 🚀 Démarrage Rapide - Système Jour 0

## ⚡ En 30 Secondes

Tu as maintenant un système complet de **diagnostic d'ingestion de concerts** qui enregistre automatiquement chaque tentative d'insertion/rejet.

### 3 façons de consulter les métriques :

```bash
# 1. Via CLI (aucune dépendance, pas de serveur)
python metrics_cli.py                     # Rapport du jour
python metrics_cli.py --stats             # Statistiques
python metrics_cli.py --last-7            # Tendance 7 jours

# 2. Via API (après démarrage du serveur)
uvicorn main:app --reload
curl http://localhost:8000/api/metrics/today

# 3. Fichiers directs
cat metrics_data/dashboard_today.json
cat metrics_data/raw_2026-04-10.csv
```

---

## 📋 Fichiers Clés

| Fichier | Purpose |
|---------|---------|
| [metrics.py](metrics.py) | **Cœur du système** - logging, génération, export |
| [metrics_cli.py](metrics_cli.py) | **CLI rapide** - consulter sans API |
| [DAY0_IMPLEMENTATION_SUMMARY.md](DAY0_IMPLEMENTATION_SUMMARY.md) | Résumé technique complet |
| [DAY0_METRICS_GUIDE.md](DAY0_METRICS_GUIDE.md) | Guide complet d'utilisation |
| [API_METRICS_REFERENCE.md](API_METRICS_REFERENCE.md) | Référence API endpoints |
| [test_metrics.py](test_metrics.py) | Script de validation (tests incluent données de test) |

---

## 🎯 Workflow Quotidien

### ☀️ Matin : Voir le rapport de la nuit

```bash
python metrics_cli.py
# Affiche résumé + causes de rejet principales
```

### 📊 Midi : Identifier le goulot #1

```bash
python metrics_cli.py --json > report.json

# Ouvrir report.json
# Chercher : quelle source fournit le moins ? Quelle cause rejette le plus ?
# Exemple : Si 60% = "no_coordinates" → améliorer géocodage
```

### 📈 Soir : Exporter pour analyse Excel

```bash
python metrics_cli.py --export-both
# Génère dashboard_today.json et raw_2026-04-10.csv
# Ouvrir CSV dans Google Sheets → filtrer, analyser, planifier
```

---

## 🔍 Comprendre les Résultats

### Dashboard JSON (Structure)

```json
{
  "summary": {
    "total_inserted": 24,        // Concerts ajoutés
    "total_rejected": 156,       // Concerts rejetés
    "overall_success_rate_percent": 13.3  // Taux de réussite
  },
  "by_source": {
    "setlistfm": {
      "success_rate_percent": 10.5  // Source la plus rapide
    }
  },
  "rejection_breakdown": {
    "no_coordinates": {
      "count": 89,
      "percent_of_rejections": 57.1  // 57% des rejets = pas de coords
    }
  },
  "top_cities": { "Paris": 12, "Lyon": 8 }  // Les villes qui marchent
}
```

### Exemples d'Action

**Situation 1 : 60% des rejets = "no_coordinates"**
```
→ Problème : Géocodage échoue
→ Action : 
  • Ajouter Bandsintown (a déjà coords)
  • Améliorer parser de villes
→ Mesurer après 24h
```

**Situation 2 : Taux global = 5%**
```
→ Problème : Très peu de concerts insérés
→ Action :
  • Augmenter nombre de requêtes/source
  • Ajouter nouvelle source (API/scraper)
  • Relâcher filtres géographiques temporairement
→ Mesurer après 24h
```

**Situation 3 : Bandsintown = 80%+ taux de réussite**
```
→ Excellent ! Cette source marche
→ Action :
  • Priorité aux nouvelles requêtes Bandsintown
  • Augmenter nombre d'artistes monitorés
  • Importer liste d'artistes plus complète
```

---

## 🚀 Activation du Logging

**Automatique !** Le logging démarre dès que tu exécutes :

```bash
# Option 1 : Scraping local
python -m uvicorn main:app --reload
# → Lancer /api/scraping/start via curl ou UI

# Option 2 : Scraping de test
python test_metrics.py
# → Génère des données de test

# Option 3 : Production Fly.io
# → Scraping auto s'active toutes les 24h
# → Données enregistrées dans volume persistent
```

**Les données s'accumulent automatiquement dans :**
- `metrics_data/events.jsonl` (log brut)
- `metrics_data/dashboard_*.json` (dashboards agrégés)

---

## 📡 API Endpoints (Optionnel)

Si tu veux intégrer avec d'autres outils (webhooks, dashboards, etc.) :

```bash
# Démarrer le serveur
uvicorn main:app --reload

# Puis :
curl http://localhost:8000/api/metrics/today
curl -X POST http://localhost:8000/api/metrics/export/csv -H "x-api-key: changeme"
curl http://localhost:8000/api/metrics/historical?days=7
```

Voir [API_METRICS_REFERENCE.md](API_METRICS_REFERENCE.md) pour tous les endpoints.

---

## 🧪 Test Rapide

```bash
# Valider que tout fonctionne
python test_metrics.py

# Résultat : OK si tu vois
# ✅ TOUS LES TESTS RÉUSSIS !
```

---

## 🎯 Prochaines Étapes (Jour 1+)

Une fois que tu as **24-48h de données** :

1. **Analyser les tendances**
   ```bash
   python metrics_cli.py --last-7
   # Voir si le taux augmente ou stagne
   ```

2. **Identifier le goulot**
   ```bash
   python metrics_cli.py --json | grep -A5 rejection_breakdown
   # Quelle cause rejette le plus ?
   ```

3. **Implémenter la correction**
   - Si "no_coordinates" → ajouter Bandsintown
   - Si "outside_france_bounds" → filtrer plus tôt
   - Si "date_in_past" → exclure anciennes dates avant traitement

4. **Mesurer l'impact**
   ```bash
   python metrics_cli.py --stats
   # Voir si le taux s'améliore
   ```

5. **Itérer jusqu'à > 500 concerts/jour**

---

## 💾 Où Sont Les Données ?

```
API_2/backend/metrics_data/
├── events.jsonl                    # Log brut (tous les événements)
├── dashboard_today.json            # Dashboard d'aujourd'hui (agrégé)
└── raw_2026-04-10.csv              # CSV brut pour Excel
```

### Persistance

- **Local** : Fichiers disque (survive redémarrages)
- **Production (Fly)** : Volume persistent (ne disparaît pas au redéployment)

### Sauvegarde

Recommandation : Backuper les fichiers JSON/CSV tous les jours
```bash
cp metrics_data/*.json backup/
cp metrics_data/*.csv backup/
```

---

## ❓ FAQ Rapide

**Q: C'est quoi ce "Jour 0" ?**
A: C'est la phase d'observation/diagnostic avant d'attaquer les "Jours 1-6" d'expansion de données.

**Q: Ça ralentit le scraping ?**
A: Non, < 1ms par événement, thread-safe, logs asynchrones.

**Q: Puis-je réinitialiser ?**
A: Oui, supprimer `events.jsonl` et redémarrer. Nouveau log = compte à zéro.

**Q: Comment c'est intégré au scraper ?**
A: Automatiquement ! Chaque `insert_future_concerts()` appelle `log_concert_inserted/rejected()`.

**Q: Et la production Fly.io ?**
A: Même concept, fichiers dans le volume persistent, API endpoints disponibles.

---

## 🎬 Commences Maintenant !

```bash
# Step 1 : Voir les données actuelles
python metrics_cli.py

# Step 2 : Lancer le test complet
python test_metrics.py

# Step 3 : (Optional) Analyser les données via API
uvicorn main:app --reload
# Browser : http://localhost:8000/docs

# Step 4 : (Optional) Exporter pour tableur
python metrics_cli.py --export-both
# Ouvrir CSV dans Google Sheets
```

**C'est tout ! Le système est prêt.**

---

## 📚 Ressources Complètes

- **Implémentation** : [DAY0_IMPLEMENTATION_SUMMARY.md](DAY0_IMPLEMENTATION_SUMMARY.md)
- **Guide Complet** : [DAY0_METRICS_GUIDE.md](DAY0_METRICS_GUIDE.md)
- **API Ref** : [API_METRICS_REFERENCE.md](API_METRICS_REFERENCE.md)
- **Code Source** : [metrics.py](metrics.py) (580 lignes bien documentées)

---

## 🚨 Troubleshooting

### "ModuleNotFoundError: No module named 'metrics'"
→ S'assurer d'exécuter depuis `API_2/backend/`

### "events.jsonl is empty"
→ Normal si pas encore de scraping. Lancer `python test_metrics.py` pour générer des données.

### "Cannot export CSV - permission denied"
→ Vérifier que `metrics_data/` est créé et accessible en écriture

### API non disponible
→ Lancer `uvicorn main:app --reload` d'abord dans un terminal séparé

---

**Besoin d'aide ? Lire [DAY0_METRICS_GUIDE.md](DAY0_METRICS_GUIDE.md) pour détails complets.**

Bon scrap ! 🎸
