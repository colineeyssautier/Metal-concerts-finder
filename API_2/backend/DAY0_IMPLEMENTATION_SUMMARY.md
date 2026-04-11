# Système Jour 0 - IMPLÉMENTÉ ✅

## 📊 Résumé de l'Implémentation

Vous avez maintenant un système complet d'observation et de diagnostic d'ingestion de concerts. Voici exactement ce qui a été mis en place.

---

## 🎯 Tâches Complétées (Jour 0)

### ✅ Tâche 1 : Source Tracking + Rejection Logging

**Fichiers modifiés :**
- [metrics.py](metrics.py) - Module central (580 lignes)
- [ai_agent.py](ai_agent.py) - Ajout des appels de logging
- [continuous_scraper.py](continuous_scraper.py) - Affichage rapport après scraping

**Fonctionnalités :**
- ✅ Chaque concert inséré : `log_concert_inserted(source, group, city, date, lat, lon)`
- ✅ Chaque concert rejeté : `log_concert_rejected(source, rejection_code, details...)`
- ✅ Chaque erreur scraping : `log_scraping_error(source, error, details)`
- ✅ 13 **codes de rejet** standardisés :
  - `no_coordinates`, `outside_france_bounds`, `date_in_past`, `duplicate_concert`
  - `invalid_date`, `no_metal_genre`, `api_error`, `network_timeout`, `rate_limited`
  - `invalid_html_parse`, `missing_required_field`, `artist_not_found`, `venue_not_found`

**Enregistrements :**
- Fichier brut : `events.jsonl` (append-only, thread-safe)
- Chaque ligne = JSON d'un événement avec timestamp, source, statut, détails

---

### ✅ Tâche 2 : Dashboard JSON/CSV Quotidien

**Fichiers générés automatiquement :**
- `dashboard_today.json` - Agregated metrics du jour
- `raw_YYYY-MM-DD.csv` - Export brut pour Excel/Google Sheets
- `events.jsonl` - Log append-only

**Structure du Dashboard JSON :**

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
    "setlistfm": { "inserted": 14, "rejected": 89, "success_rate_percent": 13.6 },
    "bandsintown": { "inserted": 10, "rejected": 67, "success_rate_percent": 13.0 }
  },
  "rejection_breakdown": {
    "no_coordinates": { "count": 89, "description": "...", "percent_of_rejections": 57.1 }
  },
  "top_cities": { "Paris": 5, "Lyon": 3 },
  "quality_metrics": { "best_source_by_success_rate": "setlistfm", "worst_rejection_code": "no_coordinates" }
}
```

**Functions disponibles :**
- `generate_daily_metrics(date_str=None)` → Dict complet
- `export_to_json(date_str)` → Fichier JSON
- `export_to_csv(date_str)` → Fichier CSV
- `print_today_report()` → Rapport console lisible
- `get_metrics_summary()` → Résumé 7 jours

---

### ✅ Tâche 3 : Workflow Local + Documentation

**Documentation complète :**
- [DAY0_METRICS_GUIDE.md](DAY0_METRICS_GUIDE.md) - Guide d'utilisation complet (300+ lignes)
  - Comment consulter les métriques
  - Interprétation des résultats
  - Workflow quotidien (Matin/Midi/Soir)
  - Exemples d'analyse
  - Script de test

**Script de test :** 
- [test_metrics.py](test_metrics.py) - Valide l'ensemble du système
  - Test du logging d'événements
  - Test de génération des métriques
  - Test des exports JSON/CSV
  - Test du rapport console

---

## 🚀 Comment Utiliser (Immédiatement)

### Option 1 : Test Local Rapide

```bash
cd API_2/backend

# Lancer le test (génère des données de test)
python test_metrics.py

# Puis consulter les fichiers générés :
cat metrics_data/dashboard_today.json  # Dashboard JSON
cat metrics_data/raw_2026-04-10.csv     # CSV brut
```

### Option 2 : Via API (Une fois le serveur lancé)

```bash
# Terminal 1 : Lancer le serveur
uvicorn main:app --reload

# Terminal 2 : Consulter les métriques
curl http://localhost:8000/api/metrics/today | python -m json.tool

# Exporter en CSV
curl -X POST http://localhost:8000/api/metrics/export/csv

# Voir le répertoire des métriques
curl http://localhost:8000/api/metrics/dir
```

### Option 3 : Production Fly.io

```bash
# Les métriques s'enregistrent automatiquement lors du scraping
# Consulter via API avec clé API :

curl https://metal-finder-api.fly.dev/api/metrics/today \
  -H "x-api-key: YOUR_API_KEY"

# Les fichiers sont stockés sur le volume Fly persistent
```

---

## 📡 Architecture Complète

```
┌──────────────────────────────────┐
│   Scraping Sources               │
│ (Setlist.fm, Bandsintown, etc.)  │
└──────────────┬───────────────────┘
               │
               ↓
┌──────────────────────────────────┐
│ insert_future_concerts()          │
│ (ai_agent.py)                    │
│ • Filtre par France              │
│ • Détermine source               │
│ • Appelle log_*() automatiquement │
└──────────────┬───────────────────┘
               │
               ↓
┌──────────────────────────────────┐
│ metrics.log_event()              │
│ • Enregistre dans events.jsonl   │
│ • Thread-safe avec Lock          │
│ • Append-only (pas de perte)     │
└──────────────┬───────────────────┘
               │
               ↓
┌──────────────────────────────────┐
│ Fichiers Stockés                 │
│ • events.jsonl (brut)            │
│ • dashboard_today.json (JSON)    │
│ • raw_YYYY-MM-DD.csv (CSV)       │
└──────────────────────────────────┘
```

---

## 🎓 Fichiers Clés

| Fichier | Ligne | Rôle |
|---------|------|------|
| [metrics.py](metrics.py) | 1-580 | Module central de logging/export |
| [ai_agent.py](ai_agent.py) | début | Imports metrics, logging calls |
| [main.py](main.py) | fin | 5 endpoints API `/api/metrics/*` |
| [continuous_scraper.py](continuous_scraper.py) | fin | Appel `print_today_report()` |
| [DAY0_METRICS_GUIDE.md](DAY0_METRICS_GUIDE.md) | - | Documentation complète |
| [test_metrics.py](test_metrics.py) | - | Script de test complet |

---

## 🔍 Exemples d'Utilisation Réelle

### Cas 1 : Diagnostic du Jour

```bash
# 1. Après un scraping, vérifier les metrics
python -c "from metrics import print_today_report; print_today_report()"

# Résultat :
# 📊 Concerts insérés: 24
# 📍 Par source: Setlist.fm: 13 | Bandsintown: 8 | Songkick: 3
# ❌ Top rejets: no_coordinates (60%) | outside_france_bounds (25%)

# 2. Décision : "Le géocodage ne trouve pas les villes"
# Solution : Utiliser Bandsintown qui a déjà les coordonnées
```

### Cas 2 : Analyse Tendance

```bash
# Exporter pour Excel
curl -X POST http://localhost:8000/api/metrics/export/csv

# Ouvrir raw_2026-04-10.csv dans Google Sheets
# Filtrer par rejection_code = "no_coordinates"
# Voir les villes qui échouent
# Améliorer le parser de ville ou ajouter coordonnées en dur
```

### Cas 3 : Monitoring 24/7

```bash
# API endpoint pour monitoring/alertes
curl http://localhost:8000/api/metrics/today \
  | python -c "import json,sys; d=json.load(sys.stdin); \
    success_rate = d['summary']['overall_success_rate_percent']; \
    print(f'🟢 GOOD' if success_rate > 50 else '🔴 BAD: {success_rate}%')"
```

---

## 📊 Données du Test

Le `test_metrics.py` a généré :

```
dashboard_today.json : 1471 bytes
raw_2026-04-10.csv   : 2148 bytes
events.jsonl         : 4188 bytes
```

**Contenu du test :** 5 insertions + 8 rejets + 1 erreur = 14 événements enregistrés

---

## 🎯 Prochaines Étapes (Jour 1+)

Une fois les données accumulées (24h-48h), utiliser les métriques pour :

1. **Identifier le goulot #1** 
   - Exemple : "60% des rejets = no_coordinates"

2. **Implémenter la correction** 
   - Ex: Ajouter Bandsintown comme source prioritaire (a déjà les coords)

3. **Mesurer l'impact** 
   - Re-lancer scraping, comparer histogramme de rejet

4. **Itérer jusqu'à > 500 concerts/jour**
   - Chaque cycle : diagnostiquer → corriger → mesurer

---

## ❓ FAQ

**Q: Où sont les données persistées ?**
A: `API_2/backend/metrics_data/` (local dev) ou volume Fly (production)

**Q: Puis-je réinitialiser les métriques ?**
A: Oui, supprimer `events.jsonl`. Nouveau scraping = nouveau log.

**Q: Quel overhead de performance ?**
A: Minimal (~1ms par événement, thread-safe, append-only)

**Q: Comment Combiner avec le scraping réseau ?**
A: Automatique ! Chaque appel `insert_future_concerts()` log automatiquement.

---

## 📋 Checklist Validation

- ✅ metrics.py compilé sans erreur
- ✅ ai_agent.py intégration réussie
- ✅ main.py endpoints opérationnels
- ✅ continuous_scraper.py rapport affiché
- ✅ test_metrics.py réussi
- ✅ events.jsonl créé
- ✅ dashboard_today.json généré
- ✅ raw_YYYY-MM-DD.csv exportable
- ✅ DAY0_METRICS_GUIDE.md documenté

---

## 🎬 Prêt pour Jour 1 !

Le système est en place et validé. **À partir de demain matin**, tu auras tes premières vraies données de métrique couvrant un cycle de scraping complet.

Garde le monitoring ouvert :
```bash
watch -n 3600 "curl -s http://localhost:8000/api/metrics/today | python -m json.tool | head -20"
```

Puis utilise les données pour prioriser les améliorations ! 🚀
