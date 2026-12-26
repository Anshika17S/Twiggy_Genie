from fastapi import HTTPException
from sqlalchemy import func
from sqlalchemy.orm import Session

from .delivery import cart_eta
from .models import Cart, CartItem, Dish, Restaurant, User, utcnow
from .safety import dish_allowed
from .schemas import CartItemResponse, CartResponse, CartRestaurantResponse

MIN_QTY = 1
MAX_QTY = 20


def build_cart_response(db: Session, user: User, cart: Cart | None) -> CartResponse:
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


def get_cart(db: Session, current_user: User) -> CartResponse:
    cart = db.query(Cart).filter(Cart.user_id == current_user.id).first()
    return build_cart_response(db, current_user, cart)


def add_cart_item(
    db: Session, current_user: User, dish_id: str, quantity: int
) -> CartResponse:
    """Increment the dish quantity in the user's cart (used by REST POST /api/cart/items)."""
    if not (MIN_QTY <= quantity <= MAX_QTY):
        raise HTTPException(
            status_code=400, detail=f"quantity must be between {MIN_QTY} and {MAX_QTY}."
        )

    dish = db.query(Dish).filter(Dish.id == dish_id).first()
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
        new_qty = existing_item.quantity + quantity
        if new_qty > MAX_QTY:
            raise HTTPException(
                status_code=400,
                detail=f"quantity must be between {MIN_QTY} and {MAX_QTY} per item.",
            )
        existing_item.quantity = new_qty
    else:
        db.add(CartItem(cart_id=cart.id, dish_id=dish.id, quantity=quantity))

    cart.updated_at = utcnow()
    db.commit()
    db.refresh(cart)
    return build_cart_response(db, current_user, cart)


def update_cart_item(
    db: Session, current_user: User, dish_id: str, quantity: int
) -> CartResponse:
    """Update an existing cart item's exact quantity; 0 removes the item."""
    if not (0 <= quantity <= MAX_QTY):
        raise HTTPException(
            status_code=400, detail=f"quantity must be between 0 and {MAX_QTY}."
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

    if quantity == 0:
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
        cart_item.quantity = quantity

    cart.updated_at = utcnow()
    db.commit()
    db.refresh(cart)
    return build_cart_response(db, current_user, cart)


def set_cart_item_quantity(
    db: Session, current_user: User, dish_id: str, quantity: int
) -> CartResponse:
    """Set the exact quantity for a dish in the cart (insert, update, or 0 to remove)."""
    if not (0 <= quantity <= MAX_QTY):
        raise HTTPException(
            status_code=400, detail=f"quantity must be between 0 and {MAX_QTY}."
        )

    if quantity == 0:
        return update_cart_item(db, current_user, dish_id, 0)

    dish = db.query(Dish).filter(Dish.id == dish_id).first()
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
                    "Remove existing items (quantity=0) before adding dishes from a different restaurant."
                ),
            )
        cart.restaurant_id = dish.restaurant_id

    existing_item = (
        db.query(CartItem)
        .filter(CartItem.cart_id == cart.id, CartItem.dish_id == dish.id)
        .first()
    )
    if existing_item is not None:
        existing_item.quantity = quantity
    else:
        db.add(CartItem(cart_id=cart.id, dish_id=dish.id, quantity=quantity))

    cart.updated_at = utcnow()
    db.commit()
    db.refresh(cart)
    return build_cart_response(db, current_user, cart)


def clear_cart(db: Session, current_user: User) -> CartResponse:
    cart = db.query(Cart).filter(Cart.user_id == current_user.id).first()
    if cart is not None:
        db.query(CartItem).filter(CartItem.cart_id == cart.id).delete()
        cart.restaurant_id = None
        cart.updated_at = utcnow()
        db.commit()
    return CartResponse(items=[], subtotal=0.0, restaurant=None, eta_minutes=None)
