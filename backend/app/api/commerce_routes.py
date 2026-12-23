from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.auth import current_user
from app.commerce_schemas import AddToCartIn, CartOut, MenuOut, SearchFilters, SearchResult, SetQuantityIn
from app.db import get_db
from app.models import User
from app.services import cart, search

router = APIRouter(prefix="/api", tags=["commerce"])

# Thin wrappers: all the real logic is in app/services, so the MCP tools can reuse it.


@router.get("/restaurants", response_model=SearchResult)
def search_restaurants(
    filters: Annotated[SearchFilters, Query()],
    user: User = Depends(current_user), db: Session = Depends(get_db),
):
    return search.search(db, user, filters)


@router.get("/restaurants/{restaurant_id}/menu", response_model=MenuOut)
def get_menu(restaurant_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return search.get_menu(db, user, restaurant_id)


@router.get("/cart", response_model=CartOut)
def view_cart(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return cart.view(db, user)


@router.post("/cart/items", response_model=CartOut)
def add_to_cart(body: AddToCartIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return cart.add(db, user, body.dish_id, body.quantity, body.replace_cart)


@router.patch("/cart/items/{dish_id}", response_model=CartOut)
def set_quantity(dish_id: str, body: SetQuantityIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return cart.set_quantity(db, user, dish_id, body.quantity)


@router.delete("/cart/items/{dish_id}", response_model=CartOut)
def remove_from_cart(dish_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return cart.set_quantity(db, user, dish_id, 0)


@router.delete("/cart", response_model=CartOut)
def clear_cart(user: User = Depends(current_user), db: Session = Depends(get_db)):
    cart.clear(db, user)
    return cart.view(db, user)
