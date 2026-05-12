from fastapi.middleware.cors import CORSMiddleware
from typing import List, Optional
from datetime import datetime
import os
import math
import asyncio
import httpx
from contextlib import asynccontextmanager

from fastapi import FastAPI, Header, HTTPException, Query, Depends, BackgroundTasks, Request
from sqlalchemy.orm import Session
import hashlib
import time
from collections import defaultdict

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
        
        await asyncio.sleep(24 * 60 * 60)  # 24h en secondes

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Gère le démarrage et l'arrêt de l'application"""
    # Démarrage
    print("\n" + "="*60)
    print("🚀 DÉMARRAGE DU SERVEUR")
    print("="*60)
    
    from database import SessionLocal
    db = SessionLocal()
    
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
    
    global scraping_task
    scraping_task = asyncio.create_task(scraping_automatique())
    
    yield
    
    # Arrêt
    if scraping_task:
        scraping_task.cancel()
    if startup_scraping_task and not startup_scraping_task.done():
        startup_scraping_task.cancel()
    print("\n🛑 Serveur arrêté\n")


ensure_database_schema()

from fastapi.openapi.docs import get_swagger_ui_html

app = FastAPI(
    title="Metal Finder API",
    lifespan=lifespan,
    docs_url=None,  
    redoc_url=None
)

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
    "https://metal-finder.online",     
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
    """Ajoute des en-têtes de sécurité à toutes les réponses de l'API."""
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Permissions-Policy"] = "geolocation=(self), microphone=(), camera=()"
    response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    if request.url.path.startswith("/docs") or request.url.path.startswith("/openapi"):
        response.headers["Content-Security-Policy"] = (
            "default-src 'none'; "
            "script-src https://cdn.jsdelivr.net 'unsafe-inline'; "
            "style-src https://cdn.jsdelivr.net 'unsafe-inline'; "
            "img-src 'self' data:; "
            "frame-ancestors 'none'"
        )
    else:
        response.headers["Content-Security-Policy"] = "default-src 'none'; frame-ancestors 'none'"
    return response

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
        "image_url": concert.image_url,
        "lieu_nom": concert.lieu_nom,
        "prix": concert.prix,
    }
    if distance_km is not None:
        payload["distance_km"] = round(distance_km, 1)
    return payload

def check_api_key(x_api_key: Optional[str]):
    """Vérifie la validité de la clé API fournie dans les headers."""
    if x_api_key != API_KEY:
        raise HTTPException(status_code=401, detail="Invalid or missing API key")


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
    
    db_concert = models.ConcertDB(**concert.dict(), source="manual-api")
    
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
    
    if ville and not (lat and lon):
        query = query.filter(models.ConcertDB.lieu_ville.ilike(f"%{ville}%"))

    if subgenre:
        requested_subgenre = subgenre.strip().lower()
    else:
        requested_subgenre = None

    # Filtrage par date spécifique (en plus du filtre futur)
    if date:
        try:
            from dateutil.relativedelta import relativedelta
            
            target_date = datetime.fromisoformat(date).date()
            start_datetime = datetime.combine(target_date, datetime.min.time())
            
            end_datetime = start_datetime + relativedelta(months=3)
            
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
    city_normalized = city.strip().lower()
    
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
            
            result = data[0]
            latitude = float(result["lat"])
            longitude = float(result["lon"])
            display_name = result["display_name"]
            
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


@app.post("/api/internal/ingest-concerts")
async def ingest_concerts_internal(
    concerts: List[dict],
    x_api_key: Optional[str] = Header(None),
):
    """Endpoint interne : reçoit des concerts scrapés (ex: GitHub Actions) et les insère en base."""
    check_api_key(x_api_key)

    if not concerts:
        return {"status": "ok", "total": 0, "inserted": 0}

    def run_ingest():
        from ai_agent import insert_future_concerts
        return insert_future_concerts(
            concerts,
            metrics_extra={
                "mode": "github_actions_ingest",
                "source_id": concerts[0].get("source_id", "metal-concerts-fr") if concerts else "metal-concerts-fr",
                "raw_found": len(concerts),
                "sources_count": 1,
            },
            persist_metrics=True,
        )

    metrics = await asyncio.to_thread(run_ingest)
    return {
        "status": "ok",
        "total": len(concerts),
        "inserted": metrics.get("inserted", 0),
    }


# ============================================================================
# SOUMISSION PUBLIQUE DE CONCERTS
# ============================================================================

METAL_SUBGENRES = {
    "metal", "metalcore", "deathcore", "hardcore", "djent",
    "death-metal", "black-metal", "thrash-metal", "doom-metal",
    "progressive-metal", "power-metal", "nu-metal", "alternative-metal",
    "heavy-metal", "symphonic-metal", "industrial-metal",
    "melodic-death-metal", "folk-metal", "grindcore", "hard-rock",
}

_submit_rate: dict = defaultdict(list)  # ip_hash -> [timestamps]


def _check_submit_rate(ip: str):
    key = hashlib.sha256(ip.encode()).hexdigest()[:16]
    now = time.time()
    _submit_rate[key] = [t for t in _submit_rate[key] if now - t < 86400]
    if len(_submit_rate[key]) >= 5:
        raise HTTPException(status_code=429, detail="Too many submissions. Please try again tomorrow.")
    _submit_rate[key].append(now)
    return key


@app.post("/api/concerts/submit")
async def submit_concert(
    submission: models.ConcertSubmissionCreate,
    request: Request,
    db: Session = Depends(get_db),
):
    """Soumission publique d'un concert. Passe en file d'attente pour validation admin."""
    # 1. Honeypot
    if submission.website:
        return {"status": "received"}  # silencieux pour ne pas aider les bots

    # 2. Rate limit
    client_ip = request.client.host if request.client else "unknown"
    ip_hash = _check_submit_rate(client_ip)

    # 3. Genre metal obligatoire
    if submission.subgenre.lower().strip() not in METAL_SUBGENRES:
        raise HTTPException(status_code=422, detail="Only metal concerts are accepted.")

    # 4. Date dans le futur
    if submission.date_concert <= datetime.now():
        raise HTTPException(status_code=422, detail="Concert date must be in the future.")

    # 5. Ville géocodable en France
    from ai_agent import get_coordinates
    from geo_constants import is_in_france_bounds
    lat, lon = get_coordinates(submission.lieu_ville)
    if lat is None or lon is None:
        raise HTTPException(status_code=422, detail=f"City '{submission.lieu_ville}' could not be located.")
    if not is_in_france_bounds(lat, lon):
        raise HTTPException(status_code=422, detail="Only concerts in France are accepted for now.")

    db_submission = models.ConcertSubmission(
        groupe_nom=submission.groupe_nom.strip(),
        lieu_nom=submission.lieu_nom.strip() if submission.lieu_nom else None,
        lieu_ville=submission.lieu_ville.strip(),
        date_concert=submission.date_concert,
        subgenre=submission.subgenre.lower().strip(),
        contact_email=submission.contact_email.strip(),
        source_url=submission.source_url.strip() if submission.source_url else None,
        status="pending",
        submitted_at=datetime.now(),
        ip_hash=ip_hash,
    )
    db.add(db_submission)
    db.commit()

    return {"status": "received", "message": "Your submission is pending review. Thank you!"}


@app.get("/api/admin/submissions")
def list_submissions(
    status: str = Query("pending", description="pending / approved / rejected / all"),
    x_api_key: Optional[str] = Header(None),
    db: Session = Depends(get_db),
):
    """Liste les soumissions (admin uniquement)."""
    check_api_key(x_api_key)
    q = db.query(models.ConcertSubmission)
    if status != "all":
        q = q.filter(models.ConcertSubmission.status == status)
    return q.order_by(models.ConcertSubmission.submitted_at.desc()).all()


@app.post("/api/admin/submissions/{submission_id}/approve")
def approve_submission(
    submission_id: int,
    x_api_key: Optional[str] = Header(None),
    db: Session = Depends(get_db),
):
    """Approuve une soumission : géocode, récupère l'image et insère en base concerts."""
    check_api_key(x_api_key)

    sub = db.query(models.ConcertSubmission).filter(models.ConcertSubmission.id == submission_id).first()
    if not sub:
        raise HTTPException(status_code=404, detail="Submission not found.")
    if sub.status != "pending":
        raise HTTPException(status_code=409, detail=f"Submission is already '{sub.status}'.")

    from ai_agent import get_coordinates, fetch_artist_image
    lat, lon = get_coordinates(sub.lieu_ville)
    if lat is None or lon is None:
        raise HTTPException(status_code=422, detail="City geocoding failed.")
    if not is_in_france_bounds(lat, lon):
        raise HTTPException(status_code=422, detail="City is outside France.")

    concert = models.ConcertDB(
        groupe_nom=sub.groupe_nom,
        subgenre=[sub.subgenre],
        date_concert=sub.date_concert,
        lieu_ville=sub.lieu_ville,
        lieu_lat=lat,
        lieu_lon=lon,
        popularite_score=50,
        source="user-submission",
        source_url=sub.source_url,
        image_url=fetch_artist_image(sub.groupe_nom),
    )
    db.add(concert)
    sub.status = "approved"
    db.commit()
    db.refresh(concert)

    return {"status": "approved", "concert_id": concert.id}


@app.post("/api/admin/submissions/{submission_id}/reject")
def reject_submission(
    submission_id: int,
    notes: Optional[str] = Query(None),
    x_api_key: Optional[str] = Header(None),
    db: Session = Depends(get_db),
):
    """Rejette une soumission."""
    check_api_key(x_api_key)

    sub = db.query(models.ConcertSubmission).filter(models.ConcertSubmission.id == submission_id).first()
    if not sub:
        raise HTTPException(status_code=404, detail="Submission not found.")

    sub.status = "rejected"
    if notes:
        sub.admin_notes = notes
    db.commit()

    return {"status": "rejected"}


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
