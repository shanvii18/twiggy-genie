"""The extra web pages are served, and they point people at the right things."""
from app.main import STATIC


def test_connect_page_is_served(client):
    r = client.get("/connect")
    assert r.status_code == 200 and "Create my test token" in r.text


def test_connect_page_uses_the_sites_own_host():
    script = (STATIC / "connect.js").read_text("utf-8")
    assert "location.origin" in script and "localhost" not in script
