"""The real MCP protocol over HTTP to /mcp, the way an MCP client talks to us."""
import json

import jwt

from .mcp_helpers import call, list_tools

TOOLS = {
    "search_restaurants", "get_menu", "add_to_cart", "view_cart", "preview_order",
    "place_order", "track_order", "cancel_order",
}
RPC = {"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}}
HEADERS = {"Accept": "application/json, text/event-stream"}


def token_of(user):
    return user["Authorization"].removeprefix("Bearer ")


def test_no_bad_or_expired_token_is_401(client):
    bad = [None, "nonsense", jwt.encode({"sub": "1", "exp": 1}, "x" * 40, algorithm="HS256")]
    for token in bad:
        headers = dict(HEADERS)
        if token:
            headers["Authorization"] = f"Bearer {token}"
        assert client.post("/mcp", json=RPC, headers=headers).status_code == 401


def test_expired_token_signed_by_us_is_401(client, new_user):
    token = jwt.encode(
        {"sub": "1", "exp": 1}, "test-secret-that-is-long-enough-for-hs256", algorithm="HS256"
    )
    r = client.post("/mcp", json=RPC, headers={**HEADERS, "Authorization": f"Bearer {token}"})
    assert r.status_code == 401


def test_unknown_host_is_rejected(client, new_user):
    headers = {**HEADERS, **new_user(), "Host": "evil.example"}
    assert client.post("/mcp", json=RPC, headers=headers).status_code == 421


def test_tools_have_names_descriptions_and_schemas(client, new_user):
    tools = list_tools(client, token_of(new_user()))
    assert {t.name for t in tools} == TOOLS
    for tool in tools:
        assert tool.description and tool.output_schema
        names = set(tool.input_schema.get("properties", {}))
        assert not names & {"address", "user_id", "diet", "allergens"}


def test_full_order_over_mcp(client, new_user):
    token = token_of(new_user())
    assert call(client, token, "get_menu", restaurant_id="R001")["restaurant_id"] == "R001"
    assert call(client, token, "add_to_cart", dish_id="D0001", quantity=2)["total"] == 686
    assert call(client, token, "view_cart")["total"] == 686
    seen = call(client, token, "preview_order")
    order = call(client, token, "place_order", confirmation_id=seen["confirmation_id"])
    assert order["status"] == "PLACED"
    assert call(client, token, "track_order", order_id=order["order_id"])["total"] == 686
    assert call(client, token, "cancel_order", order_id=order["order_id"])["status"] == "CANCELLED"


def test_errors_are_structured(client, new_user):
    token = token_of(new_user(diet="veg"))
    result = call(client, token, "add_to_cart", expect_error=True, dish_id="D0002")
    assert json.loads(result[result.index("{"):])["code"] == "DIET_BLOCKED"


def test_each_token_sees_only_its_own_data(client, new_user):
    one, two = token_of(new_user()), token_of(new_user(city="Mumbai"))
    call(client, one, "add_to_cart", dish_id="D0001")
    assert call(client, two, "view_cart")["items"] == []
    found = call(client, two, "search_restaurants")["restaurants"]
    assert found and {r["city"] for r in found} == {"Mumbai"}
