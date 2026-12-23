import hashlib
import secrets
from datetime import UTC, datetime, timedelta

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.config import CONFIRMATION_TTL_SECONDS
from app.models import CartItem, Order, OrderItem, OrderPreview, User, utcnow
from app.order_schemas import OrderItemOut, OrderList, OrderOut, PreviewOut, TimelineStep
from app.services import cart as cart_service
from app.services import simulator
from app.services.errors import TwiggyError
from app.services.guardrails import HIGH_VALUE_LIMIT, check_dish, check_restaurant_open


def as_utc(dt: datetime) -> datetime:
    """Our DB stores UTC without a timezone; add it back so JSON shows '...Z' times."""
    return dt.replace(tzinfo=UTC)


def cart_fingerprint(items: list[CartItem]) -> str:
    """A short code that changes if ANY dish or quantity in the cart changes."""
    text = "|".join(f"{i.dish_id}x{i.quantity}" for i in sorted(items, key=lambda i: i.dish_id))
    return hashlib.sha256(text.encode()).hexdigest()


def _check_cart_is_orderable(user: User, items: list[CartItem]) -> None:
    """Re-run every guardrail on the whole cart (the profile may have changed since adding)."""
    if not items:
        raise TwiggyError("CART_EMPTY", "Your cart is empty. Add a dish first.")
    for item in items:
        check_dish(user, item.dish)
    check_restaurant_open(items[0].dish.restaurant)


# ---------- preview_order ----------

def preview(db: Session, user: User) -> PreviewOut:
    """Check the cart, then issue a short-lived, single-use confirmation id for exactly this cart."""
    items = cart_service.cart_items(db, user)
    _check_cart_is_orderable(user, items)
    cart = cart_service.view(db, user)

    row = OrderPreview(
        id="cnf_" + secrets.token_hex(8),
        user_id=user.id,
        cart_hash=cart_fingerprint(items),
        total=cart.total,
        expires_at=utcnow() + timedelta(seconds=CONFIRMATION_TTL_SECONDS),
    )
    db.add(row)
    db.commit()

    message = f"Show this cart to the user (total ₹{cart.total}, about {cart.eta_minutes} min) and ask them to confirm."
    if cart.needs_high_value_confirmation:
        message += f" The total is above ₹{HIGH_VALUE_LIMIT}: ask the user to confirm this amount explicitly."
    return PreviewOut(
        confirmation_id=row.id, expires_at=as_utc(row.expires_at),
        expires_in_seconds=CONFIRMATION_TTL_SECONDS, cart=cart, delivery_address=user.address,
        needs_high_value_confirmation=cart.needs_high_value_confirmation, message=message,
    )


# ---------- place_order ----------

def place(db: Session, user: User, confirmation_id: str, confirm_high_value: bool = False) -> OrderOut:
    """Place the order ONLY with a valid, unexpired, unused confirmation id for the current cart."""
    p = db.get(OrderPreview, confirmation_id.strip())
    if p is None or p.user_id != user.id:
        raise TwiggyError("CONFIRMATION_INVALID", "Unknown confirmation id. Call preview_order first.")
    if p.used:
        raise TwiggyError("CONFIRMATION_USED", "This confirmation id was already used. Call preview_order again.")
    if utcnow() > p.expires_at:
        raise TwiggyError("CONFIRMATION_EXPIRED", "This confirmation id has expired. Call preview_order again.")

    items = cart_service.cart_items(db, user)
    if cart_fingerprint(items) != p.cart_hash:
        raise TwiggyError("CART_CHANGED", "The cart changed after the preview. Call preview_order again.")
    _check_cart_is_orderable(user, items)
    if p.total > HIGH_VALUE_LIMIT and not confirm_high_value:
        raise TwiggyError(
            "HIGH_VALUE_CONFIRMATION_REQUIRED",
            f"The total ₹{p.total} is above ₹{HIGH_VALUE_LIMIT}. Ask the user to confirm the amount, "
            "then call place_order with confirm_high_value=true.",
            total=p.total,
        )

    # Mark the id as used ONLY if nobody else used it a split-second ago (safe under double clicks).
    claimed = db.execute(
        update(OrderPreview).where(OrderPreview.id == p.id, OrderPreview.used.is_(False)).values(used=True)
    )
    if claimed.rowcount != 1:
        db.rollback()
        raise TwiggyError("CONFIRMATION_USED", "This confirmation id was already used. Call preview_order again.")

    cart = cart_service.view(db, user)
    order = Order(
        user_id=user.id, restaurant_id=items[0].dish.restaurant_id,
        address=user.address,                  # always the profile address, never one from chat or data
        total=cart.total, eta_minutes=cart.eta_minutes,
    )
    order.items = [
        OrderItem(dish_id=i.dish.id, name=i.dish.name, price=i.dish.price, quantity=i.quantity) for i in items
    ]
    db.add(order)
    for i in items:
        db.delete(i)                           # empty the cart
    db.commit()                                # all of the above is saved together, or not at all
    return order_out(order)


# ---------- track / cancel / history ----------

def order_out(order: Order) -> OrderOut:
    status = simulator.status_at(order)
    timeline = [
        TimelineStep(status=name, at=as_utc(start), done=status != "CANCELLED" and utcnow() >= start)
        for name, start in simulator.stage_times(order)
    ]
    return OrderOut(
        order_id=order.id, status=status, restaurant_id=order.restaurant_id,
        restaurant_name=order.restaurant.name,
        items=[OrderItemOut(dish_id=i.dish_id, name=i.name, price=i.price, quantity=i.quantity) for i in order.items],
        total=order.total, delivery_address=order.address, placed_at=as_utc(order.placed_at),
        estimated_delivery_at=as_utc(simulator.estimated_delivery_at(order)),
        minutes_remaining=simulator.minutes_remaining(order),
        can_cancel=status in simulator.CANCELLABLE, timeline=timeline,
    )


def get_order(db: Session, user: User, order_id: int) -> Order:
    order = db.get(Order, order_id)
    if order is None or order.user_id != user.id:     # someone else's order looks like "not found"
        raise TwiggyError("ORDER_NOT_FOUND", f"No order {order_id} in your account.")
    return order


def track(db: Session, user: User, order_id: int) -> OrderOut:
    return order_out(get_order(db, user, order_id))


def cancel(db: Session, user: User, order_id: int) -> OrderOut:
    order = get_order(db, user, order_id)
    status = simulator.status_at(order)
    if status not in simulator.CANCELLABLE:
        raise TwiggyError(
            "CANNOT_CANCEL", f"Order {order_id} is {status} and can no longer be cancelled.", status=status,
        )
    order.cancelled_at = utcnow()
    db.commit()
    return order_out(order)


def history(db: Session, user: User, limit: int = 20) -> OrderList:
    orders = db.scalars(
        select(Order).where(Order.user_id == user.id).order_by(Order.placed_at.desc()).limit(limit)
    )
    return OrderList(orders=[order_out(o) for o in orders])
