import os
from sqlalchemy import create_engine, inspect, text, event
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker

# 1. GESTION DU CHEMIN (CRITIQUE POUR FLY.IO)
# On vérifie si le dossier du volume existe (créé par Fly.io via le fly.toml)
if os.path.exists("/app/data"):
    # Chemin absolu vers le volume persistant
    DB_PATH = "/app/data/concerts.db"
else:
    # Chemin local pour tes tests sur Windows
    DB_PATH = "./concerts.db"

SQLALCHEMY_DATABASE_URL = f"sqlite:///{DB_PATH}"

# 2. MOTEUR DE BASE DE DONNÉES SÉCURISÉ
# On ajoute 'timeout=30' pour éviter l'erreur "Database is locked" pendant le scraping
engine = create_engine(
    SQLALCHEMY_DATABASE_URL, 
    connect_args={
        "check_same_thread": False,
        "timeout": 30  # Très important : attend 30s si le scraper écrit
    }
)

# 3. OPTIMISATION PERFORMANCE (MODE WAL)
# On force SQLite en mode WAL (Write-Ahead Logging)
# Cela permet de LIRE (utilisateurs) pendant qu'on ÉCRIT (scraper) sans bloquer
@event.listens_for(engine, "connect")
def set_sqlite_pragma(dbapi_connection, connection_record):
    cursor = dbapi_connection.cursor()
    try:
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.execute("PRAGMA synchronous=NORMAL")
    except Exception:
        pass
    finally:
        cursor.close()

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def ensure_database_schema():
    """Crée les tables manquantes et applique les migrations SQLite légères."""
    Base.metadata.create_all(bind=engine)

    inspector = inspect(engine)
    tables = set(inspector.get_table_names())
    if "concerts" not in tables:
        return

    columns = {column["name"] for column in inspector.get_columns("concerts")}

    with engine.begin() as connection:
        if "source" not in columns:
            connection.execute(text("ALTER TABLE concerts ADD COLUMN source VARCHAR"))
        if "source_url" not in columns:
            connection.execute(text("ALTER TABLE concerts ADD COLUMN source_url VARCHAR"))
        connection.execute(text("CREATE INDEX IF NOT EXISTS ix_concerts_source ON concerts (source)"))
        connection.execute(text("CREATE INDEX IF NOT EXISTS ix_concerts_source_url ON concerts (source_url)"))

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
