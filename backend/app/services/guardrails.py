"""Safety rules. Every path that changes a cart or places an order must call these.

They live in code (not in the AI's prompt), so even a confused or tricked AI cannot break them.
"""
from app.models import Dish, Restaurant, User
from app.services.errors import TwiggyError

HIGH_VALUE_LIMIT = 2000   # rupees; above this the user must confirm a second time

# Which dish veg_types each diet may eat.
DIET_ALLOWS = {
    "veg": {"veg"},
    "jain": {"veg"},                      # and the dish must also be jain_friendly
    "eggetarian": {"veg", "egg"},
    "nonveg": {"veg", "egg", "nonveg"},
}


def diet_problem(diet: str, dish: Dish) -> str | None:
    """Return why this dish breaks the diet, or None if it is fine."""
    if dish.veg_type not in DIET_ALLOWS.get(diet, set()):
        return f"{dish.name} is {dish.veg_type}, which is not allowed on a {diet} diet"
    if diet == "jain" and not dish.jain_friendly:
        return f"{dish.name} is not Jain-friendly"
    return None


def allergens_in(user_allergens: list[str], dish: Dish) -> list[str]:
    """Which of the user's allergens this dish contains (empty list = safe)."""
    found = set(user_allergens) & set(dish.allergens)
    if "egg" in user_allergens and dish.veg_type == "egg":   # egg dishes contain egg, even if untagged
        found.add("egg")
    return sorted(found)


def dish_block_reasons(user: User, dish: Dish) -> list[str]:
    """All reasons this user must not get this dish, in plain English."""
    reasons = []
    if problem := diet_problem(user.diet, dish):
        reasons.append(problem)
    if found := allergens_in(user.allergens, dish):
        reasons.append(f"{dish.name} contains {', '.join(found)}, which you are allergic to")
    return reasons


def check_dish(user: User, dish: Dish) -> None:
    """Raise a refusal if the dish breaks the user's diet or contains their allergen."""
    if found := allergens_in(user.allergens, dish):
        raise TwiggyError(
            "ALLERGEN_VIOLATION",
            f"Blocked: {dish.name} contains {', '.join(found)}, which you are allergic to.",
            dish_id=dish.id, allergens=found,
        )
    if problem := diet_problem(user.diet, dish):
        raise TwiggyError("DIET_VIOLATION", f"Blocked: {problem}.", dish_id=dish.id, diet=user.diet)


def check_restaurant_open(restaurant: Restaurant) -> None:
    if not restaurant.is_open:
        raise TwiggyError(
            "RESTAURANT_CLOSED",
            f"{restaurant.name} is closed right now and can't take orders.",
            restaurant_id=restaurant.id,
        )
