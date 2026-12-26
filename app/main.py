from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Request
from fastapi.responses import JSONResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .auth import router as auth_router
from .db import get_db
from .errors import ServiceError
from .models import Dish, Restaurant
from .seed import seed
from .shop import router as shop_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    seed()
    yield


app = FastAPI(title="Twiggy Genie", lifespan=lifespan)
app.include_router(auth_router)
app.include_router(shop_router)


@app.exception_handler(ServiceError)
def service_error(request: Request, error: ServiceError):
    status = 404 if error.code == "NOT_FOUND" else 409
    return JSONResponse(error.as_dict(), status_code=status)


@app.get("/health")
def health(db: Session = Depends(get_db)):
    count = lambda model: db.scalar(select(func.count()).select_from(model))
    return {"status": "ok", "restaurants": count(Restaurant), "dishes": count(Dish)}
