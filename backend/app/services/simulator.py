"""Order-status simulator.

There is no background job moving orders along. Instead, the status is CALCULATED from
how much time has passed since the order was placed. Same answer every time you ask,
nothing to keep running, and it survives server restarts.
"""
import math
from datetime import datetime, timedelta

from app.config import SIM_SPEEDUP
from app.models import Order, utcnow

# Each stage starts at this fraction of the total delivery time.
STAGES = [
    ("PLACED", 0.0),
    ("ACCEPTED", 0.1),
    ("PREPARING", 0.2),
    ("OUT_FOR_DELIVERY", 0.6),
    ("DELIVERED", 1.0),
]
CANCELLABLE = {"PLACED", "ACCEPTED", "PREPARING"}   # not once the rider has the food


def delivery_duration(order: Order) -> timedelta:
    """Real time the whole delivery takes. SIM_SPEEDUP=10 turns 35 minutes into 3.5."""
    return timedelta(minutes=order.eta_minutes / SIM_SPEEDUP)


def stage_times(order: Order) -> list[tuple[str, datetime]]:
    """When each stage starts, e.g. [("PLACED", 12:00), ("ACCEPTED", 12:00:21), ...]."""
    total = delivery_duration(order)
    return [(name, order.placed_at + total * fraction) for name, fraction in STAGES]


def status_at(order: Order, now: datetime | None = None) -> str:
    """The order's status at time `now`: the last stage whose start time has passed."""
    if order.cancelled_at is not None:
        return "CANCELLED"
    now = now or utcnow()
    current = "PLACED"
    for name, start in stage_times(order):
        if now >= start:
            current = name
    return current


def estimated_delivery_at(order: Order) -> datetime:
    return order.placed_at + delivery_duration(order)


def minutes_remaining(order: Order, now: datetime | None = None) -> int:
    if status_at(order, now) in {"DELIVERED", "CANCELLED"}:
        return 0
    left = (estimated_delivery_at(order) - (now or utcnow())).total_seconds()
    return max(0, math.ceil(left / 60))
