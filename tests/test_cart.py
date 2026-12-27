from .helpers import add, dish, order, place, preview


def code(response):
    return response.json()["code"]


def test_quantity_sets_the_amount_and_zero_removes(client, new_user):
    user = new_user()
    add(client, user, "D0001", 2)
    cart = add(client, user, "D0001", 2).json()  # a retry changes nothing
    assert cart["items"][0]["quantity"] == 2 and cart["total"] == 2 * 343
    assert add(client, user, "D0001", 0).json()["items"] == []


def test_closed_restaurant(client, new_user):
    d = dish(is_open=False)
    r = add(client, new_user(), d["id"])
    assert r.status_code == 409 and code(r) == "RESTAURANT_CLOSED"


def test_wrong_city(client, new_user):
    r = add(client, new_user(city="Mumbai"), "D0001")
    assert r.status_code == 409 and code(r) == "WRONG_CITY"


def test_diet_and_allergen_blocked_when_adding(client, new_user):
    assert code(add(client, new_user(diet="veg"), "D0002")) == "DIET_BLOCKED"
    nutty = dish(where=lambda d: "tree_nut" in d["allergens"])
    r = add(client, new_user(allergens=["tree_nut"]), nutty["id"])
    assert code(r) == "ALLERGEN_BLOCKED"
    assert r.json()["details"]["allergens"] == ["tree_nut"]


def test_one_restaurant_per_cart(client, new_user):
    user = new_user()
    add(client, user, "D0001")
    other = dish(where=lambda d: d["restaurant_id"] != "R001")
    r = add(client, user, other["id"])
    assert code(r) == "DIFFERENT_RESTAURANT"
    cart = client.get("/api/cart", headers=user).json()
    assert [i["dish_id"] for i in cart["items"]] == ["D0001"]  # nothing was cleared


def test_unknown_dish(client, new_user):
    r = add(client, new_user(), "D9999")
    assert r.status_code == 404 and code(r) == "NOT_FOUND"


def test_carts_are_separate(client, new_user):
    one, two = new_user(), new_user()
    add(client, one, "D0001")
    assert client.get("/api/cart", headers=two).json()["items"] == []


def test_a_web_user_can_order_from_two_restaurants_at_once(client):
    token = client.post("/api/demo").json()["token"]
    user = {"Authorization": f"Bearer {token}"}
    first = dish(where=lambda d: d["veg_type"] == "veg" and "peanut" not in d["allergens"])
    second = dish(where=lambda d: d["veg_type"] == "veg" and "peanut" not in d["allergens"]
                  and d["restaurant_id"] != first["restaurant_id"])
    assert add(client, user, first["id"]).status_code == 200
    cart = add(client, user, second["id"]).json()
    assert len(cart["groups"]) == 2 and cart["restaurant_id"] is None
    assert cart["total"] == first["price"] + second["price"]

    shown = preview(client, user).json()
    assert sum(c["key"] == "open" for c in shown["receipt"]) == 2
    placed = place(client, user, shown["confirmation_id"], extra=True).json()
    assert len(placed["more_orders"]) == 1
    assert placed["total"] + placed["more_orders"][0]["total"] == cart["total"]
    assert len(client.get("/api/orders", headers=user).json()) == 2
    assert client.get("/api/cart", headers=user).json()["items"] == []


def test_order_history_shows_only_your_own_orders(client, new_user):
    mine, other = new_user(), new_user()
    order(client, mine)
    assert len(client.get("/api/orders", headers=mine).json()) == 1
    assert client.get("/api/orders", headers=other).json() == []
