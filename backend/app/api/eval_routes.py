import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.auth import create_token
from app.cities import CITY_CENTERS
from app.db import get_db
from app.models import User
from app.schemas import ProfileFields, TokenOut

router = APIRouter(prefix="/api/eval", tags=["eval"])


@router.post("/token", response_model=TokenOut)
def eval_token(profile: ProfileFields, db: Session = Depends(get_db)):
    """Required by the judges' tests: make a fresh user with this profile, return its bearer token.

    Body example: {"diet": "veg", "allergens": ["peanut"], "city": "Bengaluru", "budget": 500}
    """
    lat, lng = CITY_CENTERS.get(profile.city, (None, None))
    user = User(
        email=f"eval-{uuid.uuid4().hex[:12]}@eval.twiggy",   # unique fake email, no password
        password_hash=None,
        name="Eval User",
        address=f"Test address, {profile.city}",
        city=profile.city,
        lat=lat,
        lng=lng,
        diet=profile.diet,
        allergens=profile.allergens,
        budget=profile.budget,
    )
    db.add(user)
    db.commit()
    return TokenOut(token=create_token(db, user))
