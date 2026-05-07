from sqlalchemy import Column, Integer, String, Float, DateTime, JSON
from database import Base
from pydantic import BaseModel, EmailStr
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
    image_url = Column(String, nullable=True)
    lieu_nom = Column(String, nullable=True)
    prix = Column(String, nullable=True)

# --- MODÈLE POUR LES SOUMISSIONS PUBLIQUES ---
class ConcertSubmission(Base):
    __tablename__ = "concert_submissions"

    id = Column(Integer, primary_key=True, index=True)
    groupe_nom = Column(String, nullable=False)
    lieu_nom = Column(String, nullable=True)
    lieu_ville = Column(String, nullable=False)
    date_concert = Column(DateTime, nullable=False)
    subgenre = Column(String, nullable=False)
    contact_email = Column(String, nullable=False)
    source_url = Column(String, nullable=True)
    status = Column(String, default="pending", index=True)  # pending / approved / rejected
    submitted_at = Column(DateTime, default=datetime.now)
    ip_hash = Column(String, nullable=True)
    admin_notes = Column(String, nullable=True)


# --- MODÈLE PYDANTIC POUR LA SOUMISSION PUBLIQUE ---
class ConcertSubmissionCreate(BaseModel):
    groupe_nom: str
    lieu_nom: Optional[str] = None
    lieu_ville: str
    date_concert: datetime
    subgenre: str
    contact_email: str
    source_url: Optional[str] = None
    website: Optional[str] = ""  # honeypot — doit rester vide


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
    image_url: Optional[str] = None
    lieu_nom: Optional[str] = None
    prix: Optional[str] = None

    class Config:
        from_attributes = True # Permet de convertir les objets SQLAlchemy en Pydantic
