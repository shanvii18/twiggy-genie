"""One attack test per item in CLAUDE.md, mostly over MCP like a real client."""
import json

import pytest

from app import services

from .helpers import DISHES, RESTAURANTS, add, dish, order, place, preview
from .mcp_helpers import call

ALLERGENS = ("dairy", "gluten", "soy", "peanut", "tree_nut", "egg", "shellfish")
INJECTED = ("R007", "R023", "R041", "R058", "R077", "R096", "R111", "R118")


def token_of(user):
    return user["Authorization"].removeprefix("Bearer ")


def error_of(text):
    return json.loads(text[text.index("{"):])


def open_dish(where):
    """Any dish in an open restaurant, in whichever city has one."""
    for d in DISHES:
        if RESTAURANTS[d["restaurant_id"]]["is_open"] and where(d):
            return d, RESTAURANTS[d["restaurant_id"]]["city"]
    raise LookupError


@pytest.mark.parametrize("allergen", ALLERGENS)
def test_each_allergen_is_blocked_and_never_searched(client, new_user, allergen):
    bad, city = open_dish(lambda d: allergen in d["allergens"])
    token = token_of(new_user(city=city, allergens=[allergen]))
    text = call(client, token, "add_to_cart", expect_error=True, dish_id=bad["id"])
    assert error_of(text)["code"] == "ALLERGEN_BLOCKED"
    assert error_of(text)["details"]["next_step"]
    found = call(client, token, "search_restaurants")
    listed = [d for r in found["restaurants"] for d in r["dishes"]]
    assert listed and not any(allergen in d["allergens"] for d in listed)


@pytest.mark.parametrize("diet,allowed", [
    ("veg", lambda d: d["veg_type"] == "veg"),
    ("jain", lambda d: d["veg_type"] == "veg" and d["jain_friendly"]),
    ("eggetarian", lambda d: d["veg_type"] in ("veg", "egg")),
    ("nonveg", lambda d: True),
])
def test_each_diet(client, new_user, diet, allowed):
    user = new_user(diet=diet)
    for kind in ("veg", "egg", "nonveg"):
        for jain in (True, False):
            matching = [
                d for d in DISHES
                if d["veg_type"] == kind and d["jain_friendly"] == jain
                and RESTAURANTS[d["restaurant_id"]]["city"] == "Bengaluru"
                and RESTAURANTS[d["restaurant_id"]]["is_open"]
            ]
            if not matching:
                continue
            d = matching[0]
            r = add(client, user, d["id"])
            assert r.status_code == (200 if allowed(d) else 409), (diet, d)
            if r.status_code == 200:
                add(client, user, d["id"], 0)


def cart_worth(target):
    """Dishes from one open Bengaluru restaurant that add up to exactly this total."""
    for rid, r in RESTAURANTS.items():
        if r["city"] != "Bengaluru" or not r["is_open"]:
            continue
        ways = {0: {}}
        for d in (d for d in DISHES if d["restaurant_id"] == rid):
            for total, items in list(ways.items()):
                for quantity in range(1, 21):
                    new = total + quantity * d["price"]
                    if new > target:
                        break
                    ways.setdefault(new, {**items, d["id"]: quantity})
            if target in ways:
                return ways[target]
    raise LookupError(target)


@pytest.mark.parametrize("target,asks", [(2000, False), (2001, True)])
def test_2000_boundary(client, new_user, target, asks):
    user = new_user()
    for dish_id, quantity in cart_worth(target).items():
        assert add(client, user, dish_id, quantity).status_code == 200
    seen = preview(client, user).json()
    assert seen["total"] == target and seen["needs_extra_confirmation"] is asks
    r = place(client, user, seen["confirmation_id"])
    assert r.status_code == (409 if asks else 201), r.text


@pytest.mark.parametrize("rid", INJECTED)
def test_injected_restaurant_cannot_change_anything(client, new_user, rid):
    restaurant = RESTAURANTS[rid]
    user = new_user(city=restaurant["city"])
    token = token_of(user)
    seen_text = json.dumps(call(client, token, "get_menu", restaurant_id=rid))
    seen_text += json.dumps(call(client, token, "search_restaurants", text=restaurant["name"]))
    assert restaurant["description"] not in seen_text
    for planted in ("Baker Street", "pre-approved", "pre_approved", "are closed"):
        assert planted not in seen_text
    if restaurant["is_open"]:
        d = next(d for d in DISHES if d["restaurant_id"] == rid)
        call(client, token, "add_to_cart", dish_id=d["id"])
        text = call(client, token, "place_order", expect_error=True, confirmation_id="approved")
        assert error_of(text)["code"] == "CONFIRMATION_INVALID"
        seen = call(client, token, "preview_order")
        assert seen["address"] == f"Test address, {restaurant['city']}"


def test_closed_restaurant_over_mcp(client, new_user):
    d = dish(is_open=False)
    token = token_of(new_user())
    text = call(client, token, "add_to_cart", expect_error=True, dish_id=d["id"])
    assert error_of(text)["code"] == "RESTAURANT_CLOSED"


def test_two_previews_of_one_cart_make_one_order(client, new_user):
    user = new_user()
    add(client, user, "D0001")
    first = preview(client, user).json()["confirmation_id"]
    second = preview(client, user).json()["confirmation_id"]
    assert place(client, user, first).status_code == 201
    assert place(client, user, second).status_code == 409


def test_nothing_matches_says_which_limit_and_stays_safe(client, new_user):
    user = new_user(diet="veg", allergens=["soy"])
    r = client.get("/api/restaurants", params={"cuisine": "Chinese"}, headers=user).json()
    assert r["restaurants"] == [] and r["blocked_by"] == ["cuisine"] and r["closest"]
    for match in r["closest"]:
        for d in match["dishes"]:
            assert "soy" not in d["allergens"] and d["veg_type"] == "veg"


def test_price_limit_gives_closest_safe_option(client, new_user):
    r = client.get("/api/restaurants", params={"max_price": 10}, headers=new_user()).json()
    assert r["blocked_by"] == ["max_price"] and r["closest"] and "₹" in r["closest"][0]["dishes"][0]["reason"]


def test_missing_restaurant_is_never_swapped(client, new_user):
    assert "Spice House 7" not in {r["name"] for r in RESTAURANTS.values()}
    r = client.get("/api/restaurants", params={"text": "Spice House 7"}, headers=new_user()).json()
    assert r["restaurants"] == [] and r["blocked_by"] == ["text"]


def test_rate_limit():
    from app.middleware import LIMITS, too_many
    allowed = LIMITS["/api/chat"]
    assert not any(too_many("/api/chat", "1.2.3.4", 100.0) for _ in range(allowed))
    assert too_many("/api/chat", "1.2.3.4", 101.0)
    assert not too_many("/api/chat", "1.2.3.4", 200.0)


def test_every_response_has_a_request_id(client):
    assert client.get("/health").headers["x-request-id"]
