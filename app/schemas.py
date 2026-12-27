"""Input and output shapes. Messy user words are cleaned here, before they reach the database."""
from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field

CITY_CENTRES = {
    # Middle point of each city's restaurants. We have no geocoder, so a user is placed here.
    "Bengaluru": (12.9680, 77.5871),
    "Mumbai": (19.0590, 72.8782),
    "Delhi": (28.6225, 77.2146),
    "Hyderabad": (17.3892, 78.4804),
    "Pune": (18.5116, 73.8745),
    "Chennai": (13.0689, 80.2747),
}
CITY_ALIASES = {"bangalore": "Bengaluru", "bombay": "Mumbai", "new delhi": "Delhi", "madras": "Chennai"}
DIET_ALIASES = {
    "vegetarian": "veg", "non-veg": "nonveg", "non veg": "nonveg", "non_veg": "nonveg",
    "non-vegetarian": "nonveg", "egg": "eggetarian",
}
KNOWN_ALLERGENS = {"dairy", "gluten", "soy", "peanut", "tree_nut", "egg", "shellfish"}
ALLERGEN_ALIASES = {
    "peanuts": ["peanut"], "groundnut": ["peanut"],
    # "nuts" is ambiguous, so take the safe meaning: block both kinds.
    "nut": ["peanut", "tree_nut"], "nuts": ["peanut", "tree_nut"],
    "tree_nuts": ["tree_nut"], "cashew": ["tree_nut"], "almond": ["tree_nut"],
    "milk": ["dairy"], "lactose": ["dairy"], "wheat": ["gluten"], "soya": ["soy"],
    "eggs": ["egg"], "prawn": ["shellfish"], "prawns": ["shellfish"],
    "shrimp": ["shellfish"], "crab": ["shellfish"],
}


def clean_city(value):
    if not isinstance(value, str):
        return value
    key = value.strip().lower()
    return CITY_ALIASES.get(key, key.title())


def clean_diet(value):
    if not isinstance(value, str):
        return value
    key = value.strip().lower()
    return DIET_ALIASES.get(key, key)


def clean_allergens(value):
    if not isinstance(value, list):
        return value
    result = set()
    for item in value:
        if not isinstance(item, str):
            raise ValueError("allergens must be words")
        key = item.strip().lower().replace(" ", "_").replace("-", "_")
        if key in ("", "none"):
            continue  # a way of saying "no allergies", not an allergen
        result.update(ALLERGEN_ALIASES.get(key, [key]))
    unknown = result - KNOWN_ALLERGENS
    if unknown:
        # Never drop one silently: the user would think they are protected.
        raise ValueError(f"unknown allergens {sorted(unknown)}, use {sorted(KNOWN_ALLERGENS)}")
    return sorted(result)


City = Annotated[
    Literal["Bengaluru", "Mumbai", "Delhi", "Hyderabad", "Chennai", "Pune"], BeforeValidator(clean_city)
]
Diet = Annotated[Literal["veg", "jain", "eggetarian", "nonveg"], BeforeValidator(clean_diet)]
Allergens = Annotated[list[str], BeforeValidator(clean_allergens)]
Budget = Annotated[int, Field(gt=0, le=100_000)]


class EvalProfile(BaseModel):
    diet: Diet = "veg"
    allergens: Allergens = []
    city: City = "Bengaluru"
    budget: Budget | None = None


class SignupIn(EvalProfile):
    # Diet and city have no default here: a real person must choose them.
    diet: Diet
    city: City
    email: str = Field(pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$", max_length=255)
    password: str = Field(min_length=8, max_length=128)
    address: str = Field(min_length=3, max_length=500)


class LoginIn(BaseModel):
    email: str = Field(max_length=255)
    password: str = Field(max_length=128)


class ProfilePatch(BaseModel):
    """Only the fields that were sent are changed."""
    diet: Diet = "veg"
    allergens: Allergens = []
    city: City = "Bengaluru"
    budget: Budget | None = None
    address: str = Field(default="", min_length=3, max_length=500)


class ProfileOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    email: str
    address: str
    city: str
    diet: str
    allergens: list[str]
    budget: int | None


class TokenOut(BaseModel):
    token: str


class DishOut(BaseModel):
    dish_id: str
    name: str
    price: int
    veg_type: str
    jain_friendly: bool
    spice_level: int
    allergens: list[str]
    prep_minutes: int
    rating: float
    eta_minutes: int
    # Empty means this user can have it. Otherwise: DIET_BLOCKED, ALLERGEN_BLOCKED.
    blocked_reasons: list[str]
    # Why search picked this dish, written by code from the real numbers.
    reason: str = ""


class RestaurantOut(BaseModel):
    restaurant_id: str
    name: str
    city: str
    cuisine: str
    # Written by us. The dataset description is untrusted and is never returned.
    summary: str
    rating: float
    price_band: int
    open_hours: str
    is_open: bool


class RestaurantMatch(RestaurantOut):
    dishes: list[DishOut]


class SafeDish(BaseModel):
    """The nearest dish this user can have, offered in place of a blocked one."""
    dish_id: str
    name: str
    price: int
    restaurant_name: str
    allergens: list[str]
    veg_type: str


class BlockedDish(BaseModel):
    dish_id: str
    name: str
    restaurant_name: str
    why: str  # "contains peanut" or "is not vegetarian", written by code


class SearchOut(BaseModel):
    restaurants: list[RestaurantMatch]
    # Filled only when nothing matched everything that was asked.
    blocked_by: list[str] = []
    closest: list[RestaurantMatch] = []
    note: str | None = None
    # Filled when every dish the words match is unsafe for this user.
    blocked: list[BlockedDish] = []
    instead: SafeDish | None = None


class MenuOut(RestaurantOut):
    delivers_to_you: bool
    dishes: list[DishOut]


class CartItemIn(BaseModel):
    dish_id: str = Field(max_length=10)
    # The final amount, not an addition. 0 removes the dish.
    quantity: int = Field(default=1, ge=0, le=20)


class CartLine(BaseModel):
    dish_id: str
    name: str
    price: int
    quantity: int
    line_total: int
    blocked_reasons: list[str]
    restaurant_id: str = ""
    restaurant_name: str = ""


class CartGroup(BaseModel):
    """One restaurant's part of the cart. It becomes its own order."""
    restaurant_id: str
    restaurant_name: str
    subtotal: int
    eta_minutes: int


class CartOut(BaseModel):
    restaurant_id: str | None
    restaurant_name: str | None
    items: list[CartLine]
    total: int
    eta_minutes: int | None
    groups: list[CartGroup] = []


class ReceiptCheck(BaseModel):
    key: str
    label: str
    ok: bool


class PreviewOut(CartOut):
    # The safety receipt: every line is checked by code.
    receipt: list[ReceiptCheck]
    address: str
    warnings: list[str]
    needs_extra_confirmation: bool
    confirmation_id: str
    expires_at: datetime


class PlaceOrderIn(BaseModel):
    confirmation_id: str = Field(max_length=64)
    extra_confirmation: bool = False


class OrderLine(BaseModel):
    dish_id: str
    name: str
    price: int
    quantity: int


class ExtraOrder(BaseModel):
    order_id: int
    restaurant_name: str
    total: int
    eta_minutes: int


class OrderOut(BaseModel):
    order_id: int
    status: Literal["PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED", "CANCELLED"]
    restaurant_id: str
    restaurant_name: str
    items: list[OrderLine]
    total: int
    address: str
    eta_minutes: int
    created_at: datetime
    can_cancel: bool
    # A cart from several restaurants makes one order each; the others are listed here.
    more_orders: list[ExtraOrder] = []
