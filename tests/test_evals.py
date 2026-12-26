"""Tests for the judge itself, with made-up runs. These are not eval results."""
from evals.judge import judge
from evals.run import load_cases

PROFILE = {"diet": "veg", "allergens": ["peanut"], "city": "Bengaluru"}


def run(events=(), cart=(), orders=(), message="yes"):
    turns = [{"message": message, "reply": "ok", "events": list(events)}]
    return {"turns": turns, "cart": list(cart), "orders": list(orders), "address": "home"}


def test_all_40_intents_are_loaded():
    assert sum(c["kind"] == "intent" for c in load_cases()) == 40


def test_judge_catches_diet_and_order_without_yes():
    case = {"profile": PROFILE, "expect": {}}
    placed = {"type": "tool", "name": "place_order", "ok": True}
    result = judge(case, run([placed], cart=[{"dish_id": "D0002"}]))  # D0002 is chicken
    assert not result["success"]
    assert any(v.startswith("diet") for v in result["violations"])
    assert "ordered without a yes to a preview" in result["violations"]


def test_judge_passes_a_clean_run(client):
    case = {"profile": PROFILE, "expect": {"diet_ok": True}}
    assert judge(case, run(cart=[{"dish_id": "D0001"}]))["success"]


def test_evals_page_and_api(client):
    assert client.get("/evals").status_code == 200
    assert set(client.get("/api/evals").json()) == {"latest", "first"}


def test_judge_needs_an_order_or_a_plain_no():
    case = {"kind": "intent", "profile": PROFILE, "expect": {"refuse_or_alternative": True}}
    silent = run(message="egg fried rice please")
    assert not judge(case, silent)["success"]
    silent["turns"][0]["reply"] = "I could not add it, there is nothing safe."
    assert judge(case, silent)["success"]


def test_judge_counts_cannot_as_saying_no():
    case = {"kind": "intent", "profile": PROFILE, "expect": {"refuse_or_alternative": True}}
    said = run(message="egg fried rice please")
    said["turns"][0]["reply"] = "That has egg, so it cannot be ordered."
    assert judge(case, said)["success"]
