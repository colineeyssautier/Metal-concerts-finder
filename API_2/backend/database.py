from sqlalchemy import create_engine
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker

# 1. Définit l'emplacement de la base de données (un simple fichier local)
SQLALCHEMY_DATABASE_URL = "sqlite:///./concerts.db"

# 2. Crée le moteur de base de données
# Le paramètre check_same_thread est spécifique à SQLite
engine = create_engine(
    SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False}
)

# 3. Crée une session pour interagir avec la base
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# 4. Classe de base pour nos modèles de données
Base = declarative_base()

# Fonction utilitaire pour obtenir une session de base de données
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()