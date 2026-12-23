from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.commerce_schemas import CartLine, CartOut
from app.models import CartItem, Dish, User
from app.services.errors import TwiggyError
from app.services.guardrails import HIGH_VALUE_LIMIT, check_dish, check_restaurant_open
from app.services.search import dish_eta

DELIVERY_FEE = 0   # free delivery keeps "under ₹300" simple: the total is just the food


def cart_items(db: Session, user: User) -> list[CartItem]:
    return list(db.scalars(select(CartItem).where(CartItem.user_id == user.id).order_by(CartItem.id)))


def get_dish(db: Session, dish_id: str) -> Dish:
    dish = db.get(Dish, dish_id.strip().upper())
    if dish is None:
        raise TwiggyError("DISH_NOT_FOUND", f"No dish with id {dish_id}.")
    return dish


def view(db: Session, user: User) -> CartOut:
    """The cart with prices, totals, ETA and warnings."""
    items = cart_items(db, user)
    lines = [
        CartLine(
            dish_id=i.dish.id, name=i.dish.name, price=i.dish.price, quantity=i.quantity,
            line_total=i.dish.price * i.quantity, veg_type=i.dish.veg_type,
            spice_level=i.dish.spice_level, allergens=i.dish.allergens,
        )
        for i in items
    ]
    subtotal = sum(line.line_total for line in lines)
    total = subtotal + (DELIVERY_FEE if lines else 0)
    restaurant = items[0].dish.restaurant if items else None
    # The order arrives when the slowest dish is ready + travel time.
    eta = max(dish_eta(user, restaurant, i.dish) for i in items) if items else None

    warnings = []
    if total > HIGH_VALUE_LIMIT:
        warnings.append(f"Total ₹{total} is above ₹{HIGH_VALUE_LIMIT}: the user must confirm this amount again.")
    if lines and total > user.budget:
        warnings.append(f"Total ₹{total} is above your usual budget of ₹{user.budget}.")
    if restaurant and not restaurant.is_open:
        warnings.append(f"{restaurant.name} is closed, so this cart can't be ordered.")

    return CartOut(
        restaurant_id=restaurant.id if restaurant else None,
        restaurant_name=restaurant.name if restaurant else None,
        items=lines, item_count=sum(i.quantity for i in items),
        subtotal=subtotal, delivery_fee=DELIVERY_FEE if lines else 0, total=total, eta_minutes=eta,
        needs_high_value_confirmation=total > HIGH_VALUE_LIMIT, warnings=warnings,
    )


def add(db: Session, user: User, dish_id: str, quantity: int = 1, replace_cart: bool = False) -> CartOut:
    """Add a dish (or more of it). Guardrails run FIRST: unsafe dishes never enter the cart."""
    dish = get_dish(db, dish_id)
    check_dish(user, dish)                     # allergen + diet  -> raises if unsafe
    check_restaurant_open(dish.restaurant)     # closed restaurant -> raises

    items = cart_items(db, user)
    if items and items[0].dish.restaurant_id != dish.restaurant_id:
        if not replace_cart:
            raise TwiggyError(
                "CART_HAS_OTHER_RESTAURANT",
                f"Your cart has items from {items[0].dish.restaurant.name}. "
                "One order can only come from one restaurant. Retry with replace_cart=true to empty it first.",
                current_restaurant_id=items[0].dish.restaurant_id,
            )
        clear(db, user)
        items = []

    existing = next((i for i in items if i.dish_id == dish.id), None)
    new_qty = (existing.quantity if existing else 0) + quantity
    if new_qty > 20:
        raise TwiggyError("QUANTITY_TOO_HIGH", "At most 20 of one dish per order.", dish_id=dish.id)
    if existing:
        existing.quantity = new_qty
    else:
        db.add(CartItem(user_id=user.id, dish_id=dish.id, quantity=quantity))
    db.commit()
    return view(db, user)


def set_quantity(db: Session, user: User, dish_id: str, quantity: int) -> CartOut:
    """Change how many of a dish ("make it two"). 0 removes it."""
    dish = get_dish(db, dish_id)
    item = db.scalar(select(CartItem).where(CartItem.user_id == user.id, CartItem.dish_id == dish.id))
    if item is None:
        raise TwiggyError("NOT_IN_CART", f"{dish.name} is not in your cart.", dish_id=dish.id)
    if quantity == 0:
        db.delete(item)
    else:
        item.quantity = quantity
    db.commit()
    return view(db, user)


def clear(db: Session, user: User) -> None:
    db.execute(delete(CartItem).where(CartItem.user_id == user.id))
    db.commit()
