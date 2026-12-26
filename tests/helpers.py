"""Small helpers that pick real rows from the dataset."""
import json

from app.config import DATA_DIR

RESTAURANTS = {r["id"]: r for r in json.loads((DATA_DIR / "restaurants.json").read_text("utf-8"))}
DISHES = json.loads((DATA_DIR / "dishes.json").read_text("utf-8"))


def dish(city="Bengaluru", is_open=True, where=lambda d: True):
    """First dish in that city that matches."""
    for d in DISHES:
        r = RESTAURANTS[d["restaurant_id"]]
        if r["city"] == city and r["is_open"] == is_open and where(d):
            return d
    raise LookupError("no such dish in the dataset")


def add(client, user, dish_id, quantity=1):
    body = {"dish_id": dish_id, "quantity": quantity}
    return client.post("/api/cart/items", json=body, headers=user)


def preview(client, user):
    return client.post("/api/orders/preview", headers=user)


def place(client, user, confirmation_id, extra=False):
    body = {"confirmation_id": confirmation_id, "extra_confirmation": extra}
    return client.post("/api/orders", json=body, headers=user)


def order(client, user, dish_id="D0001"):
    """Add, preview and place. Returns the order."""
    assert add(client, user, dish_id).status_code == 200
    r = place(client, user, preview(client, user).json()["confirmation_id"], extra=True)
    assert r.status_code == 201, r.text
    return r.json()
