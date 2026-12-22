from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException
from sqlalchemy.orm import Session

from .database import get_db, init_db
from .models import User
from .schemas import (
    EvalTokenRequest,
    LoginRequest,
    ProfileResponse,
    ProfileUpdateRequest,
    SignupRequest,
    TokenResponse,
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
