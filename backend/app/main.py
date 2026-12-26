import asyncio
from contextlib import asynccontextmanager
import json
import os
from pathlib import Path
import time

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy.orm import Session
from starlette.routing import Route

from .agent_service import (
    clear_chat_history as clear_chat_history_service,
    get_chat_history as get_chat_history_service,
    stream_chat_turn,
)

from .cart_service import (
    add_cart_item as add_cart_item_service,
    clear_cart as clear_cart_service,
    get_cart as get_cart_service,
    update_cart_item as update_cart_item_service,
)
from .catalog_service import (
    get_menu as get_menu_service,
    search_restaurants as search_restaurants_service,
)
from .database import SessionLocal, get_db, init_db
from .mcp_server import mcp, mcp_asgi_app
from .models import User
from .order_service import (
    cancel_order,
    get_order,
    list_orders,
    place_order,
    preview_order,
)
from .schemas import (
    AddCartItemRequest,
    CartResponse,
    ChatHistoryResponse,
    ChatRequest,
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
    authenticate_bearer_header,
    authenticate_token_value,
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
    async with mcp.session_manager.run():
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

WEB_DIR = Path(__file__).resolve().parents[2] / "frontend"
ORDER_TRACKING_POLL_SECONDS = 2.0


@app.get("/", include_in_schema=False)
def web_home() -> FileResponse:
    return FileResponse(WEB_DIR / "index.html")


app.mount("/static", StaticFiles(directory=WEB_DIR), name="web-static")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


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
    return search_restaurants_service(
        db,
        current_user,
        city=city,
        cuisine=cuisine,
        min_rating=min_rating,
        max_price=max_price,
        min_spice=min_spice,
        max_spice=max_spice,
        max_eta=max_eta,
        veg_only=veg_only,
        q=q,
        include_closed=include_closed,
        sort=sort,
    )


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
    return get_menu_service(
        db,
        current_user,
        restaurant_id,
        include_blocked=include_blocked,
        max_price=max_price,
        max_spice=max_spice,
        veg_only=veg_only,
    )


@app.get("/api/cart", response_model=CartResponse)
def get_cart(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CartResponse:
    return get_cart_service(db, current_user)


@app.post("/api/cart/items", response_model=CartResponse)
def add_cart_item(
    payload: AddCartItemRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CartResponse:
    return add_cart_item_service(db, current_user, payload.dish_id, payload.quantity)


@app.patch("/api/cart/items/{dish_id}", response_model=CartResponse)
def update_cart_item(
    dish_id: str,
    payload: UpdateCartItemRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CartResponse:
    return update_cart_item_service(db, current_user, dish_id, payload.quantity)


@app.delete("/api/cart", response_model=CartResponse)
def clear_cart(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CartResponse:
    return clear_cart_service(db, current_user)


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


def _extract_bearer_token(request: Request) -> str:
    header = request.headers.get("authorization", "")
    parts = header.strip().split()
    if len(parts) != 2 or parts[0].lower() != "bearer" or not parts[1]:
        raise HTTPException(
            status_code=401, detail="Missing or invalid Authorization header."
        )
    return parts[1]


async def _stream_order_status(order_id: int, raw_token: str):
    previous_status = None
    last_heartbeat = time.monotonic()
    while True:
        try:
            with SessionLocal() as db:
                user = authenticate_token_value(db, raw_token)
                order = get_order(db, user, order_id)
                event_data = {
                    "order_id": order["id"],
                    "status": order["status"],
                    "updated_at": order["updated_at"],
                }
        except HTTPException as exc:
            yield f"event: error\ndata: {json.dumps({'message': str(exc.detail)})}\n\n"
            return

        if event_data["status"] != previous_status:
            yield f"event: status\ndata: {json.dumps(event_data, default=str)}\n\n"
            previous_status = event_data["status"]
        elif time.monotonic() - last_heartbeat >= 15:
            yield ": keep-alive\n\n"
            last_heartbeat = time.monotonic()

        if event_data["status"] in {"DELIVERED", "CANCELLED"}:
            return
        await asyncio.sleep(ORDER_TRACKING_POLL_SECONDS)


@app.get("/api/orders/{order_id}/events")
def stream_order_tracking(order_id: int, request: Request) -> StreamingResponse:
    raw_token = _extract_bearer_token(request)
    db = SessionLocal()
    try:
        user = authenticate_bearer_header(db, request.headers.get("authorization"))
        get_order(db, user, order_id)
    finally:
        db.close()

    return StreamingResponse(
        _stream_order_status(order_id, raw_token),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )


@app.post("/api/chat")
async def chat_with_genie(
    payload: ChatRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> StreamingResponse:
    message = (payload.message or "").strip()
    if not message:
        raise HTTPException(status_code=400, detail="message must not be empty.")
    if len(message) > 2000:
        raise HTTPException(
            status_code=400, detail="message must be 2000 characters or fewer."
        )
    bearer_token = _extract_bearer_token(request)
    mcp_transport = getattr(app.state, "internal_mcp_transport", None)
    llm_client_factory = getattr(app.state, "llm_client_factory", None)
    sleep_fn = getattr(app.state, "llm_sleep_fn", None)
    retry_observer = getattr(app.state, "llm_retry_observer", None)

    kwargs = {}
    if mcp_transport is not None:
        kwargs["mcp_transport"] = mcp_transport
    if llm_client_factory is not None:
        kwargs["llm_client_factory"] = llm_client_factory
    if sleep_fn is not None:
        kwargs["sleep_fn"] = sleep_fn
    if retry_observer is not None:
        kwargs["retry_observer"] = retry_observer

    return StreamingResponse(
        stream_chat_turn(db, current_user, bearer_token, message, **kwargs),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )


@app.get("/api/chat/history", response_model=ChatHistoryResponse)
def get_my_chat_history(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ChatHistoryResponse:
    return ChatHistoryResponse.model_validate(
        get_chat_history_service(db, current_user)
    )


@app.delete("/api/chat/history", response_model=ChatHistoryResponse)
def delete_my_chat_history(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ChatHistoryResponse:
    return ChatHistoryResponse.model_validate(
        clear_chat_history_service(db, current_user)
    )


# Mount MCP Streamable HTTP at exact /mcp path after all other routes (no /mcp/ redirect).
app.router.routes.append(
    Route("/mcp", endpoint=mcp_asgi_app, include_in_schema=False)
)
