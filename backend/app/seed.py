import json
from pathlib import Path

from sqlalchemy import func, select

from app.db import Base, SessionLocal, engine
from app.models import Dish, Restaurant

# backend/app/seed.py -> go up 3 levels to the repo root, then into data/
DATA_DIR = Path(__file__).resolve().parents[2] / "data" / "twiggy_genie_v1"


def seed() -> None:
    """Create all tables, then load restaurants and dishes once (safe to run many times)."""
    Base.metadata.create_all(engine)   # makes any missing tables; never deletes data

    with SessionLocal() as db:
        already = db.scalar(select(func.count()).select_from(Restaurant))
        if already:
            print(f"Seed skipped: {already} restaurants already in the database.")
            return

        restaurants = json.loads((DATA_DIR / "restaurants.json").read_text(encoding="utf-8"))
        dishes = json.loads((DATA_DIR / "dishes.json").read_text(encoding="utf-8"))

        # The JSON keys match our column names exactly, so **row fills every column.
        db.add_all(Restaurant(**row) for row in restaurants)
        db.add_all(Dish(**row) for row in dishes)
        db.commit()
        print(f"Seeded {len(restaurants)} restaurants and {len(dishes)} dishes.")


if __name__ == "__main__":
    seed()
