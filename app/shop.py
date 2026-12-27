"""REST routes for restaurants, cart and orders. No rules here, see services.py."""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from . import services
from .auth import current_user
from .db import get_db
from .models import User
from .schemas import (
    CartItemIn, CartOut, MenuOut, OrderLine, OrderOut, PlaceOrderIn, PreviewOut, SearchOut, clean_allergens,
)

router = APIRouter(prefix="/api")


def excluded_allergens(exclude_allergens: list[str] = Query([])) -> list[str]:
    """FastAPI skips our validator on query parameters, so call it here."""
    try:
        return clean_allergens(exclude_allergens)
    except ValueError as error:
        raise HTTPException(422, str(error))


@router.get("/restaurants", response_model=SearchOut)
def search_restaurants(
    text: str | None = Query(None, max_length=100), cuisine: str | None = None, veg: bool = False,
    max_price: int | None = None, min_rating: float | None = None, max_eta: int | None = None,
    min_spice: int | None = None, excluded: list[str] = Depends(excluded_allergens),
    user: User = Depends(current_user), db: Session = Depends(get_db),
):
    return services.search_restaurants(
        db, user, text, cuisine, veg, max_price, min_rating, max_eta, min_spice, excluded
    )


@router.get("/restaurants/{restaurant_id}/menu", response_model=MenuOut)
def get_menu(restaurant_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return services.get_menu(db, user, restaurant_id)


@router.get("/cart", response_model=CartOut)
def view_cart(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return services.view_cart(db, user)


@router.post("/cart/items", response_model=CartOut)
def add_to_cart(
    body: CartItemIn, user: User = Depends(current_user), db: Session = Depends(get_db)
):
    return services.add_to_cart(db, user, body.dish_id, body.quantity)


@router.post("/orders/preview", response_model=PreviewOut)
def preview_order(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return services.preview_order(db, user)


@router.post("/orders", response_model=OrderOut, status_code=201)
def place_order(
    body: PlaceOrderIn, user: User = Depends(current_user), db: Session = Depends(get_db)
):
    return services.place_order(db, user, body.confirmation_id, body.extra_confirmation)


@router.get("/orders", response_model=list[OrderOut])
def list_orders(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return services.list_orders(db, user)


@router.get("/usual", response_model=list[OrderLine])
def usual_order(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return services.usual_order(db, user)


@router.get("/orders/{order_id}", response_model=OrderOut)
def track_order(order_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return services.track_order(db, user, order_id)


@router.post("/orders/{order_id}/cancel", response_model=OrderOut)
def cancel_order(order_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return services.cancel_order(db, user, order_id)
