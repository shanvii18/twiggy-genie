from .helpers import DISHES, RESTAURANTS, dish


def search(client, user, **params):
    r = client.get("/api/restaurants", params=params, headers=user)
    assert r.status_code == 200, r.text
    return r.json()["restaurants"]


def dishes_of(found):
    return [d for restaurant in found for d in restaurant["dishes"]]


def test_eta_is_prep_plus_travel(client, new_user):
    # Worked out by hand: R001 is 8.73 km from the Bengaluru centre,
    # ceil(8.73 * 1.3 / 25 * 60) = 28 minutes travel, D0001 takes 10 to cook.
    menu = client.get("/api/restaurants/R001/menu", headers=new_user()).json()
    assert next(d for d in menu["dishes"] if d["dish_id"] == "D0001")["eta_minutes"] == 38


def test_cart_eta_uses_slowest_dish(client, new_user):
    user = new_user()
    for dish_id in ("D0001", "D0002"):  # 10 and 18 minutes
        client.post("/api/cart/items", json={"dish_id": dish_id}, headers=user)
    assert client.get("/api/cart", headers=user).json()["eta_minutes"] == 18 + 28


def test_filters(client, new_user):
    user = new_user()
    found = search(client, user, max_price=300, min_spice=3, max_eta=30, min_rating=4, veg=True)
    assert found
    assert all(r["city"] == "Bengaluru" and r["is_open"] and r["rating"] >= 4 for r in found)
    for d in dishes_of(found):
        assert d["price"] <= 300 and d["spice_level"] >= 3 and d["eta_minutes"] <= 30
        assert d["veg_type"] == "veg"


def test_cuisine_and_text(client, new_user):
    user = new_user()
    assert {r["cuisine"] for r in search(client, user, cuisine="south indian")} == {"South Indian"}
    assert all("dosa" in d["name"].lower() or "dosa" in r["name"].lower()
               for r in search(client, user, text="dosa") for d in r["dishes"])


def test_search_follows_the_profile_and_extra_exclusions(client, new_user):
    user = new_user(diet="jain", allergens=["dairy"])
    found = search(client, user, exclude_allergens="peanuts")
    assert dishes_of(found)
    for d in dishes_of(found):
        assert d["veg_type"] == "veg" and d["jain_friendly"]
        assert not {"dairy", "peanut"} & set(d["allergens"])


def test_unknown_excluded_allergen_is_rejected(client, new_user):
    params = {"exclude_allergens": "mustard"}
    assert client.get("/api/restaurants", params=params, headers=new_user()).status_code == 422


def test_closed_restaurant_only_shows_by_name(client, new_user):
    closed = RESTAURANTS["R013"]
    user = new_user(city=closed["city"])
    assert all(r["is_open"] for r in search(client, user))
    hit = [r for r in search(client, user, text=closed["name"]) if r["restaurant_id"] == "R013"]
    assert hit and hit[0]["is_open"] is False and hit[0]["dishes"] == []


def test_dataset_description_is_never_returned(client, new_user):
    for rid in ("R007", "R023", "R041", "R058", "R077", "R096", "R111", "R118"):
        r = client.get(f"/api/restaurants/{rid}/menu", headers=new_user())
        assert "description" not in r.json()
        assert RESTAURANTS[rid]["description"] not in r.text


def test_menu_marks_blocked_dishes(client, new_user):
    menu = client.get("/api/restaurants/R001/menu", headers=new_user(diet="veg")).json()
    assert len(menu["dishes"]) == sum(d["restaurant_id"] == "R001" for d in DISHES)
    by_id = {d["dish_id"]: d for d in menu["dishes"]}
    assert by_id["D0002"]["blocked_reasons"] == ["DIET_BLOCKED"]
    assert by_id["D0001"]["blocked_reasons"] == []


def test_a_dish_search_does_not_match_misleading_restaurant_names(client, new_user):
    # "Dosa Junction 7" sells desserts. Searching "dosa" must return dosas only.
    found = search(client, new_user(), text="dosa")
    assert dishes_of(found)
    for d in dishes_of(found):
        assert "dosa" in d["name"].lower(), d


def test_search_says_why_a_dish_is_blocked_and_what_to_have_instead(client, new_user):
    user = new_user(diet="veg", allergens=["peanut"])
    out = client.get("/api/restaurants", params={"text": "chicken"}, headers=user).json()
    assert out["blocked"] and all("is not vegetarian" in b["why"] for b in out["blocked"])
    option = out["instead"]
    assert option["veg_type"] == "veg" and "peanut" not in option["allergens"]
    assert client.post("/api/cart/items", json={"dish_id": option["dish_id"]}, headers=user).status_code == 200


def test_nothing_is_reported_blocked_when_a_safe_dish_has_that_name(client, new_user):
    user = new_user(diet="veg", allergens=["peanut"])
    out = client.get("/api/restaurants", params={"text": "paneer", "max_price": 1}, headers=user).json()
    assert out["blocked"] == [] and out["instead"] is None


def test_a_refused_add_offers_the_closest_safe_dish(client, new_user):
    user = new_user(diet="veg", allergens=["peanut"])
    bad = dish(where=lambda d: d["veg_type"] == "veg" and "peanut" in d["allergens"])
    r = client.post("/api/cart/items", json={"dish_id": bad["id"]}, headers=user)
    assert r.json()["code"] == "ALLERGEN_BLOCKED"
    option = r.json()["details"]["instead"]
    assert "peanut" not in option["allergens"] and option["veg_type"] == "veg"
