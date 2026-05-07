"""
Système centralisé de métriques pour diagnostiquer les goulots d'étranglement d'ingestion de concerts.

Enregistre :
- Chaque source (Setlist.fm, Bandsintown, Songkick, RSS)
- Chaque raison de rejet (hors France, pas de coordonnées, passé, doublon, etc.)
- Totaux par source et par jour
- Dashboards JSON/CSV pour analyse rapide

Utilisé par ai_agent.py et les scrapers pour logger automatiquement.
"""

import json
import os
import csv
import sqlite3
import shutil
import tempfile
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional
from collections import defaultdict
from threading import Lock

# ============================================================================
# CHEMINS ET CONFIGURATION
# ============================================================================

METRICS_DIR = Path(__file__).parent / "metrics_data"
METRICS_DIR.mkdir(exist_ok=True)

# Fichier de log brut (append-only) - enregistre chaque événement
METRICS_LOG_FILE = METRICS_DIR / "events.jsonl"

# Index des totaux (réinitialisé chaque jour à minuit)
DAILY_TOTALS_FILE = METRICS_DIR / "daily_totals.json"

# Lock pour éviter les races conditions en concurrence
metrics_lock = Lock()

# ============================================================================
# ÉNUMÉRATION DES CAUSES DE REJET (rejet_code)
# ============================================================================

REJECTION_CODES = {
    "outside_france_bounds": "Coordonnées en dehors des bornes France",
    "no_coordinates": "Pas de coordonnées trouvées (géocodage échoué)",
    "date_in_past": "Concert passé (date < maintenant)",
    "duplicate_concert": "Doublon détecté (même groupe + venue + date)",
    "no_metal_genre": "Genre musical non-metal détecté",
    "invalid_date": "Date invalide ou mal formatée",
    "missing_required_field": "Champ requis manquant (groupe, date, lieu)",
    "artist_not_found": "Artiste non trouvé dans la source",
    "venue_not_found": "Venue non trouvée dans la source",
    "api_error": "Erreur API de la source distante",
    "network_timeout": "Timeout réseau",
    "rate_limited": "Source rate-limited (trop de requêtes)",
    "invalid_html_parse": "Erreur parsing HTML (web scraper)",
    "other": "Autre (voir détails dans 'details')",
}

# ============================================================================
# ENREGISTREMENT D'ÉVÉNEMENT
# ============================================================================

def log_event(
    event_type: str,
    source: str,
    status: str,
    concert_group: Optional[str] = None,
    concert_city: Optional[str] = None,
    concert_date: Optional[str] = None,
    rejection_code: Optional[str] = None,
    details: Optional[str] = None,
    latitude: Optional[float] = None,
    longitude: Optional[float] = None,
    pipeline_stage: Optional[str] = None,
    parser_type: Optional[str] = None,
    rule_name: Optional[str] = None,
    raw_text_excerpt: Optional[str] = None,
    source_url: Optional[str] = None,
    run_id: Optional[str] = None,
):
    """
    Enregistre un événement dans le log brut.

    Args:
        event_type: "scraped", "inserted", "rejected", "error", "skipped"
        source: "setlistfm", "bandsintown", "songkick", "rss", etc.
        status: "success", "failure", "skipped"
        concert_group: Nom du groupe/artiste
        concert_city: Ville du concert
        concert_date: Date du concert (ISO format ou texte)
        rejection_code: Code de rejet (voir REJECTION_CODES)
        details: Détails supplémentaires (message d'erreur, raison manuelle)
        latitude: Latitude du concert (si trouvée)
        longitude: Longitude du concert (si trouvée)
    """
    timestamp = datetime.now().isoformat()

    event = {
        "timestamp": timestamp,
        "event_type": event_type,
        "source": source,
        "status": status,
        "concert_group": concert_group,
        "concert_city": concert_city,
        "concert_date": concert_date,
        "rejection_code": rejection_code,
        "details": details,
        "latitude": latitude,
        "longitude": longitude,
        "pipeline_stage": pipeline_stage,
        "parser_type": parser_type,
        "rule_name": rule_name,
        "raw_text_excerpt": raw_text_excerpt,
        "source_url": source_url,
        "run_id": run_id,
    }

    with metrics_lock:
        try:
            with open(METRICS_LOG_FILE, "a", encoding="utf-8") as f:
                f.write(json.dumps(event, ensure_ascii=False) + "\n")
        except Exception as e:
            print(f"❌ [METRICS] Erreur écriture log : {e}")


def log_concert_inserted(
    source: str,
    concert_group: str,
    concert_city: str,
    concert_date: str,
    latitude: float,
    longitude: float,
    **extra_fields,
):
    """Enregistre un concert inséré avec succès."""
    log_event(
        event_type="inserted",
        source=source,
        status="success",
        concert_group=concert_group,
        concert_city=concert_city,
        concert_date=concert_date,
        latitude=latitude,
        longitude=longitude,
        **extra_fields,
    )


def log_concert_rejected(
    source: str,
    rejection_code: str,
    concert_group: Optional[str] = None,
    concert_city: Optional[str] = None,
    concert_date: Optional[str] = None,
    details: Optional[str] = None,
    latitude: Optional[float] = None,
    longitude: Optional[float] = None,
    **extra_fields,
):
    """Enregistre un concert rejeté."""
    if rejection_code not in REJECTION_CODES:
        details = f"Code inconnu: {rejection_code}. {details or ''}"
        rejection_code = "other"

    log_event(
        event_type="rejected",
        source=source,
        status="failure",
        concert_group=concert_group,
        concert_city=concert_city,
        concert_date=concert_date,
        rejection_code=rejection_code,
        details=details,
        latitude=latitude,
        longitude=longitude,
        **extra_fields,
    )


def log_concert_skipped(source: str, details: str, **extra_fields):
    """Enregistre un concert skippé (trouvé mais non traité)."""
    log_event(
        event_type="skipped",
        source=source,
        status="skipped",
        details=details,
        **extra_fields,
    )


def log_scraping_error(source: str, error: str, details: Optional[str] = None, **extra_fields):
    """Enregistre une erreur de scraping."""
    log_event(
        event_type="error",
        source=source,
        status="failure",
        rejection_code="api_error",
        details=f"{error}. {details or ''}",
        **extra_fields,
    )


def _iter_subgenres(value):
    if isinstance(value, list):
        for item in value:
            if item:
                yield str(item).strip().lower()
    elif value:
        yield str(value).strip().lower()


def _parse_db_datetime(value):
    if isinstance(value, datetime):
        return value
    if not value:
        return None

    text = str(value).strip().replace("Z", "+00:00")
    try:
        dt = datetime.fromisoformat(text)
        if dt.tzinfo is not None:
            dt = dt.replace(tzinfo=None)
        return dt
    except ValueError:
        return None


def _normalize_subgenre_cell(value):
    if isinstance(value, list):
        return value
    if value is None:
        return []

    text = str(value).strip()
    if not text:
        return []

    try:
        parsed = json.loads(text)
        if isinstance(parsed, list):
            return parsed
        return [parsed]
    except Exception:
        return [text]


def generate_database_snapshot() -> Dict:
    """Retourne une photo de la base actuelle pour les concerts futurs."""
    from database import DB_PATH

    now = datetime.now()
    by_city = defaultdict(int)
    by_source = defaultdict(int)
    by_subgenre = defaultdict(int)
    future_total = 0

    def load_rows(candidate_db_path):
        connection = sqlite3.connect(candidate_db_path)
        try:
            cursor = connection.cursor()
            cursor.execute("PRAGMA table_info(concerts)")
            columns = {row[1] for row in cursor.fetchall()}
            has_source = "source" in columns

            if has_source:
                cursor.execute("SELECT lieu_ville, subgenre, date_concert, source FROM concerts")
            else:
                cursor.execute("SELECT lieu_ville, subgenre, date_concert FROM concerts")

            return has_source, cursor.fetchall()
        finally:
            connection.close()

    db_candidates = [DB_PATH]
    temp_dir = None
    db_path = Path(DB_PATH)
    wal_path = Path(f"{DB_PATH}-wal")
    shm_path = Path(f"{DB_PATH}-shm")

    if db_path.exists():
        try:
            temp_dir = Path(tempfile.mkdtemp(prefix="metal_metrics_"))
            temp_db_path = temp_dir / db_path.name
            shutil.copy2(db_path, temp_db_path)
            if wal_path.exists():
                shutil.copy2(wal_path, temp_dir / wal_path.name)
            if shm_path.exists():
                shutil.copy2(shm_path, temp_dir / shm_path.name)
            db_candidates.append(str(temp_db_path))
        except Exception:
            temp_dir = None

    last_error = None
    rows = []
    has_source = False
    for candidate in db_candidates:
        try:
            has_source, rows = load_rows(candidate)
            last_error = None
            break
        except sqlite3.OperationalError as exc:
            last_error = exc

    if last_error is not None:
        raise last_error

    for row in rows:
        if has_source:
            city, subgenre_value, date_value, source_value = row
        else:
            city, subgenre_value, date_value = row
            source_value = "unknown"

        parsed_date = _parse_db_datetime(date_value)
        if parsed_date is None or parsed_date < now:
            continue

        future_total += 1
        normalized_city = (city or "unknown").strip()
        normalized_source = (source_value or "unknown").strip().lower()
        by_city[normalized_city] += 1
        by_source[normalized_source] += 1

        for subgenre in _iter_subgenres(_normalize_subgenre_cell(subgenre_value)):
            by_subgenre[subgenre] += 1

    top_cities = dict(sorted(by_city.items(), key=lambda x: x[1], reverse=True)[:20])

    return {
        "generated_at": now.isoformat(),
        "future_concerts_total": future_total,
        "by_source": dict(sorted(by_source.items(), key=lambda x: x[1], reverse=True)),
        "by_subgenre": dict(sorted(by_subgenre.items(), key=lambda x: x[1], reverse=True)),
        "top_20_cities": top_cities,
    }


def generate_day0_audit(date_str: Optional[str] = None) -> Dict:
    """Assemble les métriques d'ingestion du jour et la photo de la base actuelle."""
    ingestion = generate_daily_metrics(date_str)
    database_snapshot = generate_database_snapshot()

    summary = ingestion.get("summary", {})
    total_processed = summary.get("total_processed", 0) or 0
    total_inserted = summary.get("total_inserted", 0) or 0

    return {
        "date": ingestion.get("date") or datetime.now().strftime("%Y-%m-%d"),
        "generated_at": datetime.now().isoformat(),
        "ingestion": ingestion,
        "database_snapshot": database_snapshot,
        "quality_overview": {
            "insert_ratio_percent": round((total_inserted / total_processed) * 100, 1) if total_processed else 0,
            "future_concerts_total": database_snapshot.get("future_concerts_total", 0),
            "top_city": next(iter(database_snapshot.get("top_20_cities", {}).keys()), "N/A"),
        },
    }

# ============================================================================
# GÉNÉRATION DE DASHBOARD
# ============================================================================

def generate_daily_metrics(date_str: Optional[str] = None) -> Dict:
    """
    Génère un dashboard pour une date donnée ou aujourd'hui.

    Args:
        date_str: "YYYY-MM-DD" ou None pour aujourd'hui

    Returns:
        Dict contenant les totaux, top cities, concerts par source, rejets par cause
    """
    if date_str is None:
        date_str = datetime.now().strftime("%Y-%m-%d")

    target_date = datetime.fromisoformat(date_str)
    start_of_day = datetime(target_date.year, target_date.month, target_date.day)
    end_of_day = start_of_day + timedelta(days=1)

    inserted = defaultdict(int)  # inserted[source] = count
    rejected_by_code = defaultdict(int)  # rejected_by_code["outside_france_bounds"] = count
    rejected_by_source = defaultdict(int)  # rejected_by_source[source] = count
    cities = defaultdict(int)  # cities["Paris"] = 5
    sources_total = defaultdict(int)  # sources_total["bandsintown"] = 20
    errors = defaultdict(int)  # errors[source] = count

    # Lire le log brut
    if not METRICS_LOG_FILE.exists():
        return {
            "date": date_str,
            "summary": {
                "total_inserted": 0,
                "total_rejected": 0,
                "total_processed": 0,
            },
            "by_source": {},
            "rejection_breakdown": {},
            "top_cities": {},
            "quality_metrics": {},
        }

    with metrics_lock:
        try:
            with open(METRICS_LOG_FILE, "r", encoding="utf-8") as f:
                for line in f:
                    if not line.strip():
                        continue
                    try:
                        event = json.loads(line)
                    except json.JSONDecodeError:
                        continue

                    # Filtrer par date
                    ts = datetime.fromisoformat(event["timestamp"])
                    if not (start_of_day <= ts < end_of_day):
                        continue

                    source = event.get("source", "unknown")
                    event_type = event.get("event_type", "")
                    status = event.get("status", "")
                    rejection_code = event.get("rejection_code")
                    concert_city = event.get("concert_city")

                    sources_total[source] += 1

                    if event_type == "inserted" and status == "success":
                        inserted[source] += 1
                        if concert_city:
                            cities[concert_city] += 1

                    elif event_type == "rejected":
                        rejected_by_source[source] += 1
                        if rejection_code:
                            rejected_by_code[rejection_code] += 1

                    elif event_type == "error":
                        errors[source] += 1

        except Exception as e:
            print(f"❌ [METRICS] Erreur lecture log pour dashboard : {e}")
            return {}

    # Construire le résultat
    total_inserted = sum(inserted.values())
    total_rejected = sum(rejected_by_source.values())
    total_processed = total_inserted + total_rejected

    # Top 20 cities
    top_cities = dict(sorted(cities.items(), key=lambda x: x[1], reverse=True)[:20])

    # Breakdown by source
    by_source = {}
    for source in set(list(inserted.keys()) + list(rejected_by_source.keys())):
        ins = inserted.get(source, 0)
        rej = rejected_by_source.get(source, 0)
        total = sources_total.get(source, 0)
        success_rate = (ins / total * 100) if total > 0 else 0
        by_source[source] = {
            "inserted": ins,
            "rejected": rej,
            "total_attempted": total,
            "success_rate_percent": round(success_rate, 1),
        }

    # Rejection codes human-readable
    rejection_breakdown = {}
    for code, count in sorted(rejected_by_code.items(), key=lambda x: x[1], reverse=True):
        rejection_breakdown[code] = {
            "count": count,
            "description": REJECTION_CODES.get(code, "Unknown"),
            "percent_of_rejections": round(count / total_rejected * 100, 1) if total_rejected > 0 else 0,
        }

    # Quality metrics
    overall_success_rate = (
        total_inserted / total_processed * 100 if total_processed > 0 else 0
    )

    return {
        "date": date_str,
        "summary": {
            "total_inserted": total_inserted,
            "total_rejected": total_rejected,
            "total_processed": total_processed,
            "overall_success_rate_percent": round(overall_success_rate, 1),
        },
        "by_source": by_source,
        "rejection_breakdown": rejection_breakdown,
        "top_cities": top_cities,
        "quality_metrics": {
            "best_source_by_success_rate": max(
                by_source.items(), key=lambda x: x[1]["success_rate_percent"], default=("N/A", {})
            )[0] if by_source else "N/A",
            "worst_rejection_code": max(
                rejection_breakdown.items(), key=lambda x: x[1]["count"], default=("N/A", {})
            )[0] if rejection_breakdown else "N/A",
            "top_city": list(top_cities.keys())[0] if top_cities else "N/A",
        },
    }


def export_to_json(date_str: Optional[str] = None, output_path: Optional[Path] = None):
    """Exporte les métriques du jour en JSON."""
    if output_path is None:
        output_path = METRICS_DIR / f"dashboard_{date_str or 'today'}.json"

    metrics = generate_daily_metrics(date_str)
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(metrics, f, indent=2, ensure_ascii=False)

    return output_path


def export_to_csv(date_str: Optional[str] = None, output_path: Optional[Path] = None):
    """Exporte les métriques brutes du jour en CSV pour Excel/Google Sheets."""
    if date_str is None:
        date_str = datetime.now().strftime("%Y-%m-%d")

    if output_path is None:
        output_path = METRICS_DIR / f"raw_{date_str}.csv"

    target_date = datetime.fromisoformat(date_str)
    start_of_day = datetime(target_date.year, target_date.month, target_date.day)
    end_of_day = start_of_day + timedelta(days=1)

    rows = []
    if METRICS_LOG_FILE.exists():
        with open(METRICS_LOG_FILE, "r", encoding="utf-8") as f:
            for line in f:
                if not line.strip():
                    continue
                try:
                    event = json.loads(line)
                except json.JSONDecodeError:
                    continue

                ts = datetime.fromisoformat(event["timestamp"])
                if not (start_of_day <= ts < end_of_day):
                    continue

                rows.append({
                    "timestamp": event.get("timestamp", ""),
                    "event_type": event.get("event_type", ""),
                    "source": event.get("source", ""),
                    "status": event.get("status", ""),
                    "concert_group": event.get("concert_group", ""),
                    "concert_city": event.get("concert_city", ""),
                    "concert_date": event.get("concert_date", ""),
                    "rejection_code": event.get("rejection_code", ""),
                    "rejection_description": REJECTION_CODES.get(event.get("rejection_code"), ""),
                    "details": event.get("details", ""),
                    "latitude": event.get("latitude", ""),
                    "longitude": event.get("longitude", ""),
                })

    # Write CSV
    if rows:
        with open(output_path, "w", newline="", encoding="utf-8") as f:
            fieldnames = list(rows[0].keys())
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(rows)

    return output_path


def export_day0_audit_json(date_str: Optional[str] = None, output_path: Optional[Path] = None):
    """Exporte l'audit jour 0 combiné en JSON."""
    if date_str is None:
        date_str = datetime.now().strftime("%Y-%m-%d")

    if output_path is None:
        output_path = METRICS_DIR / f"day0_audit_{date_str}.json"

    audit = generate_day0_audit(date_str)
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(audit, f, indent=2, ensure_ascii=False)

    return output_path


def export_day0_audit_csv(date_str: Optional[str] = None):
    """Exporte l'audit jour 0 en CSV synthèse + top villes."""
    if date_str is None:
        date_str = datetime.now().strftime("%Y-%m-%d")

    audit = generate_day0_audit(date_str)
    summary_path = METRICS_DIR / f"day0_audit_{date_str}_summary.csv"
    top_cities_path = METRICS_DIR / f"day0_audit_{date_str}_top_cities.csv"

    summary_rows = [
        ("date", audit.get("date", "")),
        ("generated_at", audit.get("generated_at", "")),
        ("future_concerts_total", audit.get("database_snapshot", {}).get("future_concerts_total", 0)),
        ("today_total_processed", audit.get("ingestion", {}).get("summary", {}).get("total_processed", 0)),
        ("today_total_inserted", audit.get("ingestion", {}).get("summary", {}).get("total_inserted", 0)),
        ("today_total_rejected", audit.get("ingestion", {}).get("summary", {}).get("total_rejected", 0)),
        ("today_insert_ratio_percent", audit.get("quality_overview", {}).get("insert_ratio_percent", 0)),
    ]

    with open(summary_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["metric", "value"])
        writer.writerows(summary_rows)

    with open(top_cities_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["city", "future_concerts"])
        for city, count in audit.get("database_snapshot", {}).get("top_20_cities", {}).items():
            writer.writerow([city, count])

    return {
        "summary_csv": summary_path,
        "top_cities_csv": top_cities_path,
    }


def get_metrics_summary() -> Dict:
    """Retourne un résumé rapide des dernières 7 jours."""
    summaries = {}
    for i in range(7):
        date = (datetime.now() - timedelta(days=i)).strftime("%Y-%m-%d")
        metrics = generate_daily_metrics(date)
        if metrics and metrics.get("summary", {}).get("total_processed", 0) > 0:
            summaries[date] = metrics["summary"]

    return {
        "last_7_days": summaries,
        "trend": "Consulter les dashboards JSON pour détails complets",
    }


def get_city_setlist_scores(days: int = 14) -> Dict[str, Dict[str, float]]:
    """Calcule des scores de priorisation ville pour Setlist.fm sur la fenêtre récente.

    Le score combine:
    - inserts sur N jours
    - taux de succès Setlist par ville
    - volume brut historique trouvé (attempted)
    """
    if days < 1:
        days = 1

    now = datetime.now()
    start = now - timedelta(days=days)

    attempted = defaultdict(int)
    inserted = defaultdict(int)

    if not METRICS_LOG_FILE.exists():
        return {}

    with metrics_lock:
        try:
            with open(METRICS_LOG_FILE, "r", encoding="utf-8") as f:
                for line in f:
                    if not line.strip():
                        continue
                    try:
                        event = json.loads(line)
                    except json.JSONDecodeError:
                        continue

                    ts_raw = event.get("timestamp")
                    if not ts_raw:
                        continue
                    try:
                        ts = datetime.fromisoformat(ts_raw)
                    except Exception:
                        continue
                    if ts < start:
                        continue

                    source = str(event.get("source", "")).strip().lower()
                    if not source.startswith("setlistfm"):
                        continue

                    city = str(event.get("concert_city") or "").strip()
                    if not city:
                        continue

                    event_type = event.get("event_type")
                    status = event.get("status")

                    # "Raw found" proxy: toute tentative passée dans le pipeline
                    if event_type in {"inserted", "rejected", "skipped"}:
                        attempted[city] += 1

                    if event_type == "inserted" and status == "success":
                        inserted[city] += 1
        except Exception as e:
            print(f"⚠️ [METRICS] Impossible de calculer les scores villes Setlist: {e}")
            return {}

    city_scores: Dict[str, Dict[str, float]] = {}
    all_cities = set(attempted.keys()) | set(inserted.keys())
    for city in all_cities:
        attempts = attempted.get(city, 0)
        ins = inserted.get(city, 0)
        success_rate = (ins / attempts) if attempts > 0 else 0.30

        insert_factor = min(2.0, 1.0 + (ins / 20.0))
        success_factor = 0.7 + success_rate
        raw_factor = min(1.8, 1.0 + (attempts / 40.0))

        score = insert_factor * success_factor * raw_factor
        score = max(0.6, min(2.2, score))

        city_scores[city] = {
            "score": round(score, 3),
            "inserts_14d": float(ins),
            "attempts_14d": float(attempts),
            "success_rate": round(success_rate, 3),
        }

    return city_scores


# ============================================================================
# DIAGNOSTIC POUR UTILISATEURS
# ============================================================================

def print_today_report():
    """Affiche un rapport lisible pour aujourd'hui."""
    metrics = generate_daily_metrics()
    
    print("\n" + "="*70)
    print(f"📊 RAPPORT MÉTRIQUES - {metrics['date']}")
    print("="*70)
    
    summary = metrics['summary']
    print(f"\n📈 RÉSUMÉ:")
    print(f"  Concerts insérés:  {summary['total_inserted']}")
    print(f"  Concerts rejetés:  {summary['total_rejected']}")
    print(f"  Total traité:      {summary['total_processed']}")
    print(f"  Taux réussite:     {summary.get('overall_success_rate_percent', 0):.1f}%")
    
    print(f"\n📍 PAR SOURCE:")
    for source, data in sorted(metrics['by_source'].items()):
        print(f"  {source:20} - Insérés: {data['inserted']:3} | Rejetés: {data['rejected']:3} | Taux: {data['success_rate_percent']:5.1f}%")
    
    print(f"\n❌ CAUSES DE REJET (TOP 5):")
    rejection_data = sorted(
        metrics['rejection_breakdown'].items(), 
        key=lambda x: x[1]['count'], 
        reverse=True
    )[:5]
    for code, data in rejection_data:
        print(f"  • {data['description']:40} : {data['count']:3} ({data['percent_of_rejections']:5.1f}%)")
    
    print(f"\n🏙️ TOP 10 VILLES:")
    for city, count in list(metrics['top_cities'].items())[:10]:
        print(f"  {city:25} : {count:3} concerts")
    
    print("\n" + "="*70 + "\n")
