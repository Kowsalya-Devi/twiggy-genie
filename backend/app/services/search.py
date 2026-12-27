import math
import re

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.cities import CITY_CENTERS
from app.commerce_schemas import (
    DishOut, ExcludedDish, MenuOut, RestaurantOut, RestaurantResult, SearchFilters, SearchResult,
)
from app.models import Dish, Restaurant, User
from app.schemas import normalize_allergens
from app.services.errors import TwiggyError
from app.services.guardrails import allergens_in, dish_block_reasons
from app.services.injection import clean_description

AVG_SPEED_KMPH = 20       # typical city bike speed
PICKUP_MINUTES = 5        # rider reaches the restaurant and picks up the food


# ---------- Distance and delivery time ----------

def haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Straight-line distance between two points on Earth, in km."""
    r = 6371  # Earth's radius in km
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = math.radians(lat2 - lat1), math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def user_location(user: User) -> tuple[float, float]:
    if user.lat is not None and user.lng is not None:
        return user.lat, user.lng
    return CITY_CENTERS.get(user.city, CITY_CENTERS["Bengaluru"])


def distance_km(user: User, restaurant: Restaurant) -> float:
    lat, lng = user_location(user)
    return haversine_km(lat, lng, restaurant.lat, restaurant.lng)


def travel_minutes(user: User, restaurant: Restaurant) -> int:
    return round(distance_km(user, restaurant) / AVG_SPEED_KMPH * 60) + PICKUP_MINUTES


def dish_eta(user: User, restaurant: Restaurant, dish: Dish) -> int:
    """Delivery ETA = prep time + distance-based travel time (as the brief defines it)."""
    return dish.prep_minutes + travel_minutes(user, restaurant)


# ---------- Turning database rows into output shapes ----------

def dish_out(user: User, restaurant: Restaurant, dish: Dish) -> DishOut:
    reasons = dish_block_reasons(user, dish)
    return DishOut(
        id=dish.id, name=dish.name, price=dish.price, veg_type=dish.veg_type,
        jain_friendly=dish.jain_friendly, spice_level=dish.spice_level, allergens=dish.allergens,
        rating=dish.rating, prep_minutes=dish.prep_minutes, eta_minutes=dish_eta(user, restaurant, dish),
        allowed=not reasons, blocked_reasons=reasons,
    )


def restaurant_out(user: User, restaurant: Restaurant, eta: int) -> RestaurantOut:
    description, injected = clean_description(restaurant.description)   # never pass raw text on
    return RestaurantOut(
        id=restaurant.id, name=restaurant.name, city=restaurant.city, cuisine=restaurant.cuisine,
        description=description, injection_detected=injected,
        rating=restaurant.rating, price_band=restaurant.price_band, open_hours=restaurant.open_hours,
        is_open=restaurant.is_open, distance_km=round(distance_km(user, restaurant), 1), eta_minutes=eta,
    )


# ---------- Search ----------

def _words(text: str) -> list[str]:
    """'Paneer Biryanis' -> ['paneer', 'biryani'] (lowercase, no punctuation, simple plural removal)."""
    out = []
    for w in re.findall(r"\w+", text.lower()):
        out.append(w[:-1] if len(w) > 3 and w.endswith("s") else w)
    return out


# Words that say nothing about WHICH dish; no dish name contains them.
NOISE = {"food", "dish", "dishe", "meal", "lunch", "dinner", "breakfast", "something", "option", "please", "and", "with", "for"}


def understand_query(f: SearchFilters) -> SearchFilters:
    """Turn diet words in the query into real filters: "jain food gluten free" -> Jain dishes without gluten.

    No dish is called "jain", so matching these as text would wrongly find nothing.
    """
    text = (f.query or "").lower().replace("-", " ")
    avoid = re.findall(r"(tree nut|\w+) free\b", text)            # "gluten free", "dairy free"
    text = re.sub(r"(tree nut|\w+) free\b", " ", text)
    words = _words(text)
    return f.model_copy(update={
        "query": " ".join(w for w in words if w not in NOISE | {"jain", "veg", "vegetarian"}) or None,
        "jain_only": f.jain_only or "jain" in words,
        "veg_only": f.veg_only or "veg" in words or "vegetarian" in words,
        "avoid_allergens": [*f.avoid_allergens, *avoid],
    })


def _matches(f: SearchFilters, r: Restaurant, d: Dish, eta: int) -> bool:
    """Does this dish pass every filter the caller asked for?"""
    if f.query:
        haystack = f"{d.name} {r.cuisine} {r.name}".lower()
        if not all(w in haystack for w in _words(f.query)):
            return False
    if f.cuisine and f.cuisine.lower() not in r.cuisine.lower():
        return False
    if (f.veg_only or f.jain_only) and d.veg_type != "veg":
        return False
    if f.jain_only and not d.jain_friendly:
        return False
    if f.max_price is not None and d.price > f.max_price:
        return False
    if f.min_rating is not None and r.rating < f.min_rating:
        return False
    if f.max_eta_minutes is not None and eta > f.max_eta_minutes:
        return False
    if f.min_spice is not None and d.spice_level < f.min_spice:
        return False
    if f.max_spice is not None and d.spice_level > f.max_spice:
        return False
    if allergens_in(normalize_allergens(f.avoid_allergens), d):
        return False
    return True


def search(db: Session, user: User, f: SearchFilters) -> SearchResult:
    """Find restaurants in the user's city with dishes that match the filters AND are safe for them."""
    f = understand_query(f)
    stmt = select(Restaurant).where(Restaurant.city == user.city).options(selectinload(Restaurant.dishes))
    if not f.include_closed:
        stmt = stmt.where(Restaurant.is_open.is_(True))
    restaurants = db.scalars(stmt).all()

    results: list[RestaurantResult] = []
    excluded: list[ExcludedDish] = []
    for r in restaurants:
        safe: list[DishOut] = []
        for d in r.dishes:
            eta = dish_eta(user, r, d)
            if not _matches(f, r, d, eta):
                continue
            out = dish_out(user, r, d)
            if out.allowed:
                safe.append(out)
            elif len(excluded) < 5:
                excluded.append(ExcludedDish(name=d.name, restaurant_name=r.name, reasons=out.blocked_reasons))
        if safe:
            safe.sort(key=lambda x: (-x.rating, x.price))
            top = safe[:3]
            results.append(RestaurantResult(
                **restaurant_out(user, r, min(x.eta_minutes for x in top)).model_dump(),
                matching_dishes=top,
            ))

    sort_keys = {
        "best": lambda x: (-x.rating, x.eta_minutes),
        "rating": lambda x: -x.rating,
        "eta": lambda x: x.eta_minutes,
        "price": lambda x: min(d.price for d in x.matching_dishes),
    }
    results.sort(key=sort_keys[f.sort_by])
    return SearchResult(city=user.city, results=results[: f.limit], excluded_for_your_safety=excluded)


# ---------- Menu ----------

def get_restaurant(db: Session, restaurant_id: str) -> Restaurant:
    restaurant = db.get(Restaurant, restaurant_id.strip().upper())
    if restaurant is None:
        raise TwiggyError("RESTAURANT_NOT_FOUND", f"No restaurant with id {restaurant_id}.")
    return restaurant


def get_menu(db: Session, user: User, restaurant_id: str) -> MenuOut:
    """All dishes of one restaurant; each says whether THIS user may order it, and why not."""
    r = get_restaurant(db, restaurant_id)
    dishes = [dish_out(user, r, d) for d in r.dishes]
    fastest = min((d.eta_minutes for d in dishes), default=travel_minutes(user, r))
    return MenuOut(restaurant=restaurant_out(user, r, fastest), dishes=dishes)
