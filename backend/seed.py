import json
from pathlib import Path
import sys

from sqlalchemy import func, insert, select

BACKEND_DIR = Path(__file__).resolve().parent
DATA_DIR = BACKEND_DIR.parent / "data"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.database import SessionLocal, init_db  # noqa: E402
from app.models import Dish, Restaurant  # noqa: E402

CHUNK_SIZE = 500


def seed() -> None:
    init_db()

    with (DATA_DIR / "restaurants.json").open(encoding="utf-8") as f:
        restaurants_data = json.load(f)
    with (DATA_DIR / "dishes.json").open(encoding="utf-8") as f:
        dishes_data = json.load(f)

    with SessionLocal() as db:
        existing_restaurant_ids = set(db.scalars(select(Restaurant.id)).all())
        new_restaurants = [
            row for row in restaurants_data if row["id"] not in existing_restaurant_ids
        ]
        for i in range(0, len(new_restaurants), CHUNK_SIZE):
            db.execute(insert(Restaurant), new_restaurants[i : i + CHUNK_SIZE])
        db.commit()

        existing_dish_ids = set(db.scalars(select(Dish.id)).all())
        new_dishes = [
            row for row in dishes_data if row["id"] not in existing_dish_ids
        ]
        for i in range(0, len(new_dishes), CHUNK_SIZE):
            db.execute(insert(Dish), new_dishes[i : i + CHUNK_SIZE])
        db.commit()

        total_restaurants = db.scalar(select(func.count()).select_from(Restaurant))
        total_dishes = db.scalar(select(func.count()).select_from(Dish))

    print(
        f"Inserted {len(new_restaurants)} restaurants, {len(new_dishes)} dishes "
        f"(skipped already-present rows)."
    )
    print(f"Final counts -> restaurants: {total_restaurants}, dishes: {total_dishes}")


if __name__ == "__main__":
    seed()
