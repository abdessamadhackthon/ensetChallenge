from sqlalchemy import create_engine, text
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import sessionmaker, declarative_base

SQLALCHEMY_DATABASE_URL = "sqlite:///./stock_system.db"
# If using in-memory for testing, uncomment below:
# SQLALCHEMY_DATABASE_URL = "sqlite:///:memory:"

engine = create_engine(
    SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False}
)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def ensure_company_value_column():
    """Ajoute la colonne company_value si elle manque dans l'ancienne base SQLite."""
    with engine.connect() as conn:
        try:
            conn.execute(text("SELECT company_value FROM financial_status LIMIT 1"))
        except OperationalError:
            try:
                conn.execute(text(
                    "ALTER TABLE financial_status ADD COLUMN company_value FLOAT DEFAULT 100000.0"
                ))
            except OperationalError:
                # Si la table n'existe pas encore, laisser create_all gérer la création.
                pass


