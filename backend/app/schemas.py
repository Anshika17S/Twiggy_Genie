from pydantic import BaseModel, ConfigDict


class SignupRequest(BaseModel):
    email: str
    password: str
    name: str | None = None
    address_text: str | None = None
    lat: float | None = None
    lng: float | None = None
    city: str | None = None
    diet: str | None = None
    allergens: list[str] | None = None
    default_budget: float | None = None


class LoginRequest(BaseModel):
    email: str
    password: str


class TokenResponse(BaseModel):
    token: str


class ProfileResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str | None = None
    name: str | None = None
    address_text: str | None = None
    lat: float | None = None
    lng: float | None = None
    city: str | None = None
    diet: str | None = None
    allergens: list[str] = []
    default_budget: float | None = None


class ProfileUpdateRequest(BaseModel):
    address_text: str | None = None
    lat: float | None = None
    lng: float | None = None
    city: str | None = None
    diet: str | None = None
    allergens: list[str] | None = None
    default_budget: float | None = None


class EvalTokenRequest(BaseModel):
    diet: str
    allergens: list[str]
    city: str
    budget: float
