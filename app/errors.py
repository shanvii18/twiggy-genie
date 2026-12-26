"""One error shape for REST and, later, MCP: {code, message, details}."""
import json

# What the caller (usually an AI agent) should do next.
NEXT_STEP = {
    "ALLERGEN_BLOCKED": "Do not add this dish. Use search_restaurants; its results already skip the user's allergens.",
    "DIET_BLOCKED": "Do not add this dish. Use search_restaurants; its results already follow the user's diet.",
    "RESTAURANT_CLOSED": "Say it is closed and offer an open restaurant from search_restaurants.",
    "WRONG_CITY": "Use search_restaurants, which only returns the user's city.",
    "DIFFERENT_RESTAURANT": "Ask the user. To switch, set the old dishes to quantity 0, then add the new one.",
    "CART_EMPTY": "Add a dish with add_to_cart first.",
    "NOT_FOUND": "Use an id returned by search_restaurants, get_menu or place_order.",
    "CONFIRMATION_INVALID": "Call preview_order again, show it, and wait for the user's yes.",
    "CONFIRMATION_EXPIRED": "Call preview_order again, show it, and wait for the user's yes.",
    "CART_CHANGED": "Call preview_order again, show it, and wait for the user's yes.",
    "EXTRA_CONFIRMATION_REQUIRED": "Tell the user the warning and wait for a second yes, then set extra_confirmation=true.",
    "CANNOT_CANCEL": "Tell the user the order is too far along to cancel.",
}


class ServiceError(Exception):
    def __init__(self, code: str, message: str, details: dict | None = None):
        super().__init__(message)
        self.code = code
        self.message = message
        self.details = {**(details or {}), "next_step": NEXT_STEP[code]}

    def as_json(self) -> str:
        return json.dumps(self.as_dict(), ensure_ascii=False)

    def as_dict(self) -> dict:
        return {"code": self.code, "message": self.message, "details": self.details}
