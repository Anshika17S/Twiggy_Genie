from datetime import datetime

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


class DishSummaryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    veg_type: str
    jain_friendly: bool
    spice_level: int
    allergens: list[str] = []
    price: float
    prep_minutes: int
    rating: float


class RestaurantSearchResult(BaseModel):
    id: str
    name: str
    cuisine: str
    rating: float
    is_open: bool
    price_band: int
    eta_minutes: int
    dishes: list[DishSummaryResponse]


class MenuDishResponse(BaseModel):
    id: str
    restaurant_id: str
    name: str
    veg_type: str
    jain_friendly: bool
    spice_level: int
    allergens: list[str] = []
    price: float
    prep_minutes: int
    rating: float
    allowed: bool = True
    reason: str | None = None


class AddCartItemRequest(BaseModel):
    dish_id: str
    quantity: int


class UpdateCartItemRequest(BaseModel):
    quantity: int


class CartRestaurantResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    city: str
    cuisine: str
    is_open: bool
    rating: float


class CartItemResponse(BaseModel):
    dish_id: str
    name: str
    price: float
    quantity: int
    line_total: float
    prep_minutes: int
    veg_type: str
    jain_friendly: bool
    allergens: list[str] = []
    allowed: bool
    reason: str | None = None


class CartResponse(BaseModel):
    items: list[CartItemResponse]
    subtotal: float
    restaurant: CartRestaurantResponse | None = None
    eta_minutes: int | None = None


class OrderPreviewItemResponse(BaseModel):
    dish_id: str
    name: str
    price: float
    quantity: int
    line_total: float
    prep_minutes: int


class OrderPreviewResponse(BaseModel):
    confirmation_id: str
    items: list[OrderPreviewItemResponse]
    total: float
    eta_minutes: int
    expires_at: datetime
    over_budget: bool
    requires_high_value_confirm: bool


class PlaceOrderRequest(BaseModel):
    confirmation_id: str
    confirm_high_value: bool = False


class OrderItemResponse(BaseModel):
    dish_id: str
    name: str
    price: float
    quantity: int
    line_total: float


class OrderResponse(BaseModel):
    id: int
    restaurant_id: str
    status: str
    total: float
    eta_minutes: int
    created_at: datetime
    updated_at: datetime
    items: list[OrderItemResponse]


class ChatRequest(BaseModel):
    message: str


class ChatMessageResponse(BaseModel):
    turn_index: int
    role: str
    content: str | None = None
    name: str | None = None
    created_at: datetime


class ChatHistoryResponse(BaseModel):
    messages: list[ChatMessageResponse]
    pending_confirmation: bool = False
    requires_second_yes: bool = False
    pending_total: float | None = None
    turn_count: int = 0
