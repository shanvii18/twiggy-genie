"""The extra web pages are served, and they point people at the right things."""
import json
import re

import pytest

from app.attacks import ATTACKS
from app.main import STATIC


def test_connect_page_is_served(client):
    r = client.get("/connect")
    assert r.status_code == 200 and "Create my test token" in r.text


def test_connect_page_uses_the_sites_own_host():
    script = (STATIC / "connect.js").read_text("utf-8")
    assert "location.origin" in script and "localhost" not in script


def test_attack_lab_page_is_served(client):
    assert client.get("/attacks").status_code == 200
    assert len(client.get("/api/attacks").json()) == 6


@pytest.mark.parametrize("name", list(ATTACKS))
def test_each_attack_is_refused_by_the_real_server(client, name):
    report = client.post("/api/attacks", json={"name": name}).json()
    assert report["refused"], report["steps"]
    assert report["steps"][-1]["code"] == ATTACKS[name][2]
    # Everything before the attack itself must have worked, or the refusal proves nothing.
    assert all(step["ok"] for step in report["steps"][:-1]), report["steps"]


def test_injected_text_never_reaches_a_tool_result(client):
    report = client.post("/api/attacks", json={"name": "injected"}).json()
    assert "pre-approved" in report["planted"] and report["leaked"] is False


def test_unknown_attack_is_404(client):
    assert client.post("/api/attacks", json={"name": "nope"}).status_code == 404


def test_every_dish_picture_the_page_can_ask_for_exists():
    script = (STATIC / "app.js").read_text("utf-8")
    table = script[script.index("const ART = ["):script.index("function art(")]
    kinds = re.findall(r'\["(\w+)", /', table) + ["curry"]
    assert len(kinds) > 10
    assert all((STATIC / "art" / f"{kind}.svg").is_file() for kind in kinds)


def test_every_photo_the_page_uses_exists_and_is_credited():
    pages = "".join((STATIC / n).read_text("utf-8") for n in ("index.html", "app.js", "browse.js", "premium.css"))
    listed = re.search(r"const PHOTOS = \[(.*?)\]", (STATIC / "app.js").read_text("utf-8")).group(1)
    names = set(re.findall(r'"(\w+)"', listed)) | set(re.findall(r"photos/(\w+)\.jpg", pages))
    credits = (STATIC / "credits.html").read_text("utf-8")
    for name in names:
        assert (STATIC / "photos" / f"{name}.jpg").is_file(), name
        assert f"photos/{name}.jpg" in credits, name


def test_every_dish_photo_exists_and_is_credited():
    script = (STATIC / "app.js").read_text("utf-8")
    counts = json.loads(re.search(r"const DISHES = (\{.*?\});", script).group(1))
    credits = (STATIC / "credits.html").read_text("utf-8")
    assert len(counts) > 30
    for slug, count in counts.items():
        for n in range(1, count + 1):
            assert (STATIC / "dishes" / f"{slug}-{n}.jpg").is_file(), slug
            assert f"dishes/{slug}-{n}.jpg" in credits, slug


def test_pictures_are_cached_and_pages_are_not(client):
    assert "max-age" in client.get("/static/photos/thali.jpg").headers["cache-control"]
    assert "max-age" not in client.get("/static/app.js").headers.get("cache-control", "")
