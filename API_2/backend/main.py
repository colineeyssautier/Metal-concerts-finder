from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from typing import List, Optional
from datetime import datetime
import os
import math
import threading
import asyncio
import httpx
from contextlib import asynccontextmanager

from fastapi import FastAPI, Header, HTTPException, Query, Depends, BackgroundTasks
from sqlalchemy.orm import Session

# On importe nos propres fichiers (le point indique le dossier actuel)
import models
import database
from database import engine, get_db

# Import du scraper continu basé sur grid géographique
from continuous_scraper import scrape_europe_grid_cycle
from ai_agent import lancer_recherche
from scraping_metrics import load_scraping_metrics

from dotenv import load_dotenv

# Charger le fichier .env
load_dotenv()

# ... le reste des imports ...

# Variable globale pour le scheduler
scraping_task = None

async def scraping_automatique():
    """Tâche en arrière-plan qui lance le scraping du grid toutes les 24h"""
    while True:
        try:
            print("\n🔄 [AUTO-SCRAPING] Lancement du scraping géographique (grid 100km x 100km)...")
            # Lancer dans un thread séparé pour ne pas bloquer l'API
            thread = threading.Thread(
                target=lambda: scrape_europe_grid_cycle(grid_size_km=100, resume=True), 
                daemon=True
            )
            thread.start()
            print("✅ [AUTO-SCRAPING] Scraping du grid démarré en arrière-plan\n")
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
        print("🤖 Lancement d'un bootstrap initial future-first...")
        print("="*60 + "\n")
        
        # Lancer d'abord les sources agenda/futures pour remplir plus vite la base
        thread = threading.Thread(
            target=lambda: lancer_recherche(auto_mode=True),
            daemon=True
        )
        thread.start()
        print("✅ Bootstrap initial lancé en arrière-plan\n")
    else:
        print(f"✅ Base de données contient {concert_count} concerts à venir")
        print("="*60 + "\n")
    
    print("📅 Auto-scraping activé : chaque cycle scrape le grid complet")
    print("📊 Grille: Europe quadrillée en cellules de 100km x 100km")
    print("="*60 + "\n")
    
    # Lancer la tâche de scraping automatique toutes les 24h
    global scraping_task
    scraping_task = asyncio.create_task(scraping_automatique())
    
    yield
    
    # Arrêt
    if scraping_task:
        scraping_task.cancel()
    print("\n🛑 Serveur arrêté\n")

# Cette ligne crée automatiquement les tables dans le fichier concerts.db 
# si elles n'existent pas encore au lancement.
models.Base.metadata.create_all(bind=engine)

app = FastAPI(lifespan=lifespan)

origins = [
    "http://127.0.0.1:5500", # L'adresse par défaut de Live Server VS Code
    "http://localhost:5500",
    "*"                      # Pour le développement, autorise tout le monde (à restreindre plus tard)
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.add_middleware(GZipMiddleware, minimum_size=500)

@app.middleware("http")
async def add_cache_headers(request, call_next):
    response = await call_next(request)

    if request.method == "GET":
        if request.url.path in {"/api/concerts/search", "/api/concerts/upcoming", "/api/concerts/niche"}:
            response.headers["Cache-Control"] = "public, max-age=30"
        elif request.url.path == "/api/geocode":
            response.headers["Cache-Control"] = "public, max-age=3600"

    return response

# Clé API pour sécuriser l'envoi de données [cite: 6]
API_KEY = os.getenv("API_KEY", "changeme")

def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Calcule la distance en km entre deux points GPS."""
    R = 6371.0
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    return 2 * R * math.atan2(math.sqrt(a), math.sqrt(1 - a))

def check_api_key(x_api_key: Optional[str]):
    """Vérifie la validité de la clé API fournie dans les headers."""
    if x_api_key != API_KEY:
        raise HTTPException(status_code=401, detail="Invalid or missing API key")


@app.get("/api/health")
def api_health(db: Session = Depends(get_db)):
    """Expose un état simple du backend et du dernier scraping."""
    now = datetime.now()
    upcoming = db.query(models.ConcertDB).filter(models.ConcertDB.date_concert >= now).count()
    metrics = load_scraping_metrics()

    return {
        "status": "ok",
        "upcoming_concerts": upcoming,
        "last_scraping_metrics": metrics,
    }

# --- ENDPOINTS ---

@app.post("/api/data/update")
def data_update(
    concert: models.ConcertBase, 
    x_api_key: Optional[str] = Header(None), 
    db: Session = Depends(get_db)
):
    """Endpoint sécurisé pour que l'IA puisse ajouter des concerts[cite: 6, 11]."""
    check_api_key(x_api_key)
    
    # Création de l'objet pour la base de données
    db_concert = models.ConcertDB(**concert.dict())
    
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
    radius_km: Optional[float] = Query(50.0, description="Rayon en km"),
    limit: int = Query(100, description="Nombre maximum de résultats"),
    offset: int = Query(0, ge=0, description="Décalage de pagination"),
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
        # Comme on stocke une liste en JSON, on cherche si le texte est présent
        query = query.filter(models.ConcertDB.subgenre.contains(subgenre.lower()))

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

    # Filtrage géographique (post-traitement car calcul complexe) [cite: 132]
    if lat is not None and lon is not None:
        filtered_results = []
        for c in results:
            dist = haversine_km(lat, lon, c.lieu_lat, c.lieu_lon)
            if dist <= radius_km:
                filtered_results.append(c)
        # Trier par date et limiter
        filtered_results = sorted(filtered_results, key=lambda x: x.date_concert)[offset:offset + limit]
        return filtered_results

    # Trier et paginer directement en base
    return query.order_by(models.ConcertDB.date_concert.asc()).offset(offset).limit(limit).all()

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
    limit: int = Query(9, description="Nombre de concerts à récupérer"),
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
def start_scraping(
    background_tasks: BackgroundTasks,
    x_api_key: Optional[str] = Header(None)
):
    """Déclenche le scraping de concerts metal en arrière-plan."""
    check_api_key(x_api_key)
    
    # Lancer le scraping en tâche d'arrière-plan
    background_tasks.add_task(scrape_europe_grid_cycle, grid_size_km=100, resume=True)
    
    return {
        "status": "started",
        "message": "Le scraping de concerts a été lancé en arrière-plan. Les résultats seront ajoutés automatiquement à la base de données."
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
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Erreur: {str(e)}")

@app.get("/api/scraping/manual")
def manual_scraping_trigger(x_api_key: Optional[str] = Header(None)):
    """Déclenche le scraping immédiatement (pour tests)."""
    check_api_key(x_api_key)
    
    # Exécution en thread séparé pour ne pas bloquer l'API
    thread = threading.Thread(target=lambda: scrape_europe_grid_cycle(grid_size_km=100, resume=True))
    thread.daemon = True
    thread.start()
    
    return {
        "status": "triggered",
        "message": "Scraping lancé. Consultez les logs du serveur pour suivre la progression."
    }

if __name__ == "__main__":
    import uvicorn
    # Lancement du serveur local
    print("\n💡 Lancez le serveur avec: uvicorn main:app --reload")
    print("   Ou sans reload: uvicorn main:app\n")
    uvicorn.run("main:app", host="127.0.0.1", port=8000, reload=False)
