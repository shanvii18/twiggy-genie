"""All settings come from environment variables, so no secret lives in the code."""
import os
import secrets
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent.parent / "data"


def _database_url() -> str:
    url = os.getenv("DATABASE_URL") or "sqlite:///./twiggy.db"
    # Hosts hand out postgres:// or postgresql://, SQLAlchemy needs the driver name.
    for prefix in ("postgres://", "postgresql://"):
        if url.startswith(prefix):
            return "postgresql+psycopg://" + url[len(prefix):]
    return url


DATABASE_URL = _database_url()
JWT_SECRET = os.getenv("JWT_SECRET")
if not JWT_SECRET:
    if not DATABASE_URL.startswith("sqlite"):
        raise RuntimeError("Set JWT_SECRET when using a real database")
    # Local development only: tokens stop working after a restart.
    JWT_SECRET = secrets.token_hex(32)
TOKEN_DAYS = 7
