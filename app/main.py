from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .auth import router as auth_router
from .db import get_db
from .errors import ServiceError
from .genie.routes import router as genie_router
from .mcp_server import build_app, build_server
from .middleware import RequestLog
from .models import Dish, Restaurant
from .seed import seed
from .shop import router as shop_router


STATIC = Path(__file__).resolve().parent.parent / "static"

mcp = build_server()
mcp_app = build_app(mcp)


@asynccontextmanager
async def lifespan(app: FastAPI):
    seed()
    # A mounted app does not get its own lifespan, so MCP is started here.
    async with mcp.session_manager.run():
        yield


app = FastAPI(title="Twiggy Genie", lifespan=lifespan)
app.add_middleware(RequestLog)
app.include_router(auth_router)
app.include_router(shop_router)
app.include_router(genie_router)


@app.exception_handler(ServiceError)
def service_error(request: Request, error: ServiceError):
    status = 404 if error.code == "NOT_FOUND" else 409
    return JSONResponse(error.as_dict(), status_code=status)


@app.get("/health")
def health(db: Session = Depends(get_db)):
    count = lambda model: db.scalar(select(func.count()).select_from(model))
    return {"status": "ok", "restaurants": count(Restaurant), "dishes": count(Dish)}


@app.get("/", include_in_schema=False)
def home():
    return FileResponse(STATIC / "index.html")


app.mount("/static", StaticFiles(directory=STATIC), name="static")

# Last, so it only gets what no route above matched. Serves /mcp.
app.mount("/", mcp_app)
