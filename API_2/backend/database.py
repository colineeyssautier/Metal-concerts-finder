import os
from pathlib import Path
from sqlalchemy import create_engine, inspect, text, event
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker

if os.path.exists("/app/data"):
    DB_PATH = "/app/data/concerts.db"
else:
    BACKEND_DIR = Path(__file__).resolve().parent
    DB_PATH = str((BACKEND_DIR / "concerts.db").resolve())

SQLALCHEMY_DATABASE_URL = f"sqlite:///{DB_PATH}"

engine = create_engine(
    SQLALCHEMY_DATABASE_URL, 
    connect_args={
        "check_same_thread": False,
        "timeout": 30  
    }
)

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
    Base.metadata.create_all(bind=engine)  # crée aussi concert_submissions si absente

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
        if "image_url" not in columns:
            connection.execute(text("ALTER TABLE concerts ADD COLUMN image_url VARCHAR"))
        if "lieu_nom" not in columns:
            connection.execute(text("ALTER TABLE concerts ADD COLUMN lieu_nom VARCHAR"))
        if "prix" not in columns:
            connection.execute(text("ALTER TABLE concerts ADD COLUMN prix VARCHAR"))
        connection.execute(text("CREATE INDEX IF NOT EXISTS ix_concerts_source ON concerts (source)"))
        connection.execute(text("CREATE INDEX IF NOT EXISTS ix_concerts_source_url ON concerts (source_url)"))

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
