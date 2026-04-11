# metrics_data/ - Stockage des Métriques Jour 0

## 📁 Contenu 

Ce répertoire contient les fichiers de log et dashboards du système de diagnostics Jour 0.

### Fichiers

#### `events.jsonl` (Log Brut)
- **Type :** JSON Lines (une ligne = un événement)
- **Contenu :** Chaque tentative d'ingestion de concert
- **Append-only :** Jamais supprimé, toujours en croissance
- **Exemple :**
  ```json
  {"timestamp":"2026-04-10T13:44:25","event_type":"inserted","source":"setlistfm","status":"success","concert_group":"Metal Band","concert_city":"Paris",...}
  {"timestamp":"2026-04-10T13:45:12","event_type":"rejected","source":"songkick","rejection_code":"outside_france_bounds",...}
  ```

#### `dashboard_today.json` (Dashboard Agrégé)
- **Type :** JSON structuré
- **Contenu :** Métriques du jour (total, par source, rejets, top cities)
- **Réinitialisé :** Chaque jour à minuit UTC
- **Exemple :**
  ```json
  {
    "date": "2026-04-10",
    "summary": { "total_inserted": 24, "total_rejected": 156, "overall_success_rate_percent": 13.3 },
    "by_source": { "setlistfm": {...}, "bandsintown": {...} },
    "rejection_breakdown": { "no_coordinates": {...}, "outside_france_bounds": {...} },
    "top_cities": { "Paris": 12, "Lyon": 8 },
    "quality_metrics": { "best_source_by_success_rate": "bandsintown" }
  }
  ```

#### `raw_YYYY-MM-DD.csv` (Export Brut)
- **Type :** CSV (pour Excel/Google Sheets)
- **Contenu :** Chaque ligne = un événement avec colonnes : timestamp, event_type, source, status, concert_group, rejection_code, etc.
- **Réinitialisé :** Chaque jour à minuit UTC
- **Colonnes :**
  ```
  timestamp | event_type | source | status | concert_group | concert_city | concert_date | rejection_code | rejection_description | latitude | longitude
  ```

---

## 🔄 Cycle de Vie

### Par Jour

```
Matin (UTC 00:00)
  ↓
  → Anciens dashboard_*.json archivés (optionnel)
  → Nouveaux raw_YYYY-MM-DD.csv, dashboard_today.json créés (vides)
  ↓
Tout au long du jour
  ↓
  → events.jsonl continue à être alimenté (append)
  → dashboard_today.json mis à jour toutes les ~heures
  ↓
Soir (avant minuit)
  ↓
  → Dernière version de dashboard_today.json = données du jour complet
  ↓
  Minuit UTC
  ↓
  → Recommencer pour le jour suivant
```

---

## 💾 Stockage

### Local (Développement)
```
API_2/backend/metrics_data/
├── events.jsonl              (persistent sur disque)
├── dashboard_today.json      (généré/mis à jour)
└── raw_2026-04-10.csv        (généré/mis à jour)
```

**Survivor redémarrages :** OUI (fichiers disque)

### Production (Fly.io)
```
Volume persistent /data/metrics_data/
├── events.jsonl              (persistent entre redéploiements)
├── dashboard_today.json      (généré/mis à jour)
└── raw_YYYY-MM-DD.csv        (généré/mis à jour)
```

**Survivor redéploiements :** OUI (volume Fly)

---

## 🧮 Taille et Rétention

### Estimation Taille

**Par jour :**
- 1000 concerts tentés par jour
- ~200 bytes/événement en JSON
- **~200 KB/jour** dans `events.jsonl`

**Après 1 an :**
- ~73 MB `events.jsonl` (~ 40 MB compressé)
- ~100 dashboards JSON (~5 MB total)
- ~100 CSV (~10 MB total)

### Recommandations

- **Backup :** Copier `events.jsonl` tous les mois
- **Archive :** Garder `raw_*.csv` pendant 3-6 mois pour analyse
- **Compression :** `events.jsonl.gz` après 30 jours

```bash
# Archive mois dernier
gzip events.jsonl.backup
# Continuer avec nouveau events.jsonl
```

---

## 🔍 Outils de Consultation

### 1. CLI Local (aucune dépendance)
```bash
python ../metrics_cli.py              # Rapport du jour
python ../metrics_cli.py --json       # Dashboard JSON brut
python ../metrics_cli.py --csv        # Export CSV
python ../metrics_cli.py --tail 20    # 20 derniers événements
python ../metrics_cli.py --stats      # Statistiques globales
```

### 2. API REST (serveur requis)
```bash
curl http://localhost:8000/api/metrics/today
curl http://localhost:8000/api/metrics/dir
```

### 3. Fichiers Directs
```bash
cat dashboard_today.json          | python -m json.tool   # Pretty-print JSON
head -20 raw_2026-04-10.csv       # Aperçu CSV
tail -10 events.jsonl             # 10 dernières lignes
```

### 4. Google Sheets / Excel
```bash
# Exporter CSV
python ../metrics_cli.py --csv

# Ouvrir raw_2026-04-10.csv dans Google Sheets
# → Filtrer par source, rejection_code
# → Créer graphiques
# → Analyser tendances
```

---

## 🧹 Nettoyage et Maintenance

### Réinitialiser Complètement
```bash
# ⚠️  Supprimera TOUS les logs historiques
rm events.jsonl dashboard_*.json raw_*.csv

# Prochain scraping créera de nouveaux fichiers
```

### Archiver et Redémarrer
```bash
# Archiver données actuelles
zip archive_2026Q1.zip events.jsonl dashboard_*.json raw_*.csv

# Effacer fichiers actuels
rm events.jsonl dashboard_*.json raw_*.csv

# Prochain scraping démarre de zéro
```

### Vérifier l'Intégrité
```bash
# Valider JSON
python -m json.tool dashboard_today.json > /dev/null && echo "✅ OK"

# Compter lignes events.jsonl
wc -l events.jsonl

# Vérifier CSV
head -1 raw_*.csv | csslint
```

---

## 📊 Exemples d'Utilisation

### Consulter le Rapport du Jour
```bash
cat dashboard_today.json | python -c "
import json, sys
data = json.load(sys.stdin)
print(f'Insérés: {data[\"summary\"][\"total_inserted\"]}')
print(f'Rejetés: {data[\"summary\"][\"total_rejected\"]}')
print(f'Taux: {data[\"summary\"][\"overall_success_rate_percent\"]:.1f}%')
"
```

### Trouver la Cause #1 de Rejet
```bash
python ../metrics_cli.py --json | python -c "
import json, sys
data = json.load(sys.stdin)
rejets = sorted(data['rejection_breakdown'].items(), 
                key=lambda x: x[1]['count'], reverse=True)
for code, info in rejets[:3]:
    print(f'{code}: {info[\"count\"]} ({info[\"percent_of_rejections\"]:.1f}%)')
"
```

### Comparer Performances des Sources
```bash
python ../metrics_cli.py --json | python -c "
import json, sys
data = json.load(sys.stdin)
for source, stats in data['by_source'].items():
    print(f'{source:12} | Taux: {stats[\"success_rate_percent\"]:5.1f}% | {stats[\"inserted\"]:3} insérés')
"
```

---

## 🚨 Troubleshooting

### "events.jsonl is empty or not found"
→ Aucun scraping n'a encore été exécuté
→ Lancer `python ../test_metrics.py` pour data de test

### "dashboard_today.json is outdated"
→ Pas mis à jour automatiquement, relancer génération :
```bash
python ../metrics_cli.py --json > dashboard_today.json
```

### "CSV ne s'ouvre pas dans Excel"
→ Problème d'encoding UTF-8
→ Solution : Ouvrir via "Data" → "From Text/CSV" en spécifiant UTF-8

### "Fichiers corrompu"
→ Supprimer le fichier en question
→ Prochain cycle de scraping le régénère

---

## 📈 Monitoring

### Vérifier que les logs s'accumulent
```bash
# Nombre de lignes chaque heure
watch -n 3600 "wc -l events.jsonl"

# Ou via script
for i in {1..24}; do 
  sleep 3600
  wc -l events.jsonl
done
```

### Analyser Tendance (7 jours)
```bash
python ../metrics_cli.py --last-7

# Ou manuellement avec tous les JSON
for f in dashboard_*.json; do
  date=$(echo $f | grep -o '[0-9]\{4\}-[0-9]\{2\}-[0-9]\{2\}')
  rate=$(cat $f | jq '.summary.overall_success_rate_percent')
  echo "$date: $rate%"
done
```

---

## 📚 Ressources

- **Guide complet :** ../DAY0_METRICS_GUIDE.md
- **CLI Help :** `python ../metrics_cli.py --help`
- **API Docs :** ../API_METRICS_REFERENCE.md

---

**Dernier mise à jour :** 2026-04-10
**Version système :** Jour 0 (Diagnostics)
