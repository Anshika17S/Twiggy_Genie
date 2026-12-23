from collections import defaultdict
from contextlib import asynccontextmanager
import os

from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import func
from sqlalchemy.orm import Session

from .database import get_db, init_db
from .delivery import cart_eta, eta, get_city_centroid
from .models import Cart, CartItem, Dish, Restaurant, User, utcnow
from .order_service import (
    cancel_order,
    get_order,
    list_orders,
    place_order,
    preview_order,
)
from .safety import dish_allowed
from .schemas import (
    AddCartItemRequest,
    CartItemResponse,
    CartResponse,
    CartRestaurantResponse,
    DishSummaryResponse,
    EvalTokenRequest,
    LoginRequest,
    MenuDishResponse,
    OrderPreviewResponse,
    OrderResponse,
    PlaceOrderRequest,
    ProfileResponse,
    ProfileUpdateRequest,
    RestaurantSearchResult,
    SignupRequest,
    TokenResponse,
    UpdateCartItemRequest,
)
from .security import (
    create_auth_token,
    get_current_user,
    hash_password,
    verify_password,
)
from .validation import (
    normalize_allergens,
    normalize_diet,
    normalize_email,
    validate_budget,
    validate_city,
)


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    yield


app = FastAPI(title="Twiggy Genie API", lifespan=lifespan)

_raw_cors_origins = os.getenv("CORS_ORIGINS", "*").strip()
_cors_origins = [o.strip() for o in _raw_cors_origins.split(",") if o.strip()] or ["*"]
app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}

_ALLOWED_SORTS = ("eta", "rating", "price")
_MIN_QTY = 1
_MAX_QTY = 20


def _validate_spice(value: int | None, name: str) -> None:
    if value is not None and not (0 <= value <= 5):
        raise HTTPException(
            status_code=400, detail=f"{name} must be between 0 and 5."
        )


def _build_cart_response(db: Session, user: User, cart: Cart | None) -> CartResponse:
    if cart is None:
        return CartResponse(items=[], subtotal=0.0, restaurant=None, eta_minutes=None)

    cart_items = (
        db.query(CartItem)
        .filter(CartItem.cart_id == cart.id)
        .order_by(CartItem.id.asc())
        .all()
    )
    if not cart_items:
        return CartResponse(items=[], subtotal=0.0, restaurant=None, eta_minutes=None)

    dish_ids = [ci.dish_id for ci in cart_items]
    dishes_by_id = {
        d.id: d for d in db.query(Dish).filter(Dish.id.in_(dish_ids)).all()
    }

    items: list[CartItemResponse] = []
    prep_times: list[int] = []
    subtotal = 0.0
    restaurant_id = cart.restaurant_id

    for ci in cart_items:
        dish = dishes_by_id.get(ci.dish_id)
        if dish is None:
            continue
        if restaurant_id is None:
            restaurant_id = dish.restaurant_id
        allowed, reason = dish_allowed(user, dish)
        line_total = round(float(dish.price) * ci.quantity, 2)
        subtotal += line_total
        prep_times.append(dish.prep_minutes)
        items.append(
            CartItemResponse(
                dish_id=dish.id,
                name=dish.name,
                price=float(dish.price),
                quantity=ci.quantity,
                line_total=line_total,
                prep_minutes=dish.prep_minutes,
                veg_type=dish.veg_type,
                jain_friendly=dish.jain_friendly,
                allergens=list(dish.allergens or []),
                allowed=allowed,
                reason=reason,
            )
        )

    if not items:
        return CartResponse(items=[], subtotal=0.0, restaurant=None, eta_minutes=None)

    restaurant = (
        db.query(Restaurant).filter(Restaurant.id == restaurant_id).first()
        if restaurant_id is not None
        else None
    )
    eta_minutes = (
        cart_eta(prep_times, user, restaurant, db=db) if restaurant is not None else None
    )
    return CartResponse(
        items=items,
        subtotal=round(subtotal, 2),
        restaurant=(
            CartRestaurantResponse.model_validate(restaurant)
            if restaurant is not None
            else None
        ),
        eta_minutes=eta_minutes,
    )


@app.post("/api/auth/signup", response_model=TokenResponse, status_code=201)
def signup(payload: SignupRequest, db: Session = Depends(get_db)) -> TokenResponse:
    email = normalize_email(payload.email)
    if len(payload.password) < 6:
        raise HTTPException(
            status_code=400, detail="Password must be at least 6 characters."
        )

    existing = db.query(User.id).filter(User.email == email).first()
    if existing is not None:
        raise HTTPException(status_code=409, detail="Email is already registered.")

    diet = normalize_diet(payload.diet) if payload.diet is not None else None
    allergens = normalize_allergens(payload.allergens)
    city = validate_city(payload.city) if payload.city is not None else None
    default_budget = (
        validate_budget(payload.default_budget)
        if payload.default_budget is not None
        else None
    )

    user = User(
        email=email,
        password_hash=hash_password(payload.password),
        name=payload.name.strip() if payload.name is not None else None,
        address_text=payload.address_text,
        lat=payload.lat,
        lng=payload.lng,
        city=city,
        diet=diet,
        allergens=allergens,
        default_budget=default_budget,
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    token = create_auth_token(db, user.id)
    return TokenResponse(token=token)


@app.post("/api/auth/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)) -> TokenResponse:
    email = normalize_email(payload.email)
    user = db.query(User).filter(User.email == email).first()
    if (
        user is None
        or not user.password_hash
        or not verify_password(payload.password, user.password_hash)
    ):
        raise HTTPException(status_code=401, detail="Invalid email or password.")

    token = create_auth_token(db, user.id)
    return TokenResponse(token=token)


@app.get("/api/me", response_model=ProfileResponse)
def get_me(current_user: User = Depends(get_current_user)) -> ProfileResponse:
    return ProfileResponse.model_validate(current_user)


@app.put("/api/me", response_model=ProfileResponse)
def update_me(
    payload: ProfileUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ProfileResponse:
    fields = payload.model_fields_set

    if "address_text" in fields:
        current_user.address_text = payload.address_text
    if "lat" in fields:
        current_user.lat = payload.lat
    if "lng" in fields:
        current_user.lng = payload.lng
    if "city" in fields:
        current_user.city = (
            validate_city(payload.city) if payload.city is not None else None
        )
    if "diet" in fields:
        current_user.diet = (
            normalize_diet(payload.diet) if payload.diet is not None else None
        )
    if "allergens" in fields:
        current_user.allergens = normalize_allergens(payload.allergens)
    if "default_budget" in fields:
        current_user.default_budget = (
            validate_budget(payload.default_budget)
            if payload.default_budget is not None
            else None
        )

    db.add(current_user)
    db.commit()
    db.refresh(current_user)
    return ProfileResponse.model_validate(current_user)


@app.post("/api/eval/token", response_model=TokenResponse)
def create_eval_token(
    payload: EvalTokenRequest, db: Session = Depends(get_db)
) -> TokenResponse:
    diet = normalize_diet(payload.diet)
    allergens = normalize_allergens(payload.allergens)
    city = validate_city(payload.city)
    budget = validate_budget(payload.budget)

    user = User(
        email=None,
        password_hash=None,
        city=city,
        diet=diet,
        allergens=allergens,
        default_budget=budget,
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    token = create_auth_token(db, user.id)
    return TokenResponse(token=token)


@app.get("/api/restaurants", response_model=list[RestaurantSearchResult])
def search_restaurants(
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
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[RestaurantSearchResult]:
    sort_key = sort.strip().lower()
    if sort_key not in _ALLOWED_SORTS:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid sort '{sort}'. Allowed values: {', '.join(_ALLOWED_SORTS)}.",
        )
    _validate_spice(min_spice, "min_spice")
    _validate_spice(max_spice, "max_spice")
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


@app.get("/api/restaurants/{restaurant_id}/menu", response_model=list[MenuDishResponse])
def get_menu(
    restaurant_id: str,
    include_blocked: bool = False,
    max_price: float | None = None,
    max_spice: int | None = None,
    veg_only: bool = False,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[MenuDishResponse]:
    _validate_spice(max_spice, "max_spice")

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


@app.get("/api/cart", response_model=CartResponse)
def get_cart(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CartResponse:
    cart = db.query(Cart).filter(Cart.user_id == current_user.id).first()
    return _build_cart_response(db, current_user, cart)


@app.post("/api/cart/items", response_model=CartResponse)
def add_cart_item(
    payload: AddCartItemRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CartResponse:
    if not (_MIN_QTY <= payload.quantity <= _MAX_QTY):
        raise HTTPException(
            status_code=400, detail=f"quantity must be between {_MIN_QTY} and {_MAX_QTY}."
        )

    dish = db.query(Dish).filter(Dish.id == payload.dish_id).first()
    if dish is None:
        raise HTTPException(status_code=404, detail="Dish not found.")

    restaurant = db.query(Restaurant).filter(Restaurant.id == dish.restaurant_id).first()
    if restaurant is None:
        raise HTTPException(status_code=404, detail="Restaurant not found.")

    if not restaurant.is_open:
        raise HTTPException(
            status_code=409,
            detail=f"Restaurant '{restaurant.name}' is currently closed.",
        )

    allowed, reason = dish_allowed(current_user, dish)
    if not allowed:
        raise HTTPException(
            status_code=400, detail=reason or "Dish is not allowed for your profile."
        )

    cart = db.query(Cart).filter(Cart.user_id == current_user.id).first()
    if cart is None:
        cart = Cart(
            user_id=current_user.id,
            restaurant_id=dish.restaurant_id,
            updated_at=utcnow(),
        )
        db.add(cart)
        db.flush()
    else:
        existing_count = (
            db.query(func.count(CartItem.id))
            .filter(CartItem.cart_id == cart.id)
            .scalar()
            or 0
        )
        if (
            existing_count > 0
            and cart.restaurant_id is not None
            and cart.restaurant_id != dish.restaurant_id
        ):
            raise HTTPException(
                status_code=409,
                detail=(
                    "Cart contains items from another restaurant. "
                    "Clear your cart before adding dishes from a different restaurant."
                ),
            )
        cart.restaurant_id = dish.restaurant_id

    existing_item = (
        db.query(CartItem)
        .filter(CartItem.cart_id == cart.id, CartItem.dish_id == dish.id)
        .first()
    )
    if existing_item is not None:
        new_qty = existing_item.quantity + payload.quantity
        if new_qty > _MAX_QTY:
            raise HTTPException(
                status_code=400,
                detail=f"quantity must be between {_MIN_QTY} and {_MAX_QTY} per item.",
            )
        existing_item.quantity = new_qty
    else:
        db.add(
            CartItem(cart_id=cart.id, dish_id=dish.id, quantity=payload.quantity)
        )

    cart.updated_at = utcnow()
    db.commit()
    db.refresh(cart)
    return _build_cart_response(db, current_user, cart)


@app.patch("/api/cart/items/{dish_id}", response_model=CartResponse)
def update_cart_item(
    dish_id: str,
    payload: UpdateCartItemRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CartResponse:
    if not (0 <= payload.quantity <= _MAX_QTY):
        raise HTTPException(
            status_code=400, detail=f"quantity must be between 0 and {_MAX_QTY}."
        )

    cart = db.query(Cart).filter(Cart.user_id == current_user.id).first()
    if cart is None:
        raise HTTPException(status_code=404, detail="Item not found in cart.")

    cart_item = (
        db.query(CartItem)
        .filter(CartItem.cart_id == cart.id, CartItem.dish_id == dish_id)
        .first()
    )
    if cart_item is None:
        raise HTTPException(status_code=404, detail="Item not found in cart.")

    if payload.quantity == 0:
        db.delete(cart_item)
        db.flush()
        remaining = (
            db.query(func.count(CartItem.id))
            .filter(CartItem.cart_id == cart.id)
            .scalar()
            or 0
        )
        if remaining == 0:
            cart.restaurant_id = None
    else:
        cart_item.quantity = payload.quantity

    cart.updated_at = utcnow()
    db.commit()
    db.refresh(cart)
    return _build_cart_response(db, current_user, cart)


@app.delete("/api/cart", response_model=CartResponse)
def clear_cart(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CartResponse:
    cart = db.query(Cart).filter(Cart.user_id == current_user.id).first()
    if cart is not None:
        db.query(CartItem).filter(CartItem.cart_id == cart.id).delete()
        cart.restaurant_id = None
        cart.updated_at = utcnow()
        db.commit()
    return CartResponse(items=[], subtotal=0.0, restaurant=None, eta_minutes=None)


@app.post("/api/orders/preview", response_model=OrderPreviewResponse)
def preview_current_order(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> OrderPreviewResponse:
    return OrderPreviewResponse.model_validate(preview_order(db, current_user))


@app.post("/api/orders", response_model=OrderResponse, status_code=201)
def create_order(
    payload: PlaceOrderRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> OrderResponse:
    return OrderResponse.model_validate(
        place_order(
            db,
            current_user,
            confirmation_id=payload.confirmation_id,
            confirm_high_value=payload.confirm_high_value,
        )
    )


@app.get("/api/orders", response_model=list[OrderResponse])
def get_my_orders(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[OrderResponse]:
    return [OrderResponse.model_validate(o) for o in list_orders(db, current_user)]


@app.get("/api/orders/{order_id}", response_model=OrderResponse)
def get_my_order(
    order_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> OrderResponse:
    return OrderResponse.model_validate(get_order(db, current_user, order_id))


@app.post("/api/orders/{order_id}/cancel", response_model=OrderResponse)
def cancel_my_order(
    order_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> OrderResponse:
    return OrderResponse.model_validate(cancel_order(db, current_user, order_id))
