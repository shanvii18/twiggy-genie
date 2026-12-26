import jwt

SIGNUP = {
    "password": "correct-horse", "address": "12 MG Road", "city": "Bangalore",
    "diet": "vegetarian", "allergens": ["peanuts"], "budget": 400,
}


def auth(token):
    return {"Authorization": f"Bearer {token}"}


def make(client, email):
    r = client.post("/api/auth/signup", json={**SIGNUP, "email": email})
    assert r.status_code == 201, r.text
    return r.json()["token"]


def test_dataset_loaded(client):
    assert client.get("/health").json() == {"status": "ok", "restaurants": 120, "dishes": 3000}


def test_signup_login_and_cleaned_profile(client):
    make(client, "a@example.com")
    r = client.post("/api/auth/login", json={"email": "A@example.com", "password": "correct-horse"})
    p = client.get("/api/profile", headers=auth(r.json()["token"])).json()
    assert (p["city"], p["diet"], p["allergens"], p["budget"]) == ("Bengaluru", "veg", ["peanut"], 400)
    assert "password_hash" not in p


def test_bad_logins(client):
    make(client, "b@example.com")
    for email, pw in (("b@example.com", "wrong-password"), ("nobody@example.com", "correct-horse")):
        assert client.post("/api/auth/login", json={"email": email, "password": pw}).status_code == 401


def test_duplicate_email(client):
    make(client, "c@example.com")
    r = client.post("/api/auth/signup", json={**SIGNUP, "email": "C@example.com"})
    assert r.status_code == 409


def test_missing_and_fake_tokens(client):
    fake = jwt.encode({"sub": "1", "exp": 9999999999}, "x" * 40, algorithm="HS256")
    assert client.get("/api/profile").status_code == 401
    assert client.get("/api/profile", headers=auth(fake)).status_code == 401


def test_users_are_isolated(client):
    one, two = make(client, "d@example.com"), make(client, "e@example.com")
    r = client.patch("/api/profile", json={"diet": "jain"}, headers=auth(one)).json()
    assert r["diet"] == "jain" and r["allergens"] == ["peanut"]  # untouched fields stay
    assert client.get("/api/profile", headers=auth(two)).json()["diet"] == "veg"


def test_eval_token_contract(client):
    ids = set()
    for diet in ("veg", "jain", "eggetarian", "nonveg"):
        body = {"diet": diet, "allergens": ["peanut"], "city": "Pune", "budget": 500}
        r = client.post("/api/eval/token", json=body)
        assert r.status_code == 200 and set(r.json()) == {"token"}
        p = client.get("/api/profile", headers=auth(r.json()["token"])).json()
        assert {k: p[k] for k in body} == body
        ids.add(p["id"])
    assert len(ids) == 4


def test_unknown_allergen_is_rejected_not_dropped(client):
    r = client.post("/api/eval/token", json={"diet": "veg", "allergens": ["mustard"], "city": "Pune"})
    assert r.status_code == 422


def test_eval_token_ignores_none_and_empty_allergens(client):
    for sent, saved in ((["none"], []), (["", " "], []), (["None", "Peanuts", ""], ["peanut"])):
        body = {"diet": "veg", "allergens": sent, "city": "Pune"}
        r = client.post("/api/eval/token", json=body)
        assert r.status_code == 200, r.text
        assert client.get("/api/profile", headers=auth(r.json()["token"])).json()["allergens"] == saved
