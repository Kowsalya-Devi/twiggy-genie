"""Shapes of order data. Shared by the REST API and (later) the MCP tools."""
from datetime import datetime

from pydantic import BaseModel, Field

from app.commerce_schemas import CartOut


class PreviewOut(BaseModel):
    confirmation_id: str = Field(description="Pass this to place_order. Valid once, for a few minutes.")
    expires_at: datetime
    expires_in_seconds: int
    cart: CartOut
    delivery_address: str
    needs_high_value_confirmation: bool
    message: str


class PlaceOrderIn(BaseModel):
    confirmation_id: str = Field(description="The id returned by preview_order")
    confirm_high_value: bool = Field(
        False, description="Must be true for totals above ₹2,000, after the user confirmed the amount again",
    )


class TimelineStep(BaseModel):
    status: str
    at: datetime            # when it happened, or when it is expected to happen
    done: bool


class OrderItemOut(BaseModel):
    dish_id: str
    name: str
    price: int
    quantity: int


class OrderOut(BaseModel):
    order_id: int
    status: str             # PLACED | ACCEPTED | PREPARING | OUT_FOR_DELIVERY | DELIVERED | CANCELLED
    restaurant_id: str
    restaurant_name: str
    items: list[OrderItemOut]
    total: int
    delivery_address: str
    placed_at: datetime
    estimated_delivery_at: datetime
    minutes_remaining: int
    can_cancel: bool
    timeline: list[TimelineStep]


class OrderList(BaseModel):
    orders: list[OrderOut]
