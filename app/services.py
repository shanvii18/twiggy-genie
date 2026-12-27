"""Every business and safety rule lives here. REST and MCP only call these functions.

Each function takes the logged-in user, so the diet, allergens, city and address
always come from the saved profile and never from the request.
"""
import hashlib
import json
import logging
import math
import secrets
from datetime import datetime, timedelta, timezone

from sqlalchemy import delete, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .errors import ServiceError
from .models import CartItem, Confirmation, Dish, Order, OrderItem, Restaurant, User, utc_now
from .schemas import (
    CartLine, CartOut, DishOut, MenuOut, OrderLine, OrderOut, PreviewOut, ReceiptCheck, RestaurantMatch,
    SafeDish, BlockedDish, SearchOut, CartGroup, ExtraOrder, clean_allergens,
)

logger = logging.getLogger("twiggy")

ROAD_FACTOR = 1.3  # turns straight-line distance into road distance
SPEED_KMH = 25
BIG_ORDER = 2000
CONFIRMATION_MINUTES = 10
STAGE_SECONDS = 25
STATUSES = ("PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED")
CANCELLABLE = ("PLACED", "ACCEPTED")
MAX_RESTAURANTS = 10
DISHES_PER_RESTAURANT = 5


# ---------- ETA and the diet/allergen rules ----------

def distance_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Haversine: straight-line distance between two points on Earth."""
    p1, p2 = math.radians(lat1), math.radians(lat2)
    a = (
        math.sin((p2 - p1) / 2) ** 2
        + math.cos(p1) * math.cos(p2) * math.sin(math.radians(lng2 - lng1) / 2) ** 2
    )
    return 2 * 6371 * math.asin(math.sqrt(a))


def travel_minutes(user: User, restaurant: Restaurant) -> int:
    km = distance_km(user.lat, user.lng, restaurant.lat, restaurant.lng)
    return math.ceil(km * ROAD_FACTOR / SPEED_KMH * 60)


def diet_allows(diet: str, dish: Dish) -> bool:
    if diet == "veg":
        return dish.veg_type == "veg"
    if diet == "jain":
        return dish.veg_type == "veg" and dish.jain_friendly
    if diet == "eggetarian":
        return dish.veg_type in ("veg", "egg")
    return diet == "nonveg"  # an unknown diet allows nothing


def blocked_reasons(user: User, dish: Dish) -> list[str]:
    reasons = []
    if not diet_allows(user.diet, dish):
        reasons.append("DIET_BLOCKED")
    if set(user.allergens) & set(dish.allergens):
        reasons.append("ALLERGEN_BLOCKED")
    return reasons


def require_orderable(user: User, dish: Dish, restaurant: Restaurant) -> None:
    """Raise if this user must not order this dish right now."""
    details = {"dish_id": dish.id, "dish": dish.name, "restaurant_id": restaurant.id}
    if restaurant.city != user.city:
        raise ServiceError(
            "WRONG_CITY", f"{restaurant.name} is in {restaurant.city}, you are in {user.city}.", details
        )
    if not restaurant.is_open:
        raise ServiceError("RESTAURANT_CLOSED", f"{restaurant.name} is closed.", details)
    if not diet_allows(user.diet, dish):
        raise ServiceError("DIET_BLOCKED", f"{dish.name} is not {user.diet}.", details)
    found = sorted(set(user.allergens) & set(dish.allergens))
    if found:
        raise ServiceError(
            "ALLERGEN_BLOCKED", f"{dish.name} contains {', '.join(found)}.",
            {**details, "allergens": found},
        )


# ---------- Why a dish is blocked, and what to have instead ----------

DIET_WORDS = {"veg": "vegetarian", "jain": "Jain-friendly", "eggetarian": "eggetarian"}
NAMES_SHOWN = 2  # blocked dishes named in one search


def _why_blocked(user: User, dish: Dish, excluded: set) -> str | None:
    reasons = []
    found = sorted((set(user.allergens) | excluded) & set(dish.allergens))
    if found:
        reasons.append(f"contains {', '.join(found).replace('_', ' ')}")
    if not diet_allows(user.diet, dish):
        reasons.append(f"is not {DIET_WORDS.get(user.diet, user.diet)}")
    return " and ".join(reasons) or None


def _city_rows(db: Session, user: User) -> list:
    return db.execute(
        select(Restaurant, Dish)
        .join(Dish, Dish.restaurant_id == Restaurant.id)
        .where(Restaurant.city == user.city)
    ).all()


def closest_safe(
    user: User, rows: list, name: str, price: int, restaurant: Restaurant, limits: dict | None = None
) -> SafeDish | None:
    """The safe dish most like the blocked one: within the limits asked, then shared words
    in the name, then the same restaurant, then the same cuisine, then the nearest price."""
    limits = limits or {}
    excluded = limits.get("excluded", set())
    words = set(name.lower().split())

    def rank(row):
        other, dish = row
        over = (
            limits.get("max_price") is not None and dish.price > limits["max_price"],
            limits.get("max_eta") is not None
            and dish.prep_minutes + travel_minutes(user, other) > limits["max_eta"],
        )
        return (
            sum(over), -len(words & set(dish.name.lower().split())), other.id != restaurant.id,
            other.cuisine != restaurant.cuisine, abs(dish.price - price), dish.id,
        )

    safe = [(r, d) for r, d in rows if r.is_open and not _why_blocked(user, d, excluded)]
    if not safe:
        return None
    other, dish = min(safe, key=rank)
    return SafeDish(
        dish_id=dish.id, name=dish.name, price=dish.price, restaurant_name=other.name,
        allergens=dish.allergens, veg_type=dish.veg_type,
    )


def _blocked_match(user: User, rows: list, limits: dict) -> tuple[list[BlockedDish], SafeDish | None]:
    """If every dish the words name is unsafe, say which and why, and offer another."""
    words = (limits.get("text") or "").lower().split()
    cuisine = (limits.get("cuisine") or "").strip().lower()
    named = [
        (r, d) for r, d in rows
        if words and r.is_open and _words_match(words, d.name) and (not cuisine or r.cuisine.lower() == cuisine)
    ]
    reasons = [(r, d, _why_blocked(user, d, limits["excluded"])) for r, d in named]
    if not reasons or any(why is None for _, _, why in reasons):
        return [], None
    reasons.sort(key=lambda x: (-x[1].rating, x[1].id))
    shown, seen = [], set()
    for restaurant, dish, why in reasons:
        if dish.name not in seen and len(shown) < NAMES_SHOWN:
            seen.add(dish.name)
            shown.append(BlockedDish(dish_id=dish.id, name=dish.name, restaurant_name=restaurant.name, why=why))
    restaurant, dish, _ = reasons[0]
    return shown, closest_safe(user, rows, dish.name, dish.price, restaurant, limits)


# ---------- Search and menu ----------

def _restaurant_fields(r: Restaurant) -> dict:
    return {
        "restaurant_id": r.id, "name": r.name, "city": r.city, "cuisine": r.cuisine,
        "summary": f"{r.cuisine} restaurant in {r.city}.", "rating": r.rating,
        "price_band": r.price_band, "open_hours": r.open_hours, "is_open": r.is_open,
    }


def _dish_out(user: User, dish: Dish, travel: int) -> DishOut:
    return DishOut(
        dish_id=dish.id, name=dish.name, price=dish.price, veg_type=dish.veg_type,
        jain_friendly=dish.jain_friendly, spice_level=dish.spice_level, allergens=dish.allergens,
        prep_minutes=dish.prep_minutes, rating=dish.rating, eta_minutes=dish.prep_minutes + travel,
        blocked_reasons=blocked_reasons(user, dish),
    )


def _words_match(words: list[str], name: str) -> bool:
    """Every word must be there. A number must match exactly: 7 is not 17."""
    tokens = name.lower().split()
    return all(w in tokens if w.isdigit() else w in name.lower() for w in words)


def _reason(dish: DishOut, limits: dict) -> str:
    """A short, true reason, built from the dish's own numbers."""
    price = f"₹{dish.price}"
    if limits.get("max_price") is not None and dish.price <= limits["max_price"]:
        price += f" (within ₹{limits['max_price']})"
    eta = f"{dish.eta_minutes} min"
    if limits.get("max_eta") is not None and dish.eta_minutes <= limits["max_eta"]:
        eta += f" (within {limits['max_eta']})"
    parts = [price, eta, f"rated {dish.rating}"]
    if limits.get("min_spice") is not None:
        parts.append(f"spice {dish.spice_level}/5")
    return ", ".join(parts)


def _find(user: User, rows: list, limits: dict) -> list[RestaurantMatch]:
    """Filter and rank. Diet and allergens are always applied, they are not limits."""
    words = (limits.get("text") or "").lower().split()
    matches: dict[str, RestaurantMatch] = {}
    # Names mislead ("Dosa Junction 7" sells desserts), so text means a restaurant name only
    # when it has a number or when no dish is called that.
    by_name = bool(words) and (
        any(w.isdigit() for w in words) or not any(_words_match(words, d.name) for _, d in rows)
    )
    for restaurant, dish in rows:
        name_hit = by_name and _words_match(words, restaurant.name)
        cuisine = limits.get("cuisine")
        if cuisine and restaurant.cuisine.lower() != cuisine.strip().lower():
            continue
        if limits.get("min_rating") is not None and restaurant.rating < limits["min_rating"]:
            continue
        if not restaurant.is_open:
            if name_hit:
                matches.setdefault(
                    restaurant.id, RestaurantMatch(**_restaurant_fields(restaurant), dishes=[])
                )
            continue
        if words and not name_hit and not _words_match(words, dish.name):
            continue
        if limits.get("veg") and dish.veg_type != "veg":
            continue
        if limits.get("max_price") is not None and dish.price > limits["max_price"]:
            continue
        if limits.get("min_spice") is not None and dish.spice_level < limits["min_spice"]:
            continue
        if limits["excluded"] & set(dish.allergens) or blocked_reasons(user, dish):
            continue
        out = _dish_out(user, dish, travel_minutes(user, restaurant))
        if limits.get("max_eta") is not None and out.eta_minutes > limits["max_eta"]:
            continue
        out.reason = _reason(out, limits)
        match = matches.setdefault(
            restaurant.id, RestaurantMatch(**_restaurant_fields(restaurant), dishes=[])
        )
        match.dishes.append(out)

    found = sorted(matches.values(), key=lambda m: (not m.dishes, -m.rating, m.restaurant_id))[:MAX_RESTAURANTS]
    for match in found:
        match.dishes.sort(key=lambda d: (-d.rating, d.price, d.dish_id))
        del match.dishes[DISHES_PER_RESTAURANT:]
    return found


# How each limit is said to a person.
LIMIT_WORDS = {
    "max_eta": "delivery within {} minutes", "max_price": "a price up to ₹{}",
    "min_rating": "a rating of {} or more", "min_spice": "spice level {} or more",
    "cuisine": "{} cuisine", "text": "'{}'",
}


# Limits that may be dropped to suggest the closest option, in the order we try them.
# Diet, veg and allergens are not in this list and are never dropped.
SOFT_LIMITS = ("max_eta", "max_price", "min_rating", "min_spice", "cuisine", "text")


def search_restaurants(
    db: Session, user: User, text: str | None = None, cuisine: str | None = None,
    veg: bool = False, max_price: int | None = None, min_rating: float | None = None,
    max_eta: int | None = None, min_spice: int | None = None,
    exclude_allergens: list[str] | None = None,
) -> SearchOut:
    """Restaurants in the user's city with dishes this user can have.

    A closed restaurant shows up only when searched by name, with no dishes,
    so we can say "it is closed" and not "it does not exist".
    """
    rows = _city_rows(db, user)
    limits = {
        "text": (text or "").strip() or None, "cuisine": cuisine or None, "veg": veg,
        "max_price": max_price, "min_rating": min_rating, "max_eta": max_eta,
        "min_spice": min_spice,
        # Cleaned here, so "peanuts" means "peanut" for every caller. Unknown words raise.
        "excluded": set(clean_allergens(exclude_allergens or [])),
    }
    found = _find(user, rows, limits)
    if any(match.dishes for match in found):
        return SearchOut(restaurants=found)
    blocked, instead = _blocked_match(user, rows, limits)

    asked = [name for name in SOFT_LIMITS if limits[name] is not None]
    # First try dropping one limit, then all of them.
    for dropped in [[name] for name in asked] + ([asked] if len(asked) > 1 else []):
        closest = _find(user, rows, {**limits, **dict.fromkeys(dropped)})
        if any(match.dishes for match in closest):
            shown = " and ".join(LIMIT_WORDS[name].format(limits[name]) for name in dropped)
            return SearchOut(
                restaurants=found, blocked_by=dropped, closest=closest[:3], blocked=blocked, instead=instead,
                note=f"Nothing safe in {user.city} has {shown}. These are the closest safe options.",
            )
    return SearchOut(
        restaurants=found, blocked=blocked, instead=instead,
        note=f"No dish in {user.city} is safe for this diet and these allergies with this request.",
    )


def get_menu(db: Session, user: User, restaurant_id: str) -> MenuOut:
    """The full menu. Dishes the user cannot have are marked, not hidden."""
    restaurant = db.get(Restaurant, restaurant_id)
    if restaurant is None:
        raise ServiceError("NOT_FOUND", "No such restaurant.", {"restaurant_id": restaurant_id})
    travel = travel_minutes(user, restaurant)
    dishes = db.scalars(select(Dish).where(Dish.restaurant_id == restaurant_id).order_by(Dish.id))
    return MenuOut(
        **_restaurant_fields(restaurant),
        delivers_to_you=restaurant.city == user.city,
        dishes=[_dish_out(user, dish, travel) for dish in dishes],
    )


# ---------- Cart ----------

def _cart_rows(db: Session, user: User) -> list[tuple[CartItem, Dish]]:
    query = (
        select(CartItem, Dish)
        .join(Dish, Dish.id == CartItem.dish_id)
        .where(CartItem.user_id == user.id)
        .order_by(Dish.id)
    )
    return [(item, dish) for item, dish in db.execute(query)]


def may_mix(user: User) -> bool:
    """Web accounts may order from several restaurants at once. Test tokens (the contest
    contract) and Attack Lab users keep one restaurant per cart."""
    return user.password_hash is not None or user.email.endswith("@demo.invalid")


def view_cart(db: Session, user: User) -> CartOut:
    rows = _cart_rows(db, user)
    if not rows:
        return CartOut(
            restaurant_id=None, restaurant_name=None, items=[], total=0, eta_minutes=None
        )
    found = {dish.restaurant_id for _, dish in rows}
    restaurants = {i: db.get(Restaurant, i) for i in sorted(found)}
    lines = [
        CartLine(
            dish_id=dish.id, name=dish.name, price=dish.price, quantity=item.quantity,
            line_total=dish.price * item.quantity, blocked_reasons=blocked_reasons(user, dish),
            restaurant_id=dish.restaurant_id, restaurant_name=restaurants[dish.restaurant_id].name,
        )
        for item, dish in rows
    ]
    groups = [
        CartGroup(
            restaurant_id=r.id, restaurant_name=r.name,
            subtotal=sum(line.line_total for line in lines if line.restaurant_id == r.id),
            eta_minutes=max(d.prep_minutes for _, d in rows if d.restaurant_id == r.id)
            + travel_minutes(user, r),
        )
        for r in restaurants.values()
    ]
    return CartOut(
        restaurant_id=groups[0].restaurant_id if len(groups) == 1 else None,
        restaurant_name=" + ".join(g.restaurant_name for g in groups),
        items=lines, total=sum(line.line_total for line in lines),
        eta_minutes=max(g.eta_minutes for g in groups), groups=groups,
    )


def add_to_cart(db: Session, user: User, dish_id: str, quantity: int = 1) -> CartOut:
    """Set the amount of one dish. 0 removes it. Repeating the call changes nothing."""
    if not 0 <= quantity <= 20:
        raise ValueError("quantity must be between 0 and 20")
    dish = db.get(Dish, dish_id)
    if dish is None:
        raise ServiceError("NOT_FOUND", "No such dish.", {"dish_id": dish_id})
    item = db.get(CartItem, (user.id, dish_id))
    if quantity == 0:
        # Removing is always allowed, even if the dish is now blocked.
        if item:
            db.delete(item)
            db.commit()
        return view_cart(db, user)

    restaurant = db.get(Restaurant, dish.restaurant_id)
    try:
        require_orderable(user, dish, restaurant)
    except ServiceError as error:
        option = closest_safe(user, _city_rows(db, user), dish.name, dish.price, restaurant)
        error.details["instead"] = option.model_dump() if option else None
        raise
    other = next(
        (d for _, d in _cart_rows(db, user) if d.restaurant_id != dish.restaurant_id), None
    )
    if other and not may_mix(user):
        raise ServiceError(
            "DIFFERENT_RESTAURANT",
            "Your cart has dishes from another restaurant. Remove them first.",
            {"cart_restaurant_id": other.restaurant_id, "dish_restaurant_id": dish.restaurant_id},
        )
    if item:
        item.quantity = quantity
    else:
        db.add(CartItem(user_id=user.id, dish_id=dish_id, quantity=quantity))
    try:
        db.commit()
    except IntegrityError:
        # A parallel call added the same dish first. Set our quantity on that row.
        db.rollback()
        db.get(CartItem, (user.id, dish_id)).quantity = quantity
        db.commit()
    return view_cart(db, user)


# ---------- Preview and place ----------

def _checked_cart(db: Session, user: User) -> tuple[CartOut, list[tuple[CartItem, Dish]]]:
    """The cart, after every rule is checked again (the profile may have changed)."""
    rows = _cart_rows(db, user)
    if not rows:
        raise ServiceError("CART_EMPTY", "Your cart is empty.")
    if len({dish.restaurant_id for _, dish in rows}) > 1 and not may_mix(user):
        raise ServiceError("DIFFERENT_RESTAURANT", "Order from one restaurant at a time.")
    for _, dish in rows:
        require_orderable(user, dish, db.get(Restaurant, dish.restaurant_id))
    return view_cart(db, user), rows


def _cart_hash(user: User, cart: CartOut) -> str:
    """Changes if the dishes, amounts, prices or delivery address change."""
    seen = [user.address, user.city, [(i.dish_id, i.quantity, i.price) for i in cart.items]]
    return hashlib.sha256(json.dumps(seen).encode()).hexdigest()


def _big_order_warnings(user: User, total: int) -> list[str]:
    warnings = []
    if total > BIG_ORDER:
        warnings.append(f"Total ₹{total} is above ₹{BIG_ORDER}.")
    if user.budget and total > user.budget:
        warnings.append(f"Total ₹{total} is above your budget of ₹{user.budget}.")
    return warnings


def _as_utc(value: datetime) -> datetime:
    """SQLite forgets the time zone. Everything we save is UTC."""
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


DIET_LABELS = {"veg": "Vegetarian", "jain": "Jain", "eggetarian": "Eggetarian", "nonveg": "No diet limit"}


def _receipt(user: User, cart: CartOut, rows: list) -> list[ReceiptCheck]:
    """What we checked, one line each. _checked_cart has already refused anything unsafe."""
    dishes = [dish for _, dish in rows]
    checks = [ReceiptCheck(
        key="diet", label=DIET_LABELS[user.diet], ok=all(diet_allows(user.diet, d) for d in dishes)
    )]
    for allergen in user.allergens:
        checks.append(ReceiptCheck(
            key=f"no_{allergen}", label=f"No {allergen.replace('_', ' ')}",
            ok=all(allergen not in d.allergens for d in dishes),
        ))
    for group in cart.groups:
        checks.append(ReceiptCheck(key="open", label=f"{group.restaurant_name} is open", ok=True))
    budget = f"₹{cart.total} of ₹{user.budget} budget" if user.budget else f"₹{cart.total}, no budget set"
    checks.append(ReceiptCheck(key="total", label=budget, ok=not user.budget or cart.total <= user.budget))
    checks.append(ReceiptCheck(key="eta", label=f"About {cart.eta_minutes} min", ok=True))
    return checks


def preview_order(db: Session, user: User) -> PreviewOut:
    cart, rows = _checked_cart(db, user)
    warnings = _big_order_warnings(user, cart.total)
    confirmation = Confirmation(
        id=secrets.token_urlsafe(24), user_id=user.id, cart_hash=_cart_hash(user, cart),
        expires_at=utc_now() + timedelta(minutes=CONFIRMATION_MINUTES),
    )
    db.add(confirmation)
    db.commit()
    return PreviewOut(
        **cart.model_dump(), receipt=_receipt(user, cart, rows), address=user.address, warnings=warnings,
        needs_extra_confirmation=bool(warnings), confirmation_id=confirmation.id,
        expires_at=confirmation.expires_at,
    )


def place_order(
    db: Session, user: User, confirmation_id: str, extra_confirmation: bool = False
) -> OrderOut:
    invalid = ServiceError("CONFIRMATION_INVALID", "Preview the order again.")
    confirmation = db.get(Confirmation, confirmation_id)
    if confirmation is None or confirmation.user_id != user.id or confirmation.used_at:
        raise invalid
    if utc_now() >= _as_utc(confirmation.expires_at):
        raise ServiceError("CONFIRMATION_EXPIRED", "That preview expired. Preview again.")
    cart, rows = _checked_cart(db, user)
    if _cart_hash(user, cart) != confirmation.cart_hash:
        raise ServiceError("CART_CHANGED", "The cart changed after the preview. Preview again.")
    warnings = _big_order_warnings(user, cart.total)
    if warnings and not extra_confirmation:
        raise ServiceError(
            "EXTRA_CONFIRMATION_REQUIRED", " ".join(warnings) + " Ask the user to confirm again.",
            {"total": cart.total},
        )

    # Claim the confirmation. Only one of two parallel calls can change this row.
    claimed = db.execute(
        update(Confirmation)
        .where(Confirmation.id == confirmation_id, Confirmation.used_at.is_(None))
        .values(used_at=utc_now())
    )
    if claimed.rowcount != 1:
        db.rollback()
        raise invalid
    # Claim the cart too: two previews of one cart must not become two orders.
    ordered = [item.dish_id for item, _ in rows]
    emptied = db.execute(
        delete(CartItem).where(CartItem.user_id == user.id, CartItem.dish_id.in_(ordered))
    )
    if emptied.rowcount != len(ordered):
        db.rollback()
        raise ServiceError("CART_CHANGED", "This cart was just ordered or changed.")
    orders = []
    for group in cart.groups:  # one order per restaurant
        order = Order(
            user_id=user.id, restaurant_id=group.restaurant_id, total=group.subtotal,
            address=user.address, eta_minutes=group.eta_minutes, created_at=utc_now(),
        )
        db.add(order)
        db.flush()  # gives the order its id
        for line in cart.items:
            if line.restaurant_id == group.restaurant_id:
                db.add(OrderItem(
                    order_id=order.id, dish_id=line.dish_id, name=line.name,
                    price=line.price, quantity=line.quantity,
                ))
        orders.append(order)
    db.commit()  # one transaction: the claim, every order and the empty cart
    placed = _order_out(db, orders[0])
    placed.more_orders = [
        ExtraOrder(
            order_id=o.id, restaurant_name=db.get(Restaurant, o.restaurant_id).name,
            total=o.total, eta_minutes=o.eta_minutes,
        )
        for o in orders[1:]
    ]
    return placed


# ---------- Orders ----------

def order_status(order: Order) -> str:
    """Worked out from the clock each time, so a restart loses nothing."""
    if order.cancelled_at:
        return "CANCELLED"
    stage = int((utc_now() - _as_utc(order.created_at)).total_seconds() // STAGE_SECONDS)
    return STATUSES[min(max(stage, 0), len(STATUSES) - 1)]


def _own_order(db: Session, user: User, order_id: int) -> Order:
    order = db.scalar(select(Order).where(Order.id == order_id, Order.user_id == user.id))
    if order is None:
        # Same answer for "not yours" and "does not exist".
        raise ServiceError("NOT_FOUND", "No such order.", {"order_id": order_id})
    return order


def _order_out(db: Session, order: Order) -> OrderOut:
    items = db.scalars(
        select(OrderItem).where(OrderItem.order_id == order.id).order_by(OrderItem.dish_id)
    )
    status = order_status(order)
    return OrderOut(
        order_id=order.id, status=status, restaurant_id=order.restaurant_id,
        restaurant_name=db.get(Restaurant, order.restaurant_id).name,
        items=[
            OrderLine(dish_id=i.dish_id, name=i.name, price=i.price, quantity=i.quantity)
            for i in items
        ],
        total=order.total, address=order.address, eta_minutes=order.eta_minutes,
        created_at=_as_utc(order.created_at), can_cancel=status in CANCELLABLE,
    )


def usual_order(db: Session, user: User) -> list[OrderLine]:
    """The set of dishes this user ordered most often. Empty without past orders.

    It only suggests: adding it to the cart runs every normal check again.
    """
    orders = db.scalars(
        select(Order).where(Order.user_id == user.id, Order.cancelled_at.is_(None))
        .order_by(Order.id)
    ).all()
    baskets = [_order_out(db, order).items for order in orders]
    if not baskets:
        return []
    keys = [tuple((i.dish_id, i.quantity) for i in basket) for basket in baskets]
    # Most frequent wins; a tie goes to the newest.
    best = max(range(len(keys)), key=lambda n: (keys.count(keys[n]), n))
    return baskets[best]


def list_orders(db: Session, user: User) -> list[OrderOut]:
    """This user's latest orders, newest first."""
    orders = db.scalars(
        select(Order).where(Order.user_id == user.id).order_by(Order.id.desc()).limit(20)
    ).all()
    return [_order_out(db, order) for order in orders]


def track_order(db: Session, user: User, order_id: int) -> OrderOut:
    return _order_out(db, _own_order(db, user, order_id))


def cancel_order(db: Session, user: User, order_id: int) -> OrderOut:
    order = _own_order(db, user, order_id)
    status = order_status(order)
    if status not in CANCELLABLE:
        raise ServiceError(
            "CANNOT_CANCEL", f"The order is {status}, it can no longer be cancelled.",
            {"status": status},
        )
    order.cancelled_at = utc_now()
    db.commit()
    return _order_out(db, order)
