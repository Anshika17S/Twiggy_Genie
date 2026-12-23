from datetime import datetime, timedelta, timezone
import secrets

from fastapi import HTTPException
from sqlalchemy import update
from sqlalchemy.orm import Session

from .config import (
    HIGH_VALUE_ORDER_THRESHOLD,
    ORDER_CONFIRMATION_TTL_MINUTES,
    get_sim_speed,
)
from .delivery import cart_eta
from .models import (
    Cart,
    CartItem,
    Dish,
    Order,
    OrderConfirmation,
    OrderItem,
    Restaurant,
    User,
    utcnow,
)
from .safety import dish_allowed

ORDER_LIFECYCLE = (
    "PLACED",
    "ACCEPTED",
    "PREPARING",
    "OUT_FOR_DELIVERY",
    "DELIVERED",
)
_CANCELLABLE_STATUSES = ("PLACED", "ACCEPTED")


def _as_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _load_validated_cart(
    db: Session, user: User
) -> tuple[Cart, Restaurant, list[dict], float, int]:
    """Load and validate user's cart; return (cart, restaurant, items, total, eta_minutes)."""
    cart = db.query(Cart).filter(Cart.user_id == user.id).first()
    if cart is None:
        raise HTTPException(status_code=400, detail="Your cart is empty.")

    cart_items = (
        db.query(CartItem)
        .filter(CartItem.cart_id == cart.id)
        .order_by(CartItem.dish_id.asc())
        .all()
    )
    if not cart_items:
        raise HTTPException(status_code=400, detail="Your cart is empty.")

    dish_ids = [ci.dish_id for ci in cart_items]
    dishes_by_id = {
        d.id: d for d in db.query(Dish).filter(Dish.id.in_(dish_ids)).all()
    }

    restaurant_id = cart.restaurant_id
    items: list[dict] = []
    prep_times: list[int] = []
    total = 0.0

    for ci in cart_items:
        dish = dishes_by_id.get(ci.dish_id)
        if dish is None:
            raise HTTPException(
                status_code=404, detail=f"Dish '{ci.dish_id}' no longer exists."
            )
        if restaurant_id is None:
            restaurant_id = dish.restaurant_id
        if dish.restaurant_id != restaurant_id:
            raise HTTPException(
                status_code=409,
                detail="Cart contains items from multiple restaurants. Clear your cart first.",
            )
        allowed, reason = dish_allowed(user, dish)
        if not allowed:
            raise HTTPException(
                status_code=400,
                detail=f"Dish '{dish.name}' ({dish.id}) is not allowed: {reason}",
            )
        price = round(float(dish.price), 2)
        line_total = round(price * ci.quantity, 2)
        total += line_total
        prep_times.append(dish.prep_minutes)
        items.append(
            {
                "dish_id": dish.id,
                "name": dish.name,
                "price": price,
                "quantity": ci.quantity,
                "line_total": line_total,
                "prep_minutes": dish.prep_minutes,
            }
        )

    restaurant = (
        db.query(Restaurant).filter(Restaurant.id == restaurant_id).first()
        if restaurant_id is not None
        else None
    )
    if restaurant is None:
        raise HTTPException(status_code=404, detail="Restaurant not found.")
    if not restaurant.is_open:
        raise HTTPException(
            status_code=409,
            detail=f"Restaurant '{restaurant.name}' is currently closed.",
        )

    eta_minutes = cart_eta(prep_times, user, restaurant, db=db) or 0
    return cart, restaurant, items, round(total, 2), eta_minutes


def _build_snapshot_items(items: list[dict]) -> list[dict]:
    return sorted(
        [
            {
                "dish_id": item["dish_id"],
                "name": item["name"],
                "price": round(float(item["price"]), 2),
                "quantity": int(item["quantity"]),
                "prep_minutes": int(item["prep_minutes"]),
            }
            for item in items
        ],
        key=lambda x: x["dish_id"],
    )


def _compute_status(order: Order, now: datetime, sim_speed: float) -> str:
    if order.status == "CANCELLED" or order.status == "DELIVERED":
        return order.status

    total_sim_seconds = max((order.eta_minutes * 60.0) / sim_speed, 0.001)
    elapsed_seconds = max((now - _as_utc(order.created_at)).total_seconds(), 0.0)
    progress = elapsed_seconds / total_sim_seconds

    if progress < 0.25:
        computed = "PLACED"
    elif progress < 0.50:
        computed = "ACCEPTED"
    elif progress < 0.75:
        computed = "PREPARING"
    elif progress < 1.0:
        computed = "OUT_FOR_DELIVERY"
    else:
        computed = "DELIVERED"

    try:
        current_idx = ORDER_LIFECYCLE.index(order.status)
        computed_idx = ORDER_LIFECYCLE.index(computed)
    except ValueError:
        return order.status

    return computed if computed_idx > current_idx else order.status


def _refresh_order_statuses(
    db: Session, orders: list[Order], sim_speed: float | None = None
) -> None:
    if not orders:
        return
    speed = get_sim_speed() if sim_speed is None else sim_speed
    now = utcnow()
    changed = False
    for order in orders:
        new_status = _compute_status(order, now, speed)
        if new_status != order.status:
            order.status = new_status
            order.updated_at = now
            changed = True
    if changed:
        db.commit()
        for order in orders:
            db.refresh(order)


def _serialize_order(db: Session, order: Order) -> dict:
    order_items = (
        db.query(OrderItem)
        .filter(OrderItem.order_id == order.id)
        .order_by(OrderItem.id.asc())
        .all()
    )
    return {
        "id": order.id,
        "restaurant_id": order.restaurant_id,
        "status": order.status,
        "total": round(float(order.total), 2),
        "eta_minutes": order.eta_minutes,
        "created_at": order.created_at,
        "updated_at": order.updated_at,
        "items": [
            {
                "dish_id": oi.dish_id,
                "name": oi.name,
                "price": round(float(oi.price), 2),
                "quantity": oi.quantity,
                "line_total": round(float(oi.price) * oi.quantity, 2),
            }
            for oi in order_items
        ],
    }


def preview_order(db: Session, user: User) -> dict:
    _, restaurant, items, total, eta_minutes = _load_validated_cart(db, user)

    now = utcnow()
    expires_at = now + timedelta(minutes=ORDER_CONFIRMATION_TTL_MINUTES)
    snapshot = {
        "restaurant_id": restaurant.id,
        "items": _build_snapshot_items(items),
    }

    # Invalidate older unused confirmations for this user before creating a new one.
    db.execute(
        update(OrderConfirmation)
        .where(
            OrderConfirmation.user_id == user.id,
            OrderConfirmation.used.is_(False),
        )
        .values(used=True)
    )

    confirmation = OrderConfirmation(
        id=secrets.token_urlsafe(24),
        user_id=user.id,
        cart_snapshot=snapshot,
        total=total,
        created_at=now,
        expires_at=expires_at,
        used=False,
    )
    db.add(confirmation)
    db.commit()

    over_budget = user.default_budget is not None and total > float(user.default_budget)
    requires_high_value_confirm = total > HIGH_VALUE_ORDER_THRESHOLD

    return {
        "confirmation_id": confirmation.id,
        "items": items,
        "total": total,
        "eta_minutes": eta_minutes,
        "expires_at": expires_at,
        "over_budget": over_budget,
        "requires_high_value_confirm": requires_high_value_confirm,
    }


def place_order(
    db: Session,
    user: User,
    confirmation_id: str,
    confirm_high_value: bool = False,
) -> dict:
    cid = (confirmation_id or "").strip()
    if not cid:
        raise HTTPException(
            status_code=400, detail="confirmation_id is required to place an order."
        )

    now = utcnow()

    try:
        # Atomic conditional claim inside the same transaction that creates the order.
        claim = db.execute(
            update(OrderConfirmation)
            .where(
                OrderConfirmation.id == cid,
                OrderConfirmation.user_id == user.id,
                OrderConfirmation.used.is_(False),
                OrderConfirmation.expires_at > now,
            )
            .values(used=True)
        )
        if claim.rowcount != 1:
            db.rollback()
            existing = (
                db.query(OrderConfirmation)
                .filter(
                    OrderConfirmation.id == cid,
                    OrderConfirmation.user_id == user.id,
                )
                .first()
            )
            if existing is None:
                # Missing OR belongs to another user -> always 404.
                raise HTTPException(status_code=404, detail="Confirmation not found.")
            if existing.used:
                raise HTTPException(
                    status_code=409,
                    detail="Confirmation has already been used or invalidated. Please preview again.",
                )
            if _as_utc(existing.expires_at) <= now:
                raise HTTPException(
                    status_code=400,
                    detail="Confirmation has expired. Please preview again.",
                )
            raise HTTPException(
                status_code=409,
                detail="Confirmation is no longer valid. Please preview again.",
            )

        confirmation = (
            db.query(OrderConfirmation)
            .filter(
                OrderConfirmation.id == cid,
                OrderConfirmation.user_id == user.id,
            )
            .one()
        )

        # Re-validate current cart (non-empty, restaurant open, every item passes dish_allowed).
        cart, restaurant, current_items, current_total, eta_minutes = (
            _load_validated_cart(db, user)
        )

        snapshot = confirmation.cart_snapshot or {}
        if snapshot.get("restaurant_id") != restaurant.id:
            raise HTTPException(
                status_code=409,
                detail="Cart no longer matches the preview snapshot. Please preview your order again.",
            )

        snap_items = sorted(snapshot.get("items") or [], key=lambda x: x["dish_id"])
        curr_items_sorted = _build_snapshot_items(current_items)

        snap_qty = [(i["dish_id"], int(i["quantity"])) for i in snap_items]
        curr_qty = [(i["dish_id"], int(i["quantity"])) for i in curr_items_sorted]
        if snap_qty != curr_qty:
            raise HTTPException(
                status_code=409,
                detail="Cart no longer matches the preview snapshot. Please preview your order again.",
            )

        snap_prices = [
            (i["dish_id"], round(float(i["price"]), 2)) for i in snap_items
        ]
        curr_prices = [
            (i["dish_id"], round(float(i["price"]), 2)) for i in curr_items_sorted
        ]
        if snap_prices != curr_prices:
            raise HTTPException(
                status_code=409,
                detail="Dish prices have changed since your preview. Please preview your order again.",
            )

        order_total = round(float(confirmation.total), 2)
        if order_total != current_total:
            raise HTTPException(
                status_code=409,
                detail="Order total no longer matches the preview snapshot. Please preview your order again.",
            )

        if order_total > HIGH_VALUE_ORDER_THRESHOLD and not confirm_high_value:
            raise HTTPException(
                status_code=400,
                detail=(
                    f"Order total ({order_total}) exceeds {HIGH_VALUE_ORDER_THRESHOLD:.0f}. "
                    "Set confirm_high_value=true to place this order."
                ),
            )

        order = Order(
            user_id=user.id,
            restaurant_id=restaurant.id,
            status="PLACED",
            total=order_total,
            eta_minutes=eta_minutes,
            created_at=now,
            updated_at=now,
        )
        db.add(order)
        db.flush()

        for item in curr_items_sorted:
            db.add(
                OrderItem(
                    order_id=order.id,
                    dish_id=item["dish_id"],
                    name=item["name"],
                    price=item["price"],
                    quantity=item["quantity"],
                )
            )

        # Empty the user's cart in the same transaction.
        db.query(CartItem).filter(CartItem.cart_id == cart.id).delete()
        cart.restaurant_id = None
        cart.updated_at = now

        db.commit()
        db.refresh(order)
    except HTTPException:
        db.rollback()
        raise
    except Exception:
        db.rollback()
        raise

    return _serialize_order(db, order)


def list_orders(db: Session, user: User) -> list[dict]:
    orders = (
        db.query(Order)
        .filter(Order.user_id == user.id)
        .order_by(Order.created_at.desc(), Order.id.desc())
        .all()
    )
    _refresh_order_statuses(db, orders)
    return [_serialize_order(db, order) for order in orders]


def get_order(db: Session, user: User, order_id: int) -> dict:
    order = (
        db.query(Order)
        .filter(Order.id == order_id, Order.user_id == user.id)
        .first()
    )
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found.")
    _refresh_order_statuses(db, [order])
    return _serialize_order(db, order)


def cancel_order(db: Session, user: User, order_id: int) -> dict:
    order = (
        db.query(Order)
        .filter(Order.id == order_id, Order.user_id == user.id)
        .first()
    )
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found.")

    _refresh_order_statuses(db, [order])
    if order.status not in _CANCELLABLE_STATUSES:
        raise HTTPException(
            status_code=409,
            detail=f"Order cannot be cancelled while in status '{order.status}'.",
        )

    order.status = "CANCELLED"
    order.updated_at = utcnow()
    db.commit()
    db.refresh(order)
    return _serialize_order(db, order)
