from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from app.config import DATABASE_URL

# SQLite needs this flag because FastAPI may use the connection from different threads.
connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}

# The engine is the connection to the database.
# pool_pre_ping checks a connection before using it, because Neon closes idle ones.
engine = create_engine(DATABASE_URL, connect_args=connect_args, pool_pre_ping=True)

# A session is one "conversation" with the database: we read, change, then commit.
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


class Base(DeclarativeBase):
    """Every table class in models.py inherits from this."""


def get_db():
    """Give one session per web request, and always close it afterwards."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
