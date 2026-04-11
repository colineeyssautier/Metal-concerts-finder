# API Métriques Jour 0 - Endpoints Référence

## Base URL

- **Local** : `http://localhost:8000`
- **Production** : `https://metal-finder-api.fly.dev`

## 1️⃣ GET /api/metrics/today

Retourne le dashboard complet du jour en JSON.

**Requête :**
```bash
curl http://localhost:8000/api/metrics/today
```

**Réponse (200 OK) :**
```json
{
  "date": "2026-04-10",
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
    "Paris": 12,
    "Lyon": 8,
    "Marseille": 4
  },
  "quality_metrics": {
    "best_source_by_success_rate": "bandsintown",
    "worst_rejection_code": "no_coordinates",
    "top_city": "Paris"
  }
}
```

---

## 2️⃣ GET /api/metrics/historical

Retourne résumé des 7 derniers jours.

**Requête :**
```bash
curl "http://localhost:8000/api/metrics/historical?days=7"
```

**Paramètre Query :**
- `days` (int, 1-30) : Nombre de jours à retourner. Défaut: 7

**Réponse (200 OK) :**
```json
{
  "last_7_days": {
    "2026-04-10": {
      "total_inserted": 24,
      "total_rejected": 156,
      "total_processed": 180,
      "overall_success_rate_percent": 13.3
    },
    "2026-04-09": {
      "total_inserted": 31,
      "total_rejected": 142,
      "total_processed": 173,
      "overall_success_rate_percent": 17.9
    }
  },
  "trend": "Consulter les dashboards JSON pour détails complets"
}
```

---

## 3️⃣ POST /api/metrics/export/json

Exporte le dashboard JSON d'une date donnée.

**Requête :**
```bash
curl -X POST "http://localhost:8000/api/metrics/export/json" \
  -H "x-api-key: YOUR_API_KEY"

# Avec date spécifique :
curl -X POST "http://localhost:8000/api/metrics/export/json?date=2026-04-09" \
  -H "x-api-key: YOUR_API_KEY"
```

**Paramètres Query :**
- `date` (string, YYYY-MM-DD) : Date cible. Défaut: aujourd'hui
- `x-api-key` (header) : Clé API requise

**Réponse (200 OK) :**
```json
{
  "status": "success",
  "file": "/path/to/backend/metrics_data/dashboard_today.json",
  "message": "Dashboard JSON généré: dashboard_today.json"
}
```

**Erreurs :**
- `500` : Erreur lors de la génération du fichier

---

## 4️⃣ POST /api/metrics/export/csv

Exporte les métriques brutes du jour en CSV.

**Requête :**
```bash
curl -X POST "http://localhost:8000/api/metrics/export/csv" \
  -H "x-api-key: YOUR_API_KEY"

# Avec date spécifique :
curl -X POST "http://localhost:8000/api/metrics/export/csv?date=2026-04-09" \
  -H "x-api-key: YOUR_API_KEY"
```

**Paramètres Query :**
- `date` (string, YYYY-MM-DD) : Date cible. Défaut: aujourd'hui
- `x-api-key` (header) : Clé API requise

**Réponse (200 OK) :**
```json
{
  "status": "success",
  "file": "/path/to/backend/metrics_data/raw_2026-04-10.csv",
  "message": "CSV brut généré: raw_2026-04-10.csv"
}
```

**Format CSV :**
```csv
timestamp,event_type,source,status,concert_group,concert_city,concert_date,rejection_code,rejection_description,details,latitude,longitude
2026-04-10T13:44:25.542134,inserted,setlistfm,success,Metal Band,Paris,2025-02-15,,,,48.856,2.352
2026-04-10T13:45:12.123456,rejected,songkick,failure,Band Name,Berlin,2025-03-01,outside_france_bounds,Coordonnées en dehors des bornes France,,52.52,13.40
```

---

## 5️⃣ GET /api/metrics/dir

Retourne le répertoire de stockage des métriques.

**Requête :**
```bash
curl http://localhost:8000/api/metrics/dir
```

**Réponse (200 OK) :**
```json
{
  "metrics_directory": "/path/to/backend/metrics_data",
  "description": "Tous les fichiers de logs et dashboards y sont stockés"
}
```

---

## ⚠️ Erreurs Communes

### 401 Unauthorized
```json
{
  "detail": "Invalid or missing API key"
}
```
**Cause :** Header `x-api-key` manquant ou invalide (endpoints protégés)
**Solution :** Ajouter `-H "x-api-key: YOUR_KEY"`

### 500 Internal Server Error
```json
{
  "detail": "Erreur export JSON: [message d'erreur]"
}
```
**Cause :** Problème lors de la génération du fichier
**Solution :** Vérifier les logs du serveur

---

## 🔐 Authentification

Certains endpoints requièrent la clé API :

```bash
# Endpoints protégés (nécessitent x-api-key) :
POST /api/metrics/export/json
POST /api/metrics/export/csv
POST /api/scraping/start       # (existant)

# Endpoints publics (pas d'auth) :
GET /api/metrics/today
GET /api/metrics/historical
GET /api/metrics/dir
```

**Où trouver la clé API :**
- Local : Variable `API_KEY` dans [main.py](main.py)
- Production : Variable d'environnement `API_KEY` sur Fly.io

---

## 💾 Fichiers Générés

Tous les fichiers sont stockés dans le répertoire retourné par `/api/metrics/dir` :

| Fichier | Type | Réinitialisation |
|---------|------|------------------|
| `events.jsonl` | Log brut (append-only) | À chaque scraping |
| `dashboard_today.json` | JSON agrégé | À minuit UTC |
| `raw_YYYY-MM-DD.csv` | CSV brut | À minuit UTC |

---

## 📊 Cas d'Usage

### 1. Monitoring en temps réel

```bash
# Vérifier l'état du scraping toutes les heures
watch -n 3600 'curl http://localhost:8000/api/metrics/today | python -m json.tool'
```

### 2. Export pour analyse Excel

```bash
# Générer le CSV
curl -X POST http://localhost:8000/api/metrics/export/csv \
  -H "x-api-key: YOUR_KEY"

# Télécharger et ouvrir dans Excel
open metrics_data/raw_2026-04-10.csv
```

### 3. Alertes automatisées

```bash
# Script bash : Alerte si taux < 20%
curl http://localhost:8000/api/metrics/today \
  | jq '.summary.overall_success_rate_percent' \
  | awk '{if ($1 < 20) print "🔴 ALERTE: Taux réussite " $1 "%"}'
```

### 4. Dashboard personnalisé

```bash
# Récupérer les rejets du jour
curl http://localhost:8000/api/metrics/today \
  | jq '.rejection_breakdown | sort_by(.count) | reverse'
```

---

## 🚀 Intégration Continue

Pour intégrer dans un pipeline CI/CD :

```bash
#!/bin/bash
set -e

# Tirer les métriques
METRICS=$(curl -s http://localhost:8000/api/metrics/today)

# Parser et vérifier
SUCCESS_RATE=$(echo $METRICS | jq '.summary.overall_success_rate_percent')

if (( $(echo "$SUCCESS_RATE < 30" | bc -l) )); then
  echo "❌ FAILURE: Success rate is only ${SUCCESS_RATE}%"
  exit 1
else
  echo "✅ SUCCESS: ${SUCCESS_RATE}% concerts are being inserted"
  exit 0
fi
```

---

## 📞 Support

Pour questions ou bugs :
1. Consulter [DAY0_METRICS_GUIDE.md](DAY0_METRICS_GUIDE.md)
2. Vérifier les logs du serveur (stdout)
3. Confirmer que les fichiers existent dans `metrics_data/`
