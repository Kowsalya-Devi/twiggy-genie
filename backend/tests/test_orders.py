"""Cart guardrails and the confirmation-id rules for place_order (M2, M3, M5), through the real API."""
from datetime import timedelta

from app.db import SessionLocal
from app.models import AuthToken, OrderPreview, utcnow
from app.services import orders as order_service

from .conftest import error_code


def first_dish(client, headers, restaurant_id="R001", allowed=True):
    menu = client.get(f"/api/restaurants/{restaurant_id}/menu", headers=headers).json()
    return next(d for d in menu["dishes"] if d["allowed"] == allowed)


def add(client, headers, dish_id, quantity=1):
    return client.post("/api/cart/items", headers=headers, json={"dish_id": dish_id, "quantity": quantity})


def preview(client, headers):
    return client.post("/api/orders/preview", headers=headers)


def place(client, headers, confirmation_id, confirm_high_value=False):
    return client.post("/api/orders", headers=headers,
                       json={"confirmation_id": confirmation_id, "confirm_high_value": confirm_high_value})


# ---------- Cart guardrails ----------

def test_allergen_dish_never_enters_cart(client, make_user):
    h = make_user({"allergens": ["shellfish"], "city": "Chennai"})
    prawn = client.get("/api/restaurants", headers=h, params={"query": "prawn"}).json()
    assert prawn["results"] == []                                   # never offered...
    assert prawn["excluded_for_your_safety"]                        # ...but the reason is explained
    unsafe = first_dish(client, h, "R024", allowed=False)           # Urban Darbar 24 (seafood)
    assert error_code(add(client, h, unsafe["id"])) == "ALLERGEN_VIOLATION"
    assert client.get("/api/cart", headers=h).json()["item_count"] == 0


def test_diet_violation_is_refused(client, make_user):
    h = make_user({"diet": "veg"})
    assert error_code(add(client, h, "D0002")) == "DIET_VIOLATION"   # Chettinad Chicken


def test_closed_restaurant_is_refused(client, make_user):
    h = make_user()
    dish = first_dish(client, h, "R013")                             # Spice Junction 13 is closed
    assert error_code(add(client, h, dish["id"])) == "RESTAURANT_CLOSED"


def test_one_restaurant_per_cart(client, make_user):
    h = make_user({"diet": "veg"})
    assert add(client, h, "D0001").status_code == 200
    other = first_dish(client, h, "R003")
    assert error_code(add(client, h, other["id"])) == "CART_HAS_OTHER_RESTAURANT"
    r = client.post("/api/cart/items", headers=h, json={"dish_id": other["id"], "replace_cart": True})
    assert r.json()["restaurant_id"] == "R003"


def test_make_it_two(client, make_user):
    h = make_user({"diet": "veg"})
    add(client, h, "D0001")
    cart = client.patch("/api/cart/items/D0001", headers=h, json={"quantity": 2}).json()
    assert cart["items"][0]["quantity"] == 2 and cart["total"] == 2 * 343


# ---------- Confirmation id rules ----------

def test_happy_path_and_single_use(client, make_user):
    h = make_user({"diet": "veg"})
    add(client, h, "D0001")
    cid = preview(client, h).json()["confirmation_id"]
    order = place(client, h, cid)
    assert order.status_code == 200 and order.json()["status"] == "PLACED"
    assert client.get("/api/cart", headers=h).json()["item_count"] == 0       # cart emptied
    assert error_code(place(client, h, cid)) == "CONFIRMATION_USED"           # can't reuse


def test_place_without_preview_fails(client, make_user):
    h = make_user({"diet": "veg"})
    add(client, h, "D0001")
    assert error_code(place(client, h, "cnf_madeup")) == "CONFIRMATION_INVALID"


def test_preview_of_empty_cart_fails(client, make_user):
    assert error_code(preview(client, make_user())) == "CART_EMPTY"


def test_confirmation_belongs_to_one_user(client, make_user):
    alice, bob = make_user({"diet": "veg"}), make_user({"diet": "veg"})
    add(client, alice, "D0001")
    add(client, bob, "D0001")
    cid = preview(client, alice).json()["confirmation_id"]
    assert error_code(place(client, bob, cid)) == "CONFIRMATION_INVALID"


def test_cart_change_after_preview_fails(client, make_user):
    h = make_user({"diet": "veg"})
    add(client, h, "D0001")
    cid = preview(client, h).json()["confirmation_id"]
    client.patch("/api/cart/items/D0001", headers=h, json={"quantity": 5})
    assert error_code(place(client, h, cid)) == "CART_CHANGED"


def test_expired_confirmation_fails(client, make_user, monkeypatch):
    h = make_user({"diet": "veg"})
    add(client, h, "D0001")
    cid = preview(client, h).json()["confirmation_id"]
    later = utcnow() + timedelta(minutes=10)
    monkeypatch.setattr(order_service, "utcnow", lambda: later)     # pretend 10 minutes passed
    assert error_code(place(client, h, cid)) == "CONFIRMATION_EXPIRED"


def test_high_value_needs_second_confirmation(client, make_user):
    h = make_user()
    priciest = max(client.get("/api/restaurants/R001/menu", headers=h).json()["dishes"], key=lambda d: d["price"])
    add(client, h, priciest["id"], quantity=7)                      # 7 x 343 = 2401
    p = preview(client, h).json()
    assert p["needs_high_value_confirmation"] and p["cart"]["total"] > 2000
    assert error_code(place(client, h, p["confirmation_id"])) == "HIGH_VALUE_CONFIRMATION_REQUIRED"
    assert place(client, h, p["confirmation_id"], confirm_high_value=True).status_code == 200


def test_guardrails_run_again_at_place_time(client, make_user):
    """User adds a dish, then updates their profile with a new allergy: ordering must now fail."""
    h = make_user()
    dish = next(d for d in client.get("/api/restaurants/R001/menu", headers=h).json()["dishes"] if d["allergens"])
    add(client, h, dish["id"])
    cid = preview(client, h).json()["confirmation_id"]
    client.put("/api/profile", headers=h, json={"diet": "nonveg", "allergens": dish["allergens"], "city": "Bengaluru"})
    assert error_code(place(client, h, cid)) == "ALLERGEN_VIOLATION"


def test_double_place_race_is_blocked_by_atomic_claim(client, make_user):
    """Request A has already read the id as unused when request B claims it. A must still lose."""
    h = make_user({"diet": "veg"})
    add(client, h, "D0001")
    cid = preview(client, h).json()["confirmation_id"]
    token = h["Authorization"].split()[1]

    with SessionLocal() as a, SessionLocal() as b:
        a_user = a.get(AuthToken, token).user
        assert a.get(OrderPreview, cid).used is False               # A has read "used = False"
        b.get(OrderPreview, cid).used = True                        # B claims the id first...
        b.commit()
        try:                                                        # ...so A's claim must fail
            order_service.place(a, a_user, cid)
            raise AssertionError("place_order should have failed")
        except order_service.TwiggyError as e:
            assert e.code == "CONFIRMATION_USED"
    assert client.get("/api/orders", headers=h).json()["orders"] == []   # no order was created


# ---------- Tracking and cancelling ----------

def test_track_and_cancel(client, make_user):
    h = make_user({"diet": "veg"})
    add(client, h, "D0001")
    oid = place(client, h, preview(client, h).json()["confirmation_id"]).json()["order_id"]
    assert client.get(f"/api/orders/{oid}", headers=h).json()["status"] == "PLACED"
    assert client.post(f"/api/orders/{oid}/cancel", headers=h).json()["status"] == "CANCELLED"
    assert error_code(client.post(f"/api/orders/{oid}/cancel", headers=h)) == "CANNOT_CANCEL"


def test_cannot_see_someone_elses_order(client, make_user):
    alice, bob = make_user({"diet": "veg"}), make_user()
    add(client, alice, "D0001")
    oid = place(client, alice, preview(client, alice).json()["confirmation_id"]).json()["order_id"]
    assert client.get(f"/api/orders/{oid}", headers=bob).status_code == 404
