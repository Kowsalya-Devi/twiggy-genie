"""Preference memory: "your usual from Dosa Point?" (G2). Worked out from past orders, nothing extra stored."""
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.commerce_schemas import UsualDish, UsualOut
from app.models import Dish, Order, OrderItem, User
from app.services.guardrails import dish_block_reasons


def usual(db: Session, user: User, limit: int = 3) -> UsualOut:
    """The dishes this user ordered most often. Cancelled orders do not count."""
    times = func.count(func.distinct(Order.id)).label("times")
    rows = db.execute(
        select(OrderItem.dish_id, times)
        .join(Order, OrderItem.order_id == Order.id)
        .where(Order.user_id == user.id, Order.cancelled_at.is_(None))
        .group_by(OrderItem.dish_id)
        .order_by(times.desc(), func.max(Order.placed_at).desc())
    ).all()

    dishes = []
    for dish_id, count in rows:
        dish = db.get(Dish, dish_id)
        # The profile may have changed since that order, so the guardrails run here too.
        if dish_block_reasons(user, dish) or not dish.restaurant.is_open:
            continue
        dishes.append(UsualDish(
            dish_id=dish.id, name=dish.name, price=dish.price, times_ordered=count,
            restaurant_id=dish.restaurant_id, restaurant_name=dish.restaurant.name,
        ))
    return UsualOut(dishes=dishes[:limit])
