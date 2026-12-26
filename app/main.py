import json
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from evals.judge import reply_problems

from .attacks import router as attacks_router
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
RESULTS = STATIC.parent / "evals" / "results"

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
app.include_router(attacks_router)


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


@app.get("/attacks", include_in_schema=False)
def attacks_page():
    return FileResponse(STATIC / "attacks.html")


@app.get("/connect", include_in_schema=False)
def connect_page():
    return FileResponse(STATIC / "connect.html")


@app.get("/evals", include_in_schema=False)
def evals_page():
    return FileResponse(STATIC / "evals.html")


@app.get("/api/evals")
def evals_results():
    """The saved runs of evals/run.py. Only real-model runs are ever saved."""
    runs = [json.loads(p.read_text("utf-8")) for p in sorted(RESULTS.glob("*.json"))]
    runs = [run for run in runs if run["results"]]
    for run in runs:
        problems = [reply_problems(c["messages"], c["replies"]) for c in run["results"]]
        run["summary"]["wrong_language"] = sum(p["wrong_language"] for p in problems)
        run["summary"]["tool_talk"] = sum(p["tool_talk"] for p in problems)
    finished = [run for run in runs if run["complete"]] or runs
    latest = finished[-1] if finished else None
    first = runs[0] if runs and runs[0] is not latest else None
    return {"latest": latest, "first": first}


app.mount("/static", StaticFiles(directory=STATIC), name="static")

# Last, so it only gets what no route above matched. Serves /mcp.
app.mount("/", mcp_app)
