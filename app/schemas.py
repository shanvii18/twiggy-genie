"""Input and output shapes. Messy user words are cleaned here, before they reach the database."""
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
