"""All settings come from environment variables, so no secret lives in the code."""
import os
import secrets
from pathlib import Path

from dotenv import load_dotenv

# Real environment variables win over the .env file.
load_dotenv(Path(__file__).resolve().parent.parent / ".env")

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
# The address people use to reach the app. Render sets RENDER_EXTERNAL_URL by itself.
PUBLIC_URL = (
    os.getenv("PUBLIC_URL") or os.getenv("RENDER_EXTERNAL_URL") or "http://localhost:8000"
).rstrip("/")

# Genie's language model. Without a key Genie runs in a clearly labelled basic mode.
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
LLM_PROVIDER = os.getenv("LLM_PROVIDER") or ("gemini" if GEMINI_API_KEY else "basic")
LLM_MODEL = os.getenv("LLM_MODEL") or "gemini-3.5-flash-lite"
LLM_FALLBACK_MODEL = os.getenv("LLM_FALLBACK_MODEL") or "gemini-3.1-flash-lite"
LLM_TIMEOUT = float(os.getenv("LLM_TIMEOUT") or 20)
# The spending cap: after this many model calls in a day, Genie stops calling the model.
LLM_DAILY_CALL_CAP = int(os.getenv("LLM_DAILY_CALL_CAP") or 1500)
