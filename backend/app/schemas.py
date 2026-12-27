from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

from app.cities import normalize_city

Diet = Literal["veg", "jain", "eggetarian", "nonveg"]

# The 7 allergens used in the dataset, plus common ways people write them.
KNOWN_ALLERGENS = {"dairy", "gluten", "soy", "peanut", "tree_nut", "egg", "shellfish"}
ALLERGEN_ALIASES = {
    "peanuts": "peanut", "groundnut": "peanut", "milk": "dairy", "lactose": "dairy",
    "wheat": "gluten", "eggs": "egg", "soya": "soy", "nuts": "tree_nut", "tree nut": "tree_nut",
    "tree nuts": "tree_nut", "treenut": "tree_nut", "prawn": "shellfish", "shrimp": "shellfish",
}


def normalize_allergens(values: list[str]) -> list[str]:
    """['Peanuts', ' milk '] -> ['dairy', 'peanut'] (lowercase, aliases resolved, no duplicates)."""
    out = set()
    for v in values:
        key = v.strip().lower()
        out.add(ALLERGEN_ALIASES.get(key, key.replace(" ", "_")))
    return sorted(out)


def normalize_diet(value: str) -> str:
    """Accept 'non-veg', 'Veg', 'vegetarian' etc. and turn them into our 4 diet words."""
    key = value.strip().lower().replace("-", "").replace(" ", "")
    return {"vegetarian": "veg", "nonvegetarian": "nonveg", "egg": "eggetarian"}.get(key, key)


class ProfileFields(BaseModel):
    """Fields shared by sign-up, profile update and the eval token profile."""
    diet: Diet = "nonveg"
    allergens: list[str] = Field(default_factory=list)
    city: str = "Bengaluru"
    budget: int = Field(default=500, ge=0)

    @model_validator(mode="before")
    @classmethod
    def _drop_nulls(cls, data):
        """Treat {"budget": null} like a missing budget, so the default is used."""
        return {k: v for k, v in data.items() if v is not None} if isinstance(data, dict) else data

    @field_validator("diet", mode="before")
    @classmethod
    def _diet(cls, v):
        return normalize_diet(v) if isinstance(v, str) else v

    @field_validator("allergens")
    @classmethod
    def _allergens(cls, v):
        return normalize_allergens(v)

    @field_validator("city")
    @classmethod
    def _city(cls, v):
        return normalize_city(v)


class SignupRequest(ProfileFields):
    email: str = Field(min_length=3, max_length=255)
    password: str = Field(min_length=6, max_length=128)
    name: str = ""
    address: str = ""


class LoginRequest(BaseModel):
    email: str
    password: str


class ProfileUpdate(ProfileFields):
    name: str = ""
    address: str = ""


class ProfileOut(BaseModel):
    id: int
    email: str
    name: str
    address: str
    city: str
    diet: str
    allergens: list[str]
    budget: int


class TokenOut(BaseModel):
    token: str
