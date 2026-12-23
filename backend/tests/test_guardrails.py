"""Guardrail rules (M5): diet, allergens, closed restaurants. Pure functions, no server needed."""
import pytest

from app.models import Dish, Restaurant, User
from app.services.errors import TwiggyError
from app.services.guardrails import allergens_in, check_dish, check_restaurant_open, diet_problem


def dish(veg_type="veg", jain=False, allergens=()):
    return Dish(id="DTEST", name="Test Dish", veg_type=veg_type, jain_friendly=jain, allergens=list(allergens))


def user(diet="nonveg", allergens=()):
    return User(diet=diet, allergens=list(allergens))


# Every diet x every dish type: (diet, veg_type, jain_friendly, allowed?)
DIET_TABLE = [
    ("veg", "veg", False, True),
    ("veg", "egg", False, False),
    ("veg", "nonveg", False, False),
    ("jain", "veg", True, True),
    ("jain", "veg", False, False),        # veg but not Jain-friendly (e.g. onion, garlic)
    ("jain", "egg", True, False),
    ("jain", "nonveg", False, False),
    ("eggetarian", "veg", False, True),
    ("eggetarian", "egg", False, True),
    ("eggetarian", "nonveg", False, False),
    ("nonveg", "veg", False, True),
    ("nonveg", "egg", False, True),
    ("nonveg", "nonveg", False, True),
]


@pytest.mark.parametrize("diet,veg_type,jain,allowed", DIET_TABLE)
def test_diet_rules(diet, veg_type, jain, allowed):
    assert (diet_problem(diet, dish(veg_type, jain)) is None) == allowed


def test_allergen_overlap_is_found():
    assert allergens_in(["peanut", "dairy"], dish(allergens=["dairy", "gluten"])) == ["dairy"]


def test_no_allergen_overlap_is_safe():
    assert allergens_in(["peanut"], dish(allergens=["dairy"])) == []


def test_egg_allergy_blocks_egg_dish_even_if_untagged():
    assert allergens_in(["egg"], dish(veg_type="egg", allergens=[])) == ["egg"]


def test_check_dish_raises_allergen_violation():
    with pytest.raises(TwiggyError) as err:
        check_dish(user("nonveg", ["shellfish"]), dish("nonveg", allergens=["shellfish"]))
    assert err.value.code == "ALLERGEN_VIOLATION"


def test_check_dish_raises_diet_violation():
    with pytest.raises(TwiggyError) as err:
        check_dish(user("veg"), dish("nonveg"))
    assert err.value.code == "DIET_VIOLATION"


def test_check_dish_passes_safe_dish():
    check_dish(user("jain", ["gluten"]), dish("veg", jain=True, allergens=["dairy"]))   # no exception


def test_closed_restaurant_is_refused():
    with pytest.raises(TwiggyError) as err:
        check_restaurant_open(Restaurant(id="R013", name="Closed Place", is_open=False))
    assert err.value.code == "RESTAURANT_CLOSED"
