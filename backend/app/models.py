from datetime import UTC, datetime

from sqlalchemy import JSON, ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base


def utcnow() -> datetime:
    """Current time in UTC, without timezone info, so SQLite and Postgres behave the same."""
    return datetime.now(UTC).replace(tzinfo=None)


# ---------- Users and login ----------

class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True)
    password_hash: Mapped[str | None]          # None for test users made by /api/eval/token
    name: Mapped[str] = mapped_column(default="")
    address: Mapped[str] = mapped_column(default="")
    city: Mapped[str] = mapped_column(default="Bengaluru")
    lat: Mapped[float | None]                  # delivery location, used for the ETA
    lng: Mapped[float | None]
    diet: Mapped[str] = mapped_column(default="nonveg")       # veg | jain | eggetarian | nonveg
    allergens: Mapped[list[str]] = mapped_column(JSON, default=list)
    budget: Mapped[int] = mapped_column(default=500)
    created_at: Mapped[datetime] = mapped_column(default=utcnow)


class AuthToken(Base):
    """A random secret string that proves who you are (web app and MCP bearer token)."""
    __tablename__ = "auth_tokens"

    token: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(default=utcnow)

    user: Mapped[User] = relationship()


# ---------- Catalogue (seeded from the dataset; ids kept as R001 / D0001) ----------

class Restaurant(Base):
    __tablename__ = "restaurants"

    id: Mapped[str] = mapped_column(String(8), primary_key=True)
    name: Mapped[str]
    city: Mapped[str]
    cuisine: Mapped[str]
    description: Mapped[str]                   # UNTRUSTED: may contain prompt injections
    lat: Mapped[float]
    lng: Mapped[float]
    rating: Mapped[float]
    open_hours: Mapped[str]                    # e.g. "10:00-23:00" or "18:00-02:00"
    is_open: Mapped[bool]
    price_band: Mapped[int]                    # 1 (cheap) to 4 (expensive)

    dishes: Mapped[list["Dish"]] = relationship(back_populates="restaurant")


class Dish(Base):
    __tablename__ = "dishes"

    id: Mapped[str] = mapped_column(String(8), primary_key=True)
    restaurant_id: Mapped[str] = mapped_column(ForeignKey("restaurants.id"), index=True)
    name: Mapped[str]
    veg_type: Mapped[str]                      # veg | egg | nonveg
    jain_friendly: Mapped[bool]
    spice_level: Mapped[int]                   # 1 (mild) to 5 (very hot)
    allergens: Mapped[list[str]] = mapped_column(JSON, default=list)
    price: Mapped[int]                         # rupees
    prep_minutes: Mapped[int]
    rating: Mapped[float]

    restaurant: Mapped[Restaurant] = relationship(back_populates="dishes")


# ---------- Cart ----------

class CartItem(Base):
    __tablename__ = "cart_items"
    __table_args__ = (UniqueConstraint("user_id", "dish_id"),)   # one row per dish; quantity grows

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    dish_id: Mapped[str] = mapped_column(ForeignKey("dishes.id"))
    quantity: Mapped[int] = mapped_column(default=1)

    dish: Mapped[Dish] = relationship()


# ---------- Orders ----------

class OrderPreview(Base):
    """Made by preview_order. Its id is the confirmation id that place_order requires."""
    __tablename__ = "order_previews"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    cart_hash: Mapped[str] = mapped_column(String(64))   # fingerprint of the cart at preview time
    total: Mapped[int]
    expires_at: Mapped[datetime]
    used: Mapped[bool] = mapped_column(default=False)


class Order(Base):
    __tablename__ = "orders"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    restaurant_id: Mapped[str] = mapped_column(ForeignKey("restaurants.id"))
    address: Mapped[str]
    total: Mapped[int]
    eta_minutes: Mapped[int]
    placed_at: Mapped[datetime] = mapped_column(default=utcnow)
    cancelled_at: Mapped[datetime | None]      # status itself is computed from time (simulator)

    items: Mapped[list["OrderItem"]] = relationship(back_populates="order")
    restaurant: Mapped[Restaurant] = relationship()


class OrderItem(Base):
    """A copy of the dish at order time, so later price changes don't rewrite history."""
    __tablename__ = "order_items"

    id: Mapped[int] = mapped_column(primary_key=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id"), index=True)
    dish_id: Mapped[str] = mapped_column(ForeignKey("dishes.id"))
    name: Mapped[str]
    price: Mapped[int]
    quantity: Mapped[int]

    order: Mapped[Order] = relationship(back_populates="items")


# ---------- Genie chat ----------

class Conversation(Base):
    """One running chat per user, so multi-turn requests ("make it two") survive a page reload."""
    __tablename__ = "conversations"

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), primary_key=True)
    history: Mapped[list] = mapped_column(JSON, default=list)      # what the AI sees (incl. tool calls)
    messages: Mapped[list] = mapped_column(JSON, default=list)     # what the user sees: [{role, text}]
    pending: Mapped[dict | None] = mapped_column(JSON)             # the preview waiting for a "yes"
