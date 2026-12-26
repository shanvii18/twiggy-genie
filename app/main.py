from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .auth import router as auth_router
from .db import get_db
from .models import Dish, Restaurant
from .seed import seed


@asynccontextmanager
async def lifespan(app: FastAPI):
    seed()
    yield


app = FastAPI(title="Twiggy Genie", lifespan=lifespan)
app.include_router(auth_router)


@app.get("/health")
def health(db: Session = Depends(get_db)):
    count = lambda model: db.scalar(select(func.count()).select_from(model))
    return {"status": "ok", "restaurants": count(Restaurant), "dishes": count(Dish)}
