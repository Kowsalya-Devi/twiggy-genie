"""Memory, suggestions, live tracking and in-chat allergies."""
import json

from app.services import suggest


def order(client, h, dish_id):
    client.post("/api/cart/items", headers=h, json={"dish_id": dish_id})
    cid = client.post("/api/orders/preview", headers=h).json()["confirmation_id"]
    return client.post("/api/orders", headers=h, json={"confirmation_id": cid}).json()["order_id"]


def usual(user_headers):
    from app.auth import user_from_token
    from app.db import SessionLocal
    from app.services import memory
    with SessionLocal() as db:
        return [(d.dish_id, d.times_ordered) for d in memory.usual(db, user_from_token(db, user_headers["Authorization"].split()[1])).dishes]


def test_usual_counts_past_orders_and_respects_a_new_diet(client, make_user):
    h = make_user()
    assert usual(h) == []
    order(client, h, "D0002")                                       # Chettinad Chicken once
    order(client, h, "D0001")
    order(client, h, "D0001")                                       # dosa twice
    client.post(f"/api/orders/{order(client, h, 'D0002')}/cancel", headers=h)      # cancelled: not counted
    assert usual(h) == [("D0001", 2), ("D0002", 1)]
    client.put("/api/profile", headers=h, json={"diet": "veg", "allergens": [], "city": "Bengaluru"})
    assert usual(h) == [("D0001", 2)]                               # chicken is gone for a vegetarian


def test_allergy_mentioned_only_in_chat_filters_search(client, make_user):
    results = client.get("/api/restaurants", headers=make_user(), params={"avoid_allergens": ["milk"], "limit": 20}).json()["results"]
    assert results and all("dairy" not in d["allergens"] for r in results for d in r["matching_dishes"])


def test_meal_of_the_day():
    assert [suggest.meal_of_the_day(h) for h in (7, 13, 17, 20, 1)] == ["breakfast", "lunch", "snacks", "dinner", "late-night"]


def test_suggestions_work_without_weather(client, make_user, monkeypatch):
    monkeypatch.setattr(suggest, "get_weather", lambda city: None)
    assert client.get("/api/suggestions", headers=make_user()).json()["ideas"]


def test_order_stream_sends_the_status(client, make_user):
    h = make_user()
    oid = order(client, h, "D0001")
    client.post(f"/api/orders/{oid}/cancel", headers=h)             # a finished order ends the stream at once
    body = client.get(f"/api/orders/{oid}/stream", headers=h).text
    assert json.loads(body.removeprefix("data: "))["order"]["status"] == "CANCELLED"
    assert client.get(f"/api/orders/{oid}/stream", headers=make_user()).status_code == 404


def test_diet_words_in_a_query_become_filters(client, make_user):
    """"jain" and "gluten free" are not dish names, but people (and AIs) type them into search."""
    r = client.get("/api/restaurants", headers=make_user({"city": "Chennai"}), params={"query": "jain food, gluten-free"}).json()
    dishes = [d for x in r["results"] for d in x["matching_dishes"]]
    assert dishes and all(d["jain_friendly"] and d["veg_type"] == "veg" and "gluten" not in d["allergens"] for d in dishes)


def test_health_answers_uptime_monitors(client):
    assert client.get("/health").json() == {"status": "ok"}
    assert client.head("/health").status_code == 200
