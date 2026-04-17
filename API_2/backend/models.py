from sqlalchemy import Column, Integer, String, Float, DateTime, JSON
from database import Base
from pydantic import BaseModel
from datetime import datetime
from typing import List, Optional

# --- MODÈLE POUR LA BASE DE DONNÉES (SQLAlchemy) ---
class ConcertDB(Base):
    __tablename__ = "concerts"

    id = Column(Integer, primary_key=True, index=True)
    groupe_nom = Column(String, index=True)
    # SQLite ne gère pas nativement les listes, on utilise JSON pour stocker le subgenre
    subgenre = Column(JSON) 
    date_concert = Column(DateTime)
    lieu_ville = Column(String)
    lieu_lat = Column(Float)
    lieu_lon = Column(Float)
    popularite_score = Column(Integer)
    source = Column(String, index=True, nullable=True)
    source_url = Column(String, nullable=True)

# --- MODÈLE POUR LE CACHE DE GÉOCODAGE ---
class GeocodeCache(Base):
    __tablename__ = "geocode_cache"
    
    id = Column(Integer, primary_key=True, index=True)
    city_query = Column(String, unique=True, index=True)  # Ville recherchée (normalisée)
    latitude = Column(Float)
    longitude = Column(Float)
    display_name = Column(String)  # Nom complet retourné par Nominatim
    cached_at = Column(DateTime, default=datetime.now)  # Date de mise en cache

# --- MODÈLE POUR L'API (Pydantic) ---
# Utilisé pour valider les données entrantes et sortantes
class ConcertBase(BaseModel):
    groupe_nom: str
    subgenre: List[str]
    date_concert: datetime
    lieu_ville: str
    lieu_lat: float
    lieu_lon: float
    popularite_score: int
    source_url: Optional[str] = None

    class Config:
        from_attributes = True # Permet de convertir les objets SQLAlchemy en Pydantic
