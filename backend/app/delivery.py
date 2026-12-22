import math

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .models import Restaurant, User

_EARTH_RADIUS_KM = 6371.0


def haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    r_lat1 = math.radians(lat1)
    r_lat2 = math.radians(lat2)
    d_lat = math.radians(lat2 - lat1)
    d_lng = math.radians(lng2 - lng1)

    a = (
        math.sin(d_lat / 2) ** 2
        + math.cos(r_lat1) * math.cos(r_lat2) * math.sin(d_lng / 2) ** 2
    )
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    return _EARTH_RADIUS_KM * c


def travel_minutes(distance_km: float) -> int:
    if distance_km <= 0:
        return 0
    return math.ceil(distance_km * 3)


def get_city_centroid(db: Session, city: str | None) -> tuple[float, float] | None:
    if not city or not city.strip():
        return None
    row = db.execute(
        select(func.avg(Restaurant.lat), func.avg(Restaurant.lng)).where(
            func.lower(Restaurant.city) == city.strip().lower()
        )
    ).one()
    avg_lat, avg_lng = row
    if avg_lat is None or avg_lng is None:
        return None
    return float(avg_lat), float(avg_lng)


def resolve_user_location(
    user: User,
    *,
    db: Session | None = None,
    fallback_location: tuple[float, float] | None = None,
) -> tuple[float, float] | None:
    if user.lat is not None and user.lng is not None:
        return float(user.lat), float(user.lng)
    if fallback_location is not None:
        return fallback_location
    if db is not None:
        return get_city_centroid(db, user.city)
    return None


def eta(
    prep_minutes: int,
    user: User,
    restaurant: Restaurant,
    *,
    db: Session | None = None,
    fallback_location: tuple[float, float] | None = None,
) -> int:
    location = resolve_user_location(
        user, db=db, fallback_location=fallback_location
    )
    if location is None:
        travel = 0
    else:
        distance = haversine_km(
            location[0], location[1], restaurant.lat, restaurant.lng
        )
        travel = travel_minutes(distance)
    return int(prep_minutes) + travel


def cart_eta(
    prep_minutes_list: list[int],
    user: User,
    restaurant: Restaurant,
    *,
    db: Session | None = None,
    fallback_location: tuple[float, float] | None = None,
) -> int | None:
    if not prep_minutes_list:
        return None
    return eta(
        max(prep_minutes_list),
        user,
        restaurant,
        db=db,
        fallback_location=fallback_location,
    )
