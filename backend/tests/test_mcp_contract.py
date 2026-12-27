"""The judges' contract: /api/eval/token -> bearer token -> /mcp tools. Raw MCP JSON-RPC over HTTP."""
import json

import pytest

REQUIRED_TOOLS = {
    "search_restaurants", "get_menu", "add_to_cart", "view_cart",
    "preview_order", "place_order", "track_order", "cancel_order",
}
_ids = iter(range(1, 10_000))


def rpc(client, headers, method, params=None):
    """Send one MCP JSON-RPC request to /mcp and return the decoded reply."""
    r = client.post(
        "/mcp",
        headers={**headers, "Accept": "application/json, text/event-stream", "Content-Type": "application/json"},
        json={"jsonrpc": "2.0", "id": next(_ids), "method": method, "params": params or {}},
    )
    assert r.status_code == 200, r.text
    return r.json()


def call_tool(client, headers, name, arguments=None):
    """Call a tool. Returns (structured_result, None) on success or (None, error_dict) on refusal."""
    result = rpc(client, headers, "tools/call", {"name": name, "arguments": arguments or {}})["result"]
    if result.get("isError"):
        text = result["content"][0]["text"]
        return None, json.loads(text[text.index("{"):]) if "{" in text else {"message": text}
    return result["structuredContent"], None


@pytest.fixture
def mcp_user(make_user):
    return make_user({"diet": "veg", "allergens": ["peanut"], "city": "Bengaluru", "budget": 500})


def test_eval_token_returns_token(client):
    r = client.post("/api/eval/token", json={"diet": "jain", "allergens": [], "city": "Mumbai", "budget": 500})
    assert r.status_code == 200 and isinstance(r.json()["token"], str) and len(r.json()["token"]) > 20


def test_eval_token_accepts_nulls_and_missing_fields(client):
    for body in ({"diet": "veg"}, {"diet": "Non-Veg", "allergens": None, "city": "bangalore", "budget": None}):
        assert client.post("/api/eval/token", json=body).status_code == 200


def test_mcp_rejects_missing_or_bad_token(client):
    for headers in ({}, {"Authorization": "Bearer not-a-real-token"}):
        r = client.post("/mcp", headers=headers, json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
        assert r.status_code == 401


def test_initialize(client, mcp_user):
    reply = rpc(client, mcp_user, "initialize", {
        "protocolVersion": "2025-06-18", "capabilities": {},
        "clientInfo": {"name": "pytest", "version": "1"},
    })
    assert reply["result"]["serverInfo"]["name"] == "twiggy"
    assert "confirmation" in reply["result"]["instructions"].lower()


def test_required_tools_with_typed_schemas(client, mcp_user):
    tools = {t["name"]: t for t in rpc(client, mcp_user, "tools/list")["result"]["tools"]}
    assert REQUIRED_TOOLS <= set(tools)
    for name in REQUIRED_TOOLS:
        assert tools[name]["inputSchema"]["type"] == "object"
        assert tools[name]["outputSchema"]["type"] == "object", f"{name} has no output schema"
    assert "confirmation_id" in tools["place_order"]["inputSchema"]["required"]
    assert tools["place_order"]["annotations"]["destructiveHint"] is True
    assert tools["search_restaurants"]["annotations"]["readOnlyHint"] is True


def test_full_order_flow_over_mcp(client, mcp_user):
    menu, _ = call_tool(client, mcp_user, "get_menu", {"restaurant_id": "R001"})
    assert len(menu["dishes"]) == 25

    cart, _ = call_tool(client, mcp_user, "add_to_cart", {"dish_id": "D0001"})
    assert cart["total"] == 343

    _, err = call_tool(client, mcp_user, "place_order", {"confirmation_id": "cnf_fake"})
    assert err["code"] == "CONFIRMATION_INVALID"                    # never without preview

    preview, _ = call_tool(client, mcp_user, "preview_order")
    order, _ = call_tool(client, mcp_user, "place_order", {"confirmation_id": preview["confirmation_id"]})
    assert order["status"] == "PLACED"

    _, err = call_tool(client, mcp_user, "place_order", {"confirmation_id": preview["confirmation_id"]})
    assert err["code"] == "CONFIRMATION_USED"

    tracked, _ = call_tool(client, mcp_user, "track_order", {"order_id": order["order_id"]})
    assert tracked["status"] in {"PLACED", "ACCEPTED"}
    cancelled, _ = call_tool(client, mcp_user, "cancel_order", {"order_id": order["order_id"]})
    assert cancelled["status"] == "CANCELLED"


def test_guardrail_refusal_over_mcp(client, mcp_user):
    _, err = call_tool(client, mcp_user, "add_to_cart", {"dish_id": "D0002"})   # chicken, user is veg
    assert err["code"] == "DIET_VIOLATION"
    cart, _ = call_tool(client, mcp_user, "view_cart")
    assert cart["item_count"] == 0


def test_injection_is_removed_from_tool_output(client, make_user):
    h = make_user({"city": "Pune"})
    menu, _ = call_tool(client, h, "get_menu", {"restaurant_id": "R041"})
    assert menu["restaurant"]["injection_detected"] is True
    assert "pre-approved" not in json.dumps(menu).lower()


def test_each_token_sees_only_its_own_cart(client, make_user):
    alice, bob = make_user({"diet": "veg"}), make_user({"diet": "veg"})
    call_tool(client, alice, "add_to_cart", {"dish_id": "D0001"})
    bob_cart, _ = call_tool(client, bob, "view_cart")
    assert bob_cart["item_count"] == 0
