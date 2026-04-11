# Système d'Observation Jour 0 - Diagnostics d'Ingestion de Concerts

## 📋 Vue d'Ensemble

Ce système enregistre automatiquement **chaque tentative d'ingestion de concert** avec :
- Source (Setlist.fm, Bandsintown, Songkick, RSS)
- Cause de rejet (hors France, pas de coordonnées, doublon, date passée, etc.)
- Détails complets pour diagnostic

## 🚀 Activation Automatique

Le logging **démarre automatiquement** dès que le scraper fonctionne :

```bash
# Option 1 : Via l'IDE
- Ouvrir le terminal Python
- Exécuter: python -m uvicorn main:app --reload

# Option 2 : Production Fly.io
- Le scraping s'active toutes les 24h automatiquement
- Le logging capture tous les événements
```

## 📊 Consulter les Métriques

### 1️⃣ Dashboard JSON (lisible + machine)

```bash
# Option A : Via l'API locale
curl http://localhost:8000/api/metrics/today

# Option B : Via l'API production (n'oublie pas la clé API)
curl https://metal-finder-api.fly.dev/api/metrics/today \
  -H "x-api-key: YOUR_API_KEY"

# Option C : Directement en fichier
# Les fichiers sont dans: API_2/backend/metrics_data/
# - dashboard_today.json
# - dashboard_YYYY-MM-DD.json
```

### 2️⃣ CSV Brut (pour Excel / Google Sheets)

```bash
# Via API
curl -X POST http://localhost:8000/api/metrics/export/csv

# Puis consulter directement :
# API_2/backend/metrics_data/raw_2025-01-15.csv
```

### 3️⃣ Rapport Console (rapide)

```bash
# Le rapport s'affiche automatiquement après chaque scraping
# Il montre : total, par source, causes de rejet, top cities
```

## 📈 Comprendre les Résultats

### Exemple de Dashboard JSON

```json
{
  "date": "2025-01-15",
  "summary": {
    "total_inserted": 24,
    "total_rejected": 156,
    "total_processed": 180,
    "overall_success_rate_percent": 13.3
  },
  "by_source": {
    "setlistfm": {
      "inserted": 14,
      "rejected": 89,
      "total_attempted": 103,
      "success_rate_percent": 13.6
    },
    "bandsintown": {
      "inserted": 10,
      "rejected": 67,
      "total_attempted": 77,
      "success_rate_percent": 13.0
    }
  },
  "rejection_breakdown": {
    "no_coordinates": {
      "count": 89,
      "description": "Pas de coordonnées trouvées (géocodage échoué)",
      "percent_of_rejections": 57.1
    },
    "outside_france_bounds": {
      "count": 34,
      "description": "Coordonnées en dehors des bornes France",
      "percent_of_rejections": 21.8
    }
  },
  "top_cities": {
    "Paris": 5,
    "Lyon": 3,
    "Toulouse": 2
  }
}
```

### Interprétation Rapide

| Métrique | Bon | Mauvais | Action |
|----------|-----|---------|--------|
| `overall_success_rate` | > 50% | < 20% | 🔴 Augmenter sources |
| `no_coordinates` rejets | < 30% | > 70% | 🔴 Améliorer géocodage |
| `top_cities` | > 20 villes | < 5 villes | 🔴 Élargir couverture |
| `concerts_inserted` | > 100/jour | < 10/jour | 🔴 Augmenter efforts |

## ⚙️ Workflow Quotidien (Jour 0)

### Matin ☀️
```bash
# 1. Vérifier le rapport de la nuit
curl http://localhost:8000/api/metrics/today | python -m json.tool | head -20

# 2. Identifier les goulots d'étranglement
# Chercher: quelle source ? Quelle cause de rejet domine ?
```

### Midi 📝
```bash
# 3. Exporter pour analyse
curl -X POST http://localhost:8000/api/metrics/export/csv
# → Ouvrir raw_YYYY-MM-DD.csv dans Excel
# → Filtrer par rejection_code, source
```

### Soir 🌙
```bash
# 4. Planifier améliorations basées sur données
# Exemple : Si 60% des rejets = "no_coordinates"
# → Ajouter source avec coordonnées built-in (Bandsintown)
```

## 🔍 Exemples d'Analyse

### Cas 1 : Trop de "outside_france_bounds"
```json
"outside_france_bounds": 450,
"percent_of_rejections": 45.2
```
**Action** : Les sources internationales (Songkick global) donnent trop de concerts non-France.
**Solution** : Filtrer géographiquement AVANT insertion, ou changer de source.

### Cas 2 : Trop de "no_coordinates"
```json
"no_coordinates": 520,
"percent_of_rejections": 52.1
```
**Action** : Le géocodage Nominatim n'arrive pas à résoudre les villes.
**Solution** : 
- Utiliser directement des sources avec coordonnées (Bandsintown API)
- Améliorer le parsing des noms de ville
- Ajouter base de coordonnées pré-résolues

### Cas 3 : Une source performante !
```json
"bandsintown": {
  "success_rate_percent": 85.0,  // ← Excellente !
  "inserted": 120
}
```
**Action** : Cette source marche très bien.
**Solution** : Augmenter le nombre d'artistes/requêtes à Bandsintown.

## 🛠️ Fichiers Clés

| Fichier | Rôle |
|---------|------|
| `metrics.py` | Module central de logging et export |
| `AI_2/backend/metrics_data/events.jsonl` | Log brut append-only (une ligne = un événement) |
| `API_2/backend/metrics_data/dashboard_today.json` | Dashboard du jour (agrégé) |
| `API_2/backend/metrics_data/raw_YYYY-MM-DD.csv` | Export brut pour Excel |
| `main.py` (endpoints) | 5 endpoints API pour récupérer/exporter |
| `ai_agent.py` | Logging au moment de l'insertion/rejet |
| `continuous_scraper.py` | Affiche rapport après chaque cycle |

## 📡 Architecture du Logging

```
[Scraper (Setlist.fm, Bandsintown, etc.)]
        ↓
[insert_future_concerts() avec source tracking]
        ↓
[inserer_directement_en_base() avec log_concert_inserted/rejected]
        ↓
[metrics.log_event() → metrics_data/events.jsonl]
        ↓
[generate_daily_metrics() → dashboard JSON]
        ↓
[API endpoints + CSV export]
```

## 🚨 Codes de Rejet

| Code | Signification |
|------|---------------|
| `no_coordinates` | Géocodage a échoué (ville non trouvée) |
| `outside_france_bounds` | Coordonnées en dehors frontières France |
| `date_in_past` | Concert passé (date < maintenant) |
| `duplicate_concert` | Doublon (même groupe + venue + date) |
| `invalid_date` | Date mal formatée ou invalide |
| `no_metal_genre` | Genre non-metal détecté |
| `api_error` | Erreur API de la source distante |
| `network_timeout` | Timeout réseau |
| `rate_limited` | Source rate-limité (trop rapide) |

## 📝 Prochaines Étapes (Jour 1+)

Une fois le diagnostic Jour 0 terminé :
1. Identifier le cause #1 de rejet
2. Implémenter la correction (nouvelle source, meilleur parser, etc.)
3. Re-mesurer après 24h
4. Répéter jusqu'à > 500 concerts/jour

## 🤔 FAQ

**Q: Le logging ralentit-il le scraping ?**
A: Non. Les écrits sont asynchrones et thread-safés via Lock.

**Q: Où sont stockés les fichiers de métrique ?**
A: `API_2/backend/metrics_data/` (local) ou `METRICS_DIR` en production Fly.

**Q: Puis-je réparer les logs existants ?**
A: Oui, modifier `events.jsonl` directement (JSON lines = une ligne par événement).

**Q: Peut-on réinitialiser les métriques ?**
A: Oui, supprimer `metrics_data/events.jsonl` redémarre à zéro.

**Q: Comment tracker les métriques entre redémarrages ?**
A: Les `events.jsonl` et JSON dashboards persistent. Sauvegarde auto en fichier.
