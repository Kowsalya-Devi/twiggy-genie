"""Order-status simulator: status is a pure function of time since the order was placed."""
from datetime import datetime, timedelta

import pytest

from app.models import Order
from app.services import simulator

PLACED = datetime(2026, 12, 23, 12, 0, 0)


def order(eta=40, cancelled=False):
    # SIM_SPEEDUP=1 in tests (see conftest.py), so a 40-minute ETA takes 40 real minutes.
    return Order(placed_at=PLACED, eta_minutes=eta, cancelled_at=PLACED if cancelled else None)


@pytest.mark.parametrize("minutes,expected", [
    (0, "PLACED"),
    (3, "PLACED"),
    (4, "ACCEPTED"),          # 10% of 40 min
    (8, "PREPARING"),         # 20%
    (23, "PREPARING"),
    (24, "OUT_FOR_DELIVERY"), # 60%
    (39, "OUT_FOR_DELIVERY"),
    (40, "DELIVERED"),        # 100%
    (500, "DELIVERED"),
])
def test_status_follows_the_clock(minutes, expected):
    assert simulator.status_at(order(), PLACED + timedelta(minutes=minutes)) == expected


def test_cancelled_overrides_time():
    assert simulator.status_at(order(cancelled=True), PLACED + timedelta(minutes=10)) == "CANCELLED"


def test_minutes_remaining_counts_down_to_zero():
    o = order()
    assert simulator.minutes_remaining(o, PLACED) == 40
    assert simulator.minutes_remaining(o, PLACED + timedelta(minutes=30)) == 10
    assert simulator.minutes_remaining(o, PLACED + timedelta(minutes=45)) == 0


def test_stages_are_in_order():
    times = [t for _, t in simulator.stage_times(order())]
    assert times == sorted(times)
