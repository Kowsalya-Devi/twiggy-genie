from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth import create_token, current_user, hash_password, verify_password
from app.cities import CITY_CENTERS
from app.db import get_db
from app.models import User
from app.schemas import LoginRequest, ProfileOut, ProfileUpdate, SignupRequest, TokenOut

router = APIRouter(prefix="/api", tags=["auth"])


def to_profile(user: User) -> ProfileOut:
    return ProfileOut(
        id=user.id, email=user.email, name=user.name, address=user.address, city=user.city,
        diet=user.diet, allergens=user.allergens, budget=user.budget,
    )


def apply_profile(user: User, data: ProfileUpdate | SignupRequest) -> None:
    """Copy profile fields onto the user, and set the delivery location from the city."""
    user.name = data.name
    user.address = data.address or f"Home, {data.city}"
    user.city = data.city
    user.diet = data.diet
    user.allergens = data.allergens
    user.budget = data.budget
    user.lat, user.lng = CITY_CENTERS.get(data.city, (None, None))


@router.post("/auth/signup", response_model=TokenOut)
def signup(data: SignupRequest, db: Session = Depends(get_db)):
    email = data.email.strip().lower()
    if db.scalar(select(User).where(User.email == email)):
        raise HTTPException(status_code=409, detail="Email already registered")
    user = User(email=email, password_hash=hash_password(data.password))
    apply_profile(user, data)
    db.add(user)
    db.commit()     # after commit, user.id is filled in by the database
    return TokenOut(token=create_token(db, user))


@router.post("/auth/login", response_model=TokenOut)
def login(data: LoginRequest, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == data.email.strip().lower()))
    if user is None or not verify_password(data.password, user.password_hash):
        # Same message for both cases, so attackers can't learn which emails exist.
        raise HTTPException(status_code=401, detail="Wrong email or password")
    return TokenOut(token=create_token(db, user))


@router.get("/profile", response_model=ProfileOut)
def get_profile(user: User = Depends(current_user)):
    return to_profile(user)


@router.put("/profile", response_model=ProfileOut)
def update_profile(data: ProfileUpdate, user: User = Depends(current_user), db: Session = Depends(get_db)):
    # FastAPI reuses one get_db() session per request, so `user` already belongs to `db`.
    apply_profile(user, data)
    db.commit()
    return to_profile(user)
