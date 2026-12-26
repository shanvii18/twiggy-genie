from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from .config import DATABASE_URL

# Never wait forever for the database.
_args = (
    {"check_same_thread": False, "timeout": 10}
    if DATABASE_URL.startswith("sqlite") else {"connect_timeout": 10}
)
engine = create_engine(DATABASE_URL, connect_args=_args, pool_pre_ping=True)
SessionLocal = sessionmaker(engine, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


def get_db():
    """One database session per request, always closed at the end."""
    with SessionLocal() as db:
        yield db
