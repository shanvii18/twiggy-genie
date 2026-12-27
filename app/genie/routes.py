"""REST routes for the Genie web page: demo login, chat over SSE and order tracking."""
import asyncio
import json
import secrets

from fastapi import APIRouter, Depends, Request
from fastapi.security import HTTPAuthorizationCredentials
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from .. import services
from ..auth import bearer, current_user
from ..config import LLM_PROVIDER
from ..db import SessionLocal, get_db
from ..models import Conversation, User
from ..schemas import CITY_CENTRES, OrderOut, PlaceOrderIn, TokenOut
from ..security import create_token
from .agent import load_state, run_turn, save_state
from .basic import BasicLLM
from .llm import GeminiLLM

router = APIRouter(prefix="/api")
llm = GeminiLLM() if LLM_PROVIDER == "gemini" else BasicLLM()

DEMO_PROFILE = {
    "city": "Bengaluru", "diet": "veg", "allergens": ["peanut"], "budget": 500,
    "address": "Flat 4, 12 MG Road, Bengaluru",
}


class ChatIn(BaseModel):
    message: str = Field(min_length=1, max_length=500)


@router.post("/demo", response_model=TokenOut)
def demo(db: Session = Depends(get_db)):
    """A fresh, ready user for the "Try demo" button. Each click gets its own."""
    lat, lng = CITY_CENTRES[DEMO_PROFILE["city"]]
    user = User(email=f"demo-{secrets.token_hex(12)}@demo.invalid", lat=lat, lng=lng, **DEMO_PROFILE)
    db.add(user)
    db.commit()
    return TokenOut(token=create_token(user.id))


@router.get("/config")
def config():
    return {"mode": "ai" if LLM_PROVIDER == "gemini" else "basic"}


def _sse(event: dict) -> str:
    return f"data: {json.dumps(event, ensure_ascii=False)}\n\n"


@router.post("/chat")
def chat(
    body: ChatIn, request: Request, user: User = Depends(current_user),
    creds: HTTPAuthorizationCredentials = Depends(bearer),
):
    user_id = user.id

    async def events():
        # The stream outlives the request's session, so it opens its own.
        with SessionLocal() as db:
            try:
                turn = run_turn(
                    request.app, db, llm, db.get(User, user_id), creds.credentials, body.message
                )
                async for event in turn:
                    yield _sse(event)
            except Exception:
                services.logger.exception("chat failed")
                yield _sse({"type": "error", "text": "Something went wrong. Please try again."})

    return StreamingResponse(events(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@router.post("/chat/confirm", response_model=OrderOut, status_code=201)
def confirm_order(
    body: PlaceOrderIn, user: User = Depends(current_user), db: Session = Depends(get_db)
):
    """The receipt's "Yes" button. A click is the user's own yes, so no model is needed."""
    order = services.place_order(db, user, body.confirmation_id, body.extra_confirmation)
    state = load_state(db, user)
    state.update(pending=None, cart=None, last_order_id=order.order_id, max_total=None, max_minutes=None)
    save_state(db, user.id, state)
    return order


@router.get("/chat")
def chat_history(user: User = Depends(current_user), db: Session = Depends(get_db)):
    state = load_state(db, user)
    return {"history": state["history"], "last_order_id": state["last_order_id"]}


@router.delete("/chat", status_code=204)
def reset_chat(user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Start over: forget the chat and empty the cart. Placed orders are kept."""
    for item in services.view_cart(db, user).items:
        services.add_to_cart(db, user, item.dish_id, 0)
    row = db.get(Conversation, user.id)
    if row:
        db.delete(row)
        db.commit()


@router.get("/orders/{order_id}/stream")
def follow_order(order_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Send each new status of the order until it is delivered or cancelled."""
    services.track_order(db, user, order_id)  # 404 before the stream starts
    user_id = user.id

    async def events():
        last = None
        while True:
            with SessionLocal() as session:
                order = services.track_order(session, session.get(User, user_id), order_id)
            if order.status != last:
                last = order.status
                yield _sse({"type": "order", "order": order.model_dump(mode="json")})
            if order.status in ("DELIVERED", "CANCELLED"):
                return
            await asyncio.sleep(2)

    return StreamingResponse(events(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})
