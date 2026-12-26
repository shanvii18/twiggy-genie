from concurrent.futures import ThreadPoolExecutor

from app import services
from app.db import SessionLocal
from app.errors import ServiceError
from app.models import User

from .helpers import add, dish, order, place, preview


def code(response):
    return response.json()["code"]


def test_preview_then_place(client, new_user):
    user = new_user()
    add(client, user, "D0001", 2)
    seen = preview(client, user).json()
    assert seen["total"] == 686 and seen["address"] and seen["warnings"] == []
    placed = place(client, user, seen["confirmation_id"]).json()
    assert (placed["total"], placed["status"], placed["items"][0]["quantity"]) == (686, "PLACED", 2)
    assert client.get("/api/cart", headers=user).json()["items"] == []


def test_empty_cart(client, new_user):
    assert code(preview(client, new_user())) == "CART_EMPTY"


def test_confirmation_cannot_be_faked_reused_or_shared(client, new_user):
    user, other = new_user(), new_user()
    add(client, user, "D0001")
    add(client, other, "D0001")
    cid = preview(client, user).json()["confirmation_id"]
    assert code(place(client, user, "made-up")) == "CONFIRMATION_INVALID"
    assert code(place(client, other, cid)) == "CONFIRMATION_INVALID"
    assert place(client, user, cid).status_code == 201
    assert code(place(client, user, cid)) == "CONFIRMATION_INVALID"


def test_confirmation_expires(client, new_user, clock):
    user = new_user()
    add(client, user, "D0001")
    cid = preview(client, user).json()["confirmation_id"]
    clock(10 * 60)
    assert code(place(client, user, cid)) == "CONFIRMATION_EXPIRED"


def test_cart_or_address_change_voids_confirmation(client, new_user):
    user = new_user()
    add(client, user, "D0001")
    cid = preview(client, user).json()["confirmation_id"]
    add(client, user, "D0001", 2)
    assert code(place(client, user, cid)) == "CART_CHANGED"
    cid = preview(client, user).json()["confirmation_id"]
    client.patch("/api/profile", json={"address": "221B Baker Street"}, headers=user)
    assert code(place(client, user, cid)) == "CART_CHANGED"


def test_profile_change_after_preview_is_checked(client, new_user):
    nutty = dish(where=lambda d: "tree_nut" in d["allergens"])
    user = new_user()
    add(client, user, nutty["id"])
    cid = preview(client, user).json()["confirmation_id"]
    client.patch("/api/profile", json={"allergens": ["tree_nut"]}, headers=user)
    assert code(place(client, user, cid)) == "ALLERGEN_BLOCKED"


def test_over_budget_needs_a_second_yes(client, new_user):
    user = new_user(budget=100)
    add(client, user, "D0001")
    seen = preview(client, user).json()
    assert seen["needs_extra_confirmation"] and seen["warnings"]
    assert code(place(client, user, seen["confirmation_id"])) == "EXTRA_CONFIRMATION_REQUIRED"
    # The refusal did not use up the confirmation.
    assert place(client, user, seen["confirmation_id"], extra=True).status_code == 201


def test_2000_passes_2001_asks():
    user = User(budget=None)
    assert services._big_order_warnings(user, 2000) == []
    assert services._big_order_warnings(user, 2001)


def test_parallel_place_makes_one_order(client, new_user):
    user = new_user()
    add(client, user, "D0001")
    cid = preview(client, user).json()["confirmation_id"]
    user_id = client.get("/api/profile", headers=user).json()["id"]

    def attempt(_):
        with SessionLocal() as db:
            try:
                return services.place_order(db, db.get(User, user_id), cid).order_id
            except ServiceError as error:
                return error.code

    with ThreadPoolExecutor(2) as pool:
        results = list(pool.map(attempt, range(2)))
    assert sum(isinstance(r, int) for r in results) == 1, results


def test_another_users_order_is_404(client, new_user):
    owner, stranger = new_user(), new_user()
    oid = order(client, owner)["order_id"]
    for response in (
        client.get(f"/api/orders/{oid}", headers=stranger),
        client.post(f"/api/orders/{oid}/cancel", headers=stranger),
    ):
        assert response.status_code == 404 and code(response) == "NOT_FOUND"
    assert client.get(f"/api/orders/{oid}", headers=owner).json()["status"] == "PLACED"


def test_status_changes_with_time(client, new_user, clock):
    user = new_user()
    oid = order(client, user)["order_id"]
    seen = []
    for _ in range(6):
        seen.append(client.get(f"/api/orders/{oid}", headers=user).json()["status"])
        clock(25)
    assert seen == ["PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED", "DELIVERED"]


def test_cancel_only_while_placed_or_accepted(client, new_user, clock):
    user = new_user()
    for wait, allowed in ((0, True), (25, True), (50, False), (75, False), (100, False)):
        oid = order(client, user)["order_id"]
        clock(wait)
        r = client.post(f"/api/orders/{oid}/cancel", headers=user)
        if allowed:
            assert r.json()["status"] == "CANCELLED", r.text
            clock(200)  # it stays cancelled
            assert client.get(f"/api/orders/{oid}", headers=user).json()["status"] == "CANCELLED"
            again = client.post(f"/api/orders/{oid}/cancel", headers=user)
            assert code(again) == "CANNOT_CANCEL"
        else:
            assert r.status_code == 409 and code(r) == "CANNOT_CANCEL"


def test_usual_is_the_most_frequent_order_of_this_user_only(client, new_user):
    user, other = new_user(), new_user()
    assert client.get("/api/usual", headers=user).json() == []
    for dish_id in ("D0001", "D0001", "D0002"):
        order(client, user, dish_id)
    assert [i["dish_id"] for i in client.get("/api/usual", headers=user).json()] == ["D0001"]
    assert client.get("/api/usual", headers=other).json() == []
