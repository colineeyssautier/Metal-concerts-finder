from fastapi.middleware.cors import CORSMiddleware
from typing import List, Optional
from datetime import datetime
import os
import math
import asyncio
import httpx
from contextlib import asynccontextmanager

from fastapi import FastAPI, Header, HTTPException, Query, Depends, BackgroundTasks
from sqlalchemy.orm import Session

# On importe nos propres fichiers (le point indique le dossier actuel)
import models
import database
from database import engine, get_db, ensure_database_schema

# Import du service de scraping piloté par sources.json
from scraper_service import scraper_service
from geo_constants import is_in_france_bounds
from metrics import (
    generate_daily_metrics,
    generate_day0_audit,
    export_to_json,
    export_to_csv,
    export_day0_audit_json,
    export_day0_audit_csv,
    get_metrics_summary,
    METRICS_DIR,
)

from dotenv import load_dotenv

# Charger le fichier .env
load_dotenv()

# Variable globale pour le scheduler
scraping_task = None
startup_scraping_task = None
last_metal_concerts_auto_run: Optional[datetime] = None

METAL_CONCERTS_SOURCE_ID = "metal-concerts-fr"
METAL_CONCERTS_INTERVAL_DAYS = 4


async def run_scraper_service_in_background(skip_source_ids: Optional[List[str]] = None):
    """Exécute un cycle de scraping via le service (non-bloquant)."""
    skip_set = set(skip_source_ids or [])
    await asyncio.to_thread(scraper_service.run_scraping_cycle, skip_source_ids=skip_set)


def launch_background_task(coro: asyncio.Future):
    """Lance une tâche asyncio et journalise ses erreurs pour éviter les exceptions silencieuses."""
    task = asyncio.create_task(coro)

    def _log_task_exception(done_task: asyncio.Task):
        if done_task.cancelled():
            return
        try:
            exc = done_task.exception()
            if exc is not None:
                print(f"❌ [BACKGROUND-TASK] Erreur: {exc}")
        except Exception as callback_error:
            print(f"⚠️ [BACKGROUND-TASK] Erreur callback: {callback_error}")

    task.add_done_callback(_log_task_exception)
    return task

async def scraping_automatique():
    """Tâche en arrière-plan qui lance le scraping configuration-driven toutes les 24h"""
    global last_metal_concerts_auto_run

    while True:
        try:
            now = datetime.now()
            skip_source_ids: List[str] = []

            if last_metal_concerts_auto_run is None:
                print(
                    f"🔁 [AUTO-SCRAPING] {METAL_CONCERTS_SOURCE_ID} sera exécutée sur ce cycle (premier cycle)."
                )
                last_metal_concerts_auto_run = now
            else:
                elapsed_days = (now - last_metal_concerts_auto_run).days
                if elapsed_days < METAL_CONCERTS_INTERVAL_DAYS:
                    remaining_days = METAL_CONCERTS_INTERVAL_DAYS - elapsed_days
                    skip_source_ids.append(METAL_CONCERTS_SOURCE_ID)
                    print(
                        f"⏭️  [AUTO-SCRAPING] Source {METAL_CONCERTS_SOURCE_ID} ignorée pour ce cycle "
                        f"(prochain passage auto dans {remaining_days} jour(s))."
                    )
                else:
                    print(
                        f"🔁 [AUTO-SCRAPING] Source {METAL_CONCERTS_SOURCE_ID} exécutée "
                        f"(intervalle {METAL_CONCERTS_INTERVAL_DAYS} jours atteint)."
                    )
                    last_metal_concerts_auto_run = now

            print(f"\n🔄 [AUTO-SCRAPING] Lancement du scraping des sources configurées...")
            # Exécuter dans le threadpool asyncio pour éviter les threads daemon orphelins
            await run_scraper_service_in_background(skip_source_ids=skip_source_ids)
            print("✅ [AUTO-SCRAPING] Scraping terminé\n")
        except Exception as e:
            print(f"❌ [AUTO-SCRAPING] Erreur: {e}")
        
        # Attendre 24 heures avant le prochain scraping
        await asyncio.sleep(24 * 60 * 60)  # 24h en secondes

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Gère le démarrage et l'arrêt de l'application"""
    # Démarrage
    print("\n" + "="*60)
    print("🚀 DÉMARRAGE DU SERVEUR")
    print("="*60)
    
    # Nettoyer les concerts passés et vérifier la base de données
    from database import SessionLocal
    db = SessionLocal()
    
    # Supprimer tous les concerts passés
    now = datetime.now()
    deleted_count = db.query(models.ConcertDB).filter(models.ConcertDB.date_concert < now).delete()
    db.commit()
    
    if deleted_count > 0:
        print(f"🧹 Nettoyage : {deleted_count} concerts passés supprimés")
    
    concert_count = db.query(models.ConcertDB).count()
    db.close()
    
    if concert_count == 0:
        print("⚠️  Base de données vide détectée")
        print("🤖 Lancement d'un scraping initial des sources...")
        print("="*60 + "\n")
        
        # Lancer le scraping des sources en arrière-plan sans thread daemon dédié
        global startup_scraping_task
        startup_scraping_task = launch_background_task(
            run_scraper_service_in_background()
        )
        print("✅ Scraping initial des sources lancé en arrière-plan\n")
    else:
        print(f"✅ Base de données contient {concert_count} concerts à venir")
        print("="*60 + "\n")
    
    active_sources_count = len(scraper_service.get_active_sources())
    print(f"📅 Auto-scraping activé : chaque cycle scrape les sources configurées")
    print(f"📡 Sources actives: {active_sources_count} (lire sources.json)")
    print("="*60 + "\n")
    
    # Lancer la tâche de scraping automatique toutes les 24h
    global scraping_task
    scraping_task = asyncio.create_task(scraping_automatique())
    
    yield
    
    # Arrêt
    if scraping_task:
        scraping_task.cancel()
    if startup_scraping_task and not startup_scraping_task.done():
        startup_scraping_task.cancel()
    print("\n🛑 Serveur arrêté\n")

# Cette ligne crée automatiquement les tables dans le fichier concerts.db 
# si elles n'existent pas encore au lancement.
ensure_database_schema()

from fastapi.openapi.docs import get_swagger_ui_html

app = FastAPI(
    title="Metal Finder API",
    lifespan=lifespan,
    docs_url=None,  # Désactive la route par défaut qui bug
    redoc_url=None
)

# On recrée la route /docs proprement
@app.get("/docs", include_in_schema=False)
async def custom_swagger_ui_html():
    return get_swagger_ui_html(
        openapi_url=app.openapi_url,
        title=app.title + " - Swagger UI",
        oauth2_redirect_url=app.swagger_ui_oauth2_redirect_url,
        swagger_js_url="https://cdn.jsdelivr.net/npm/swagger-ui-dist@5/swagger-ui-bundle.js",
        swagger_css_url="https://cdn.jsdelivr.net/npm/swagger-ui-dist@5/swagger-ui.css",
    )

origins = [
    "http://127.0.0.1:5500", # L'adresse par défaut de Live Server VS Code
    "http://localhost:5500",
    "http://127.0.0.1:8080",
    "http://localhost:8080",
    "http://127.0.0.1:8081",
    "http://localhost:8081",
    "https://metal-finder.online",     # Ton site IONOS (obligatoire)
    "https://www.metal-finder.online",
    "https://metal-finder-api.fly.dev",
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def add_security_headers(request, call_next):
    """Ajoute des en-têtes de sécurité compatibles avec le frontend actuel."""
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Permissions-Policy"] = "geolocation=(self), microphone=(), camera=()"
    # Le backend peut être servi derrière un reverse proxy TLS ; HSTS reste utile côté API publique.
    response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    # CSP permissive mais explicite pour API JSON (pas de rendu HTML ici).
    response.headers["Content-Security-Policy"] = "default-src 'none'; frame-ancestors 'none'"
    return response

# Clé API pour sécuriser l'envoi de données.
# Alignée sur le reste du backend (ai_agent.py) qui utilise "changeme".
API_KEY = os.getenv("METAL_API_KEY", "changeme")

def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Calcule la distance en km entre deux points GPS."""
    R = 6371.0
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    return 2 * R * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def serialize_concert(concert: models.ConcertDB, distance_km: Optional[float] = None) -> dict:
    """Transforme un concert SQLAlchemy en dictionnaire JSON-serializable."""
    payload = {
        "id": concert.id,
        "groupe_nom": concert.groupe_nom,
        "subgenre": concert.subgenre,
        "date_concert": concert.date_concert,
        "lieu_ville": concert.lieu_ville,
        "lieu_lat": concert.lieu_lat,
        "lieu_lon": concert.lieu_lon,
        "popularite_score": concert.popularite_score,
        "source": concert.source or "unknown",
        "source_url": concert.source_url,
        "ticket_url": concert.source_url,
    }
    if distance_km is not None:
        payload["distance_km"] = round(distance_km, 1)
    return payload

def check_api_key(x_api_key: Optional[str]):
    """Vérifie la validité de la clé API fournie dans les headers."""
    if x_api_key != API_KEY:
        raise HTTPException(status_code=401, detail="Invalid or missing API key")

# --- ENDPOINTS ---

@app.post("/api/data/update")
def data_update(
    concert: models.ConcertBase, 
    x_api_key: Optional[str] = Header(None), 
    db: Session = Depends(get_db)
):
    """Endpoint sécurisé pour que l'IA puisse ajouter des concerts[cite: 6, 11]."""
    check_api_key(x_api_key)

    if not is_in_france_bounds(concert.lieu_lat, concert.lieu_lon):
        raise HTTPException(
            status_code=422,
            detail="Concert hors zone France: coordonnées refusées."
        )
    
    # Création de l'objet pour la base de données
    db_concert = models.ConcertDB(**concert.dict(), source="manual-api")
    
    # Sauvegarde dans la base SQLite
    db.add(db_concert)
    db.commit()
    db.refresh(db_concert)
    
    return {"status": "received", "concert_id": db_concert.id}

@app.get("/api/concerts/search")
def concerts_search(
    date: Optional[str] = Query(None, description="Filtrer par date (YYYY-MM-DD)"),
    subgenre: Optional[str] = Query(None, description="Filtrer par sous-genre"),
    groupe_nom: Optional[str] = Query(None, description="Rechercher un groupe spécifique"),
    ville: Optional[str] = Query(None, description="Rechercher par nom de ville"),
    lat: Optional[float] = Query(None, description="Latitude pour la proximité"),
    lon: Optional[float] = Query(None, description="Longitude pour la proximité"),
    radius_km: Optional[float] = Query(30.0, ge=0.1, le=100.0, description="Rayon en km"),
    sort_by_distance: bool = Query(False, description="Trie les résultats par distance croissante"),
    limit: int = Query(100, ge=1, le=1000, description="Nombre maximum de résultats"),
    db: Session = Depends(get_db)
):
    """Recherche avancée dans la base de données - uniquement concerts futurs."""
    query = db.query(models.ConcertDB)

    # FILTRE GLOBAL : Exclure tous les concerts passés
    now = datetime.now()
    query = query.filter(models.ConcertDB.date_concert >= now)

    # Filtrage par nom de groupe
    if groupe_nom:
        query = query.filter(models.ConcertDB.groupe_nom.ilike(f"%{groupe_nom}%"))
    
    # Filtrage par nom de ville (sans géocodage)
    if ville and not (lat and lon):
        # Si ville fournie mais pas de coordonnées, chercher par nom
        query = query.filter(models.ConcertDB.lieu_ville.ilike(f"%{ville}%"))

    # Filtrage par sous-genre
    if subgenre:
        # Le sous-genre est stocké en JSON (liste). On applique un filtrage Python robuste
        # pour rester compatible avec SQLite/SQLAlchemy selon la forme stockée.
        requested_subgenre = subgenre.strip().lower()
    else:
        requested_subgenre = None

    # Filtrage par date spécifique (en plus du filtre futur)
    if date:
        try:
            from dateutil.relativedelta import relativedelta
            
            target_date = datetime.fromisoformat(date).date()
            start_datetime = datetime.combine(target_date, datetime.min.time())
            
            # Ajouter 3 mois à la date sélectionnée
            end_datetime = start_datetime + relativedelta(months=3)
            
            # Filtrer les concerts entre la date sélectionnée et 3 mois plus tard
            query = query.filter(models.ConcertDB.date_concert >= start_datetime)
            query = query.filter(models.ConcertDB.date_concert <= end_datetime)
        except ImportError:
            # Si dateutil n'est pas installé, utiliser une approximation de 90 jours
            target_date = datetime.fromisoformat(date).date()
            start_datetime = datetime.combine(target_date, datetime.min.time())
            from datetime import timedelta
            end_datetime = start_datetime + timedelta(days=90)
            
            query = query.filter(models.ConcertDB.date_concert >= start_datetime)
            query = query.filter(models.ConcertDB.date_concert <= end_datetime)
        except ValueError:
            raise HTTPException(status_code=400, detail="Format de date invalide (utiliser YYYY-MM-DD)")

    results = query.all()

    if requested_subgenre:
        filtered_by_subgenre = []
        for c in results:
            value = c.subgenre
            if isinstance(value, list):
                normalized = [str(v).strip().lower() for v in value]
                if requested_subgenre in normalized:
                    filtered_by_subgenre.append(c)
            elif isinstance(value, str):
                if requested_subgenre in value.strip().lower():
                    filtered_by_subgenre.append(c)
        results = filtered_by_subgenre

    # Filtrage géographique (post-traitement car calcul complexe) [cite: 132]
    if lat is not None and lon is not None:
        distance_ranked_results = []
        for c in results:
            if c.lieu_lat is None or c.lieu_lon is None:
                continue
            dist = haversine_km(lat, lon, c.lieu_lat, c.lieu_lon)
            distance_ranked_results.append((c, dist))

        if sort_by_distance:
            distance_ranked_results = sorted(
                distance_ranked_results,
                key=lambda item: (item[1], item[0].date_concert)
            )[:limit]
            return [serialize_concert(concert, distance_km=dist) for concert, dist in distance_ranked_results]

        filtered_results = []
        for c, dist in distance_ranked_results:
            if dist <= radius_km:
                filtered_results.append(c)
        # Trier par date et limiter
        filtered_results = sorted(filtered_results, key=lambda x: x.date_concert)[:limit]
        return filtered_results

    # Trier par date et limiter les résultats
    results = sorted(results, key=lambda x: x.date_concert)[:limit]
    return results

@app.get("/api/concerts/niche")
def get_niche_concerts(db: Session = Depends(get_db)):
    """Affiche les groupes de niche (score de popularité bas) - uniquement concerts futurs."""
    now = datetime.now()
    # On trie par popularité croissante pour mettre en avant les petits groupes
    return db.query(models.ConcertDB)\
        .filter(models.ConcertDB.date_concert >= now)\
        .filter(models.ConcertDB.popularite_score < 40)\
        .all()

@app.get("/api/concerts/upcoming")
def get_upcoming_concerts(
    limit: int = Query(9, ge=1, le=100, description="Nombre de concerts à récupérer"),
    db: Session = Depends(get_db)
):
    """Récupère les prochains concerts triés par date."""
    now = datetime.now()
    return db.query(models.ConcertDB)\
        .filter(models.ConcertDB.date_concert >= now)\
        .order_by(models.ConcertDB.date_concert.asc())\
        .limit(limit)\
        .all()

@app.post("/api/scraping/start")
async def start_scraping(
    background_tasks: BackgroundTasks,
    x_api_key: Optional[str] = Header(None)
):
    """Déclenche le scraping des sources configurées en arrière-plan."""
    check_api_key(x_api_key)
    
    # Lancer le scraping des sources en tâche d'arrière-plan
    background_tasks.add_task(scraper_service.run_scraping_cycle)
    
    return {
        "status": "started",
        "message": "Le scraping des sources configurées a été lancé en arrière-plan. Les résultats seront ajoutés automatiquement à la base de données."
    }

@app.get("/api/geocode")
async def geocode_city(
    city: str = Query(..., description="Nom de la ville à géocoder"),
    db: Session = Depends(get_db)
):
    """
    Géocode une ville avec cache persistant.
    Vérifie d'abord le cache, sinon interroge Nominatim et met en cache.
    """
    # Normaliser la requête (minuscules, sans espaces superflus)
    city_normalized = city.strip().lower()
    
    # 1. Chercher dans le cache
    cached = db.query(models.GeocodeCache).filter(
        models.GeocodeCache.city_query == city_normalized
    ).first()
    
    if cached:
        return {
            "source": "cache",
            "city": cached.city_query,
            "latitude": cached.latitude,
            "longitude": cached.longitude,
            "display_name": cached.display_name,
            "cached_at": cached.cached_at.isoformat()
        }
    
    # 2. Si pas en cache, interroger Nominatim
    try:
        async with httpx.AsyncClient() as client:
            response = await client.get(
                "https://nominatim.openstreetmap.org/search",
                params={
                    "format": "json",
                    "q": city,
                    "limit": 1
                },
                headers={"User-Agent": "MetalConcertFinder/1.0"},
                timeout=10.0
            )
            
            if response.status_code != 200:
                raise HTTPException(status_code=502, detail="Erreur de géocodage externe")
            
            data = response.json()
            
            if not data:
                raise HTTPException(status_code=404, detail=f"Ville '{city}' non trouvée")
            
            # 3. Extraire les coordonnées et mettre en cache
            result = data[0]
            latitude = float(result["lat"])
            longitude = float(result["lon"])
            display_name = result["display_name"]
            
            # Sauvegarder dans le cache
            new_cache = models.GeocodeCache(
                city_query=city_normalized,
                latitude=latitude,
                longitude=longitude,
                display_name=display_name,
                cached_at=datetime.now()
            )
            db.add(new_cache)
            db.commit()
            
            return {
                "source": "nominatim",
                "city": city_normalized,
                "latitude": latitude,
                "longitude": longitude,
                "display_name": display_name,
                "cached_at": new_cache.cached_at.isoformat()
            }
            
    except httpx.TimeoutException:
        raise HTTPException(status_code=504, detail="Timeout lors du géocodage")
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Erreur: {str(e)}")

@app.get("/api/scraping/manual")
async def manual_scraping_trigger(x_api_key: Optional[str] = Header(None)):
    """Déclenche le scraping immédiatement (pour tests)."""
    check_api_key(x_api_key)

    # Exécution non bloquante via asyncio/threadpool, sans thread daemon manuel.
    launch_background_task(run_scraper_service_in_background())
    
    return {
        "status": "triggered",
        "message": "Scraping des sources configurées lancé. Consultez les logs du serveur pour suivre la progression."
    }


# ============================================================================
# ENDPOINTS MÉTRIQUES (JOUR 0 - DIAGNOSTICS)
# ============================================================================

@app.get("/api/metrics/today")
def get_today_metrics():
    """Retourne le dashboard des métriques d'aujourd'hui (JSON)."""
    metrics = generate_daily_metrics()
    return metrics


@app.get("/api/metrics/audit")
def get_day0_audit(
    date: Optional[str] = Query(None, description="Date au format YYYY-MM-DD (par défaut: aujourd'hui)"),
):
    """Retourne l'audit Jour 0 combinant ingestion du jour et état actuel de la base."""
    return generate_day0_audit(date)


@app.get("/api/metrics/historical")
def get_historical_metrics(
    days: int = Query(7, ge=1, le=30, description="Nombre de jours à retourner")
):
    """Retourne un résumé des derniers N jours."""
    summary = get_metrics_summary()
    return summary


@app.post("/api/metrics/export/json")
def export_metrics_json(
    date: Optional[str] = Query(None, description="Date au format YYYY-MM-DD (par défaut: aujourd'hui)"),
    x_api_key: Optional[str] = Header(None),
):
    """Exporte les métriques en JSON. Retourne le chemin du fichier généré."""
    check_api_key(x_api_key)
    try:
        path = export_to_json(date_str=date)
        return {
            "status": "success",
            "file": str(path),
            "message": f"Dashboard JSON généré: {path.name}",
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Erreur export JSON: {str(e)}")


@app.post("/api/metrics/export/csv")
def export_metrics_csv(
    date: Optional[str] = Query(None, description="Date au format YYYY-MM-DD (par défaut: aujourd'hui)"),
    x_api_key: Optional[str] = Header(None),
):
    """Exporte les métriques brutes en CSV pour Excel/Google Sheets."""
    check_api_key(x_api_key)
    try:
        path = export_to_csv(date_str=date)
        return {
            "status": "success",
            "file": str(path),
            "message": f"CSV brut généré: {path.name}",
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Erreur export CSV: {str(e)}")


@app.post("/api/metrics/export/audit")
def export_day0_audit(
    date: Optional[str] = Query(None, description="Date au format YYYY-MM-DD (par défaut: aujourd'hui)"),
    x_api_key: Optional[str] = Header(None),
):
    """Exporte l'audit Jour 0 en JSON et en CSV."""
    check_api_key(x_api_key)
    try:
        json_path = export_day0_audit_json(date_str=date)
        csv_paths = export_day0_audit_csv(date_str=date)
        return {
            "status": "success",
            "json_file": str(json_path),
            "summary_csv": str(csv_paths["summary_csv"]),
            "top_cities_csv": str(csv_paths["top_cities_csv"]),
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Erreur export audit: {str(e)}")


@app.get("/api/metrics/dir")
def get_metrics_directory():
    """Retourne le chemin du répertoire de stockage des métriques."""
    return {
        "metrics_directory": str(METRICS_DIR),
        "description": "Tous les fichiers de logs et dashboards y sont stockés",
    }

if __name__ == "__main__":
    import uvicorn
    # Lancement du serveur local
    print("\n💡 Lancez le serveur avec: uvicorn main:app --reload")
    print("   Ou sans reload: uvicorn main:app\n")
    uvicorn.run("main:app", host="127.0.0.1", port=8000, reload=False)
