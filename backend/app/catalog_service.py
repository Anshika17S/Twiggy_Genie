from collections import defaultdict

from fastapi import HTTPException
from sqlalchemy import func
from sqlalchemy.orm import Session

from .delivery import eta, get_city_centroid
from .models import Dish, Restaurant, User
from .safety import dish_allowed
from .schemas import DishSummaryResponse, MenuDishResponse, RestaurantSearchResult

ALLOWED_SORTS = ("eta", "rating", "price")


def validate_spice(value: int | None, name: str) -> None:
    if value is not None and not (0 <= value <= 5):
        raise HTTPException(
            status_code=400, detail=f"{name} must be between 0 and 5."
        )


def search_restaurants(
    db: Session,
    current_user: User,
    *,
    city: str | None = None,
    cuisine: str | None = None,
    min_rating: float | None = None,
    max_price: float | None = None,
    min_spice: int | None = None,
    max_spice: int | None = None,
    max_eta: int | None = None,
    veg_only: bool = False,
    q: str | None = None,
    include_closed: bool = False,
    sort: str = "rating",
) -> list[RestaurantSearchResult]:
    sort_key = sort.strip().lower()
    if sort_key not in ALLOWED_SORTS:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid sort '{sort}'. Allowed values: {', '.join(ALLOWED_SORTS)}.",
        )
    validate_spice(min_spice, "min_spice")
    validate_spice(max_spice, "max_spice")
    if min_spice is not None and max_spice is not None and min_spice > max_spice:
        raise HTTPException(
            status_code=400, detail="min_spice cannot be greater than max_spice."
        )

    query = db.query(Restaurant)

    target_city = (
        city.strip() if city is not None and city.strip() else current_user.city
    )
    if target_city:
        query = query.filter(func.lower(Restaurant.city) == target_city.strip().lower())
    if cuisine and cuisine.strip():
        query = query.filter(Restaurant.cuisine.ilike(f"%{cuisine.strip()}%"))
    if min_rating is not None:
        query = query.filter(Restaurant.rating >= min_rating)
    if not include_closed:
        query = query.filter(Restaurant.is_open.is_(True))

    restaurants = query.all()
    if not restaurants:
        return []

    rest_ids = [r.id for r in restaurants]
    all_dishes = db.query(Dish).filter(Dish.restaurant_id.in_(rest_ids)).all()
    dishes_by_rest: dict[str, list[Dish]] = defaultdict(list)
    for dish in all_dishes:
        dishes_by_rest[dish.restaurant_id].append(dish)

    fallback_location = None
    if current_user.lat is None or current_user.lng is None:
        fallback_location = get_city_centroid(db, current_user.city)

    q_lower = q.strip().lower() if q and q.strip() else None
    ranked: list[tuple[tuple, RestaurantSearchResult]] = []

    for rest in restaurants:
        rest_name_matches = q_lower is not None and q_lower in rest.name.lower()
        matching_dishes: list[Dish] = []

        for dish in dishes_by_rest.get(rest.id, []):
            allowed, _ = dish_allowed(current_user, dish)
            if not allowed:
                continue
            if veg_only and dish.veg_type != "veg":
                continue
            if max_price is not None and dish.price > max_price:
                continue
            if min_spice is not None and dish.spice_level < min_spice:
                continue
            if max_spice is not None and dish.spice_level > max_spice:
                continue
            if q_lower is not None and not rest_name_matches:
                if q_lower not in dish.name.lower():
                    continue
            matching_dishes.append(dish)

        if not matching_dishes:
            continue

        min_prep = min(d.prep_minutes for d in matching_dishes)
        eta_minutes = eta(
            min_prep, current_user, rest, fallback_location=fallback_location
        )
        if max_eta is not None and eta_minutes > max_eta:
            continue

        if sort_key == "price":
            matching_dishes.sort(key=lambda d: (d.price, -d.rating))
            sort_tuple = (float(matching_dishes[0].price), -rest.rating, eta_minutes)
        elif sort_key == "eta":
            matching_dishes.sort(key=lambda d: (d.prep_minutes, -d.rating))
            sort_tuple = (eta_minutes, -rest.rating, float(matching_dishes[0].price))
        else:
            matching_dishes.sort(key=lambda d: (-d.rating, d.price))
            sort_tuple = (-rest.rating, eta_minutes, float(matching_dishes[0].price))

        result = RestaurantSearchResult(
            id=rest.id,
            name=rest.name,
            cuisine=rest.cuisine,
            rating=rest.rating,
            is_open=rest.is_open,
            price_band=rest.price_band,
            eta_minutes=eta_minutes,
            dishes=[DishSummaryResponse.model_validate(d) for d in matching_dishes[:3]],
        )
        ranked.append((sort_tuple, result))

    ranked.sort(key=lambda item: item[0])
    return [item[1] for item in ranked]


def get_menu(
    db: Session,
    current_user: User,
    restaurant_id: str,
    *,
    include_blocked: bool = False,
    max_price: float | None = None,
    max_spice: int | None = None,
    veg_only: bool = False,
) -> list[MenuDishResponse]:
    validate_spice(max_spice, "max_spice")

    restaurant = db.query(Restaurant).filter(Restaurant.id == restaurant_id).first()
    if restaurant is None:
        raise HTTPException(status_code=404, detail="Restaurant not found.")

    query = db.query(Dish).filter(Dish.restaurant_id == restaurant_id)
    if max_price is not None:
        query = query.filter(Dish.price <= max_price)
    if max_spice is not None:
        query = query.filter(Dish.spice_level <= max_spice)
    if veg_only:
        query = query.filter(Dish.veg_type == "veg")

    dishes = query.order_by(Dish.id.asc()).all()
    results: list[MenuDishResponse] = []
    for dish in dishes:
        allowed, reason = dish_allowed(current_user, dish)
        if not allowed and not include_blocked:
            continue
        results.append(
            MenuDishResponse(
                id=dish.id,
                restaurant_id=dish.restaurant_id,
                name=dish.name,
                veg_type=dish.veg_type,
                jain_friendly=dish.jain_friendly,
                spice_level=dish.spice_level,
                allergens=list(dish.allergens or []),
                price=float(dish.price),
                prep_minutes=dish.prep_minutes,
                rating=dish.rating,
                allowed=allowed,
                reason=reason,
            )
        )
    return results
