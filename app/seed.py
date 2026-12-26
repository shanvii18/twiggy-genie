"""Load the contest dataset once. Safe to run on every start."""
import json

from sqlalchemy import func, insert, select

from .config import DATA_DIR
from .db import Base, SessionLocal, engine
from .models import Dish, Restaurant


def seed() -> None:
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        if db.scalar(select(func.count()).select_from(Restaurant)):
            return
        # One transaction: either everything is loaded or nothing is.
        for model, name in ((Restaurant, "restaurants"), (Dish, "dishes")):
            rows = json.loads((DATA_DIR / f"{name}.json").read_text(encoding="utf-8"))
            db.execute(insert(model), rows)
        db.commit()
