from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.auth import current_user
from app.db import get_db
from app.models import User
from app.order_schemas import OrderList, OrderOut, PlaceOrderIn, PreviewOut
from app.services import orders

router = APIRouter(prefix="/api/orders", tags=["orders"])


@router.post("/preview", response_model=PreviewOut)
def preview_order(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return orders.preview(db, user)


@router.post("", response_model=OrderOut)
def place_order(body: PlaceOrderIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return orders.place(db, user, body.confirmation_id, body.confirm_high_value)


@router.get("", response_model=OrderList)
def list_orders(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return orders.history(db, user)


@router.get("/{order_id}", response_model=OrderOut)
def track_order(order_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return orders.track(db, user, order_id)


@router.post("/{order_id}/cancel", response_model=OrderOut)
def cancel_order(order_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return orders.cancel(db, user, order_id)
