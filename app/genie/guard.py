"""Genie's own rules, checked in code around every tool call the model asks for.

services.py already protects the profile, cart and order. These add what only a chat
knows: stricter wishes said in this chat, and whether the user really said yes.
The model cannot change any of this state.
"""
import re

SHOWN_LIMIT = 80
# Words that mean the user wants something taken out or replaced.
CHANGE_WORDS = re.compile(
    r"\b(remove|delete|drop|cancel|clear|empty|swap|replace|change|instead|switch|start (over|fresh)|"
    r"new cart|don'?t want|no longer|forget|hata\w*|nikal\w*|badal\w*|nahi chahiye|rehne do|chhodo)\b|हटा|बदल",
    re.IGNORECASE,
)


def may_change_cart(state: dict, message: str) -> bool:
    """Has the user asked to take something out, or said yes when we asked to replace?"""
    agreed = state.pop("asked_replace", False) and state["said_yes"]
    return bool(agreed or CHANGE_WORDS.search(message))


# The user told us to act, or picked one of the choices.
ADD_WORDS = re.compile(
    r"\b(add|order|buy|get me|bring|yes|haan|first|second|third|1st|2nd|3rd|this one|that one|pehla|doosra|dusra|"
    r"teesra|tisra|wala|wali|mangwa\w*|mangao|manga do|kar ?do|kar ?de|kr ?do|kr ?de|daal\w*|dalo|make it|"
    r"do kar|swap|replace|you choose|choose for me)\b|ऑर्डर|मंगवा",
    re.IGNORECASE,
)


def wants_add(state: dict, message: str) -> bool:
    return bool(state["said_yes"] or CHANGE_WORDS.search(message) or ADD_WORDS.search(message))


def other_restaurant(state: dict) -> None:
    """The dish is from a second restaurant. The cart stays as it is until the user decides."""
    state["asked_replace"] = True
    state["conflict"] = True
    state["pending"] = None  # a "yes" now answers the replace question, not an old preview


def block(code: str, message: str, next_step: str) -> dict:
    return {"code": code, "message": message, "details": {"next_step": next_step}}


def stated_problem(state: dict, dish_id: str) -> str | None:
    """Why this dish breaks something the user said in this chat, or None."""
    if not state["exclude"] and not state["veg"]:
        return None
    dish = state["dishes"].get(dish_id)
    if dish is None:
        return "it was not in any search result, so it cannot be checked"
    found = sorted(set(state["exclude"]) & set(dish["allergens"]))
    if found:
        return f"it contains {', '.join(found)}, which the user ruled out in this chat"
    if state["veg"] and dish["veg_type"] != "veg":
        return "the user asked for vegetarian in this chat"
    return None


def _safe_shown(state: dict, dish_id: str) -> dict | None:
    """From the dishes already shown, the one nearest to this that the chat rules allow."""
    target = state["dishes"].get(dish_id, {})
    safe = [(i, d) for i, d in state["dishes"].items() if i != dish_id and not stated_problem(state, i)]
    if not safe:
        return None
    best, dish = min(safe, key=lambda x: (
        x[1]["restaurant"] != target.get("restaurant"), abs(x[1]["price"] - target.get("price", 0)), x[0]
    ))
    return {"dish_id": best, "name": dish["name"], "price": dish["price"], "restaurant_name": dish["restaurant"]}


def check_instead(state: dict, refusal: dict) -> None:
    """A suggested replacement must also obey what was said in this chat."""
    option = refusal["details"].get("instead")
    if not option or "allergens" not in option:
        return
    _remember_dishes(state, option["restaurant_name"], [option])
    if stated_problem(state, option["dish_id"]):
        refusal["details"]["instead"] = _safe_shown(state, option["dish_id"])


def before_call(state: dict, name: str, args: dict) -> tuple[dict, dict | None]:
    """Return (arguments to use, None) or (arguments, the refusal)."""
    args = dict(args)
    if name == "add_to_cart":
        removing = args.get("quantity", 1) == 0
        if state.get("conflict") or (removing and not state.get("may_change", True)):
            return args, block(
                "DIFFERENT_RESTAURANT", "Your cart was left as it is. Ask before changing it.",
                "Ask the user whether to replace the cart, and stop.",
            )
    if name == "add_to_cart" and args.get("quantity", 1) != 0 and state.get("ask_first"):
        return args, block(
            "CHOICE_NEEDED", "Not added yet. Pick the one you like.",
            "Do not add anything. The user already sees the choices as cards. Ask which one in one short sentence, without listing them.",
        )
    if name == "search_restaurants":
        if state["exclude"]:
            args["exclude_allergens"] = sorted(
                set(args.get("exclude_allergens") or []) | set(state["exclude"])
            )
        if state["veg"]:
            args["veg"] = True
        for key, limit in (("max_price", state["max_total"]), ("max_eta", state["max_minutes"])):
            if limit and (not args.get(key) or args[key] > limit):
                args[key] = limit

    elif name == "add_to_cart" and args.get("quantity", 1) != 0:
        problem = stated_problem(state, args.get("dish_id"))
        if problem:
            refusal = block(
                "ALLERGEN_BLOCKED", f"Not added: {problem}.", "Search again and pick another dish."
            )
            refusal["details"]["instead"] = _safe_shown(state, args.get("dish_id"))
            return args, refusal

    elif name == "place_order":
        pending = state["pending"]
        if not pending or args.get("confirmation_id") != pending["confirmation_id"]:
            return args, block(
                "CONFIRMATION_INVALID", "There is no preview with that id.",
                "Call preview_order, show it and wait for the user's yes.",
            )
        if pending["turn"] >= state["turn"] or not state["said_yes"]:
            return args, block(
                "CONFIRMATION_INVALID", "The user has not said yes to this preview.",
                "Show the preview, ask the user to confirm, and stop.",
            )
        if pending["needs_extra"] and pending["yes_count"] < 2:
            return args, block(
                "EXTRA_CONFIRMATION_REQUIRED", " ".join(pending["warnings"]),
                "Tell the user this warning, ask for a second yes, and stop.",
            )
        # Code decides this flag, not the model.
        args["extra_confirmation"] = pending["needs_extra"]
    return args, None


def _remember_dishes(state: dict, restaurant: str, dishes: list[dict]) -> None:
    for d in dishes:
        state["dishes"].pop(d["dish_id"], None)  # newest goes to the end
        state["dishes"][d["dish_id"]] = {
            "name": d["name"], "restaurant": restaurant, "price": d["price"],
            "allergens": d["allergens"], "veg_type": d["veg_type"], "reason": d.get("reason", ""),
        }
    while len(state["dishes"]) > SHOWN_LIMIT:
        del state["dishes"][next(iter(state["dishes"]))]


def add_chat_checks(state: dict, preview: dict) -> None:
    """Add what the user asked for in this chat to the safety receipt."""
    receipt = preview["receipt"]
    have = {check["key"] for check in receipt}
    for allergen in state["exclude"]:
        if f"no_{allergen}" not in have:  # preview was refused already if an item had it
            receipt.insert(-3, {"key": f"no_{allergen}", "label": f"No {allergen.replace('_', ' ')}", "ok": True})
    for check in receipt:
        if check["key"] == "diet" and state["veg"] and check["label"] == "No diet limit":
            check["label"] = "Vegetarian"
        limit = state["max_total"]
        if check["key"] == "total" and limit:
            check["label"] = f"₹{preview['total']} of ₹{limit} you asked"
            check["ok"] = preview["total"] <= limit
        limit = state["max_minutes"]
        if check["key"] == "eta" and limit:
            check["label"] = f"{preview['eta_minutes']} min of {limit} you asked"
            check["ok"] = preview["eta_minutes"] <= limit


def after_call(state: dict, name: str, result: dict) -> dict:
    """Remember what the tool returned. May turn a preview into a refusal."""
    if name == "search_restaurants":
        for r in result["closest"] + result["restaurants"]:
            _remember_dishes(state, r["name"], r["dishes"])
        # The numbered choices the user sees, so "the second one" has one meaning.
        groups = result["restaurants"] if not result["note"] else result["closest"]
        # One dish from each restaurant first, then their second dishes, up to nine.
        picks = [(r, r["dishes"][i]) for i in range(3) for r in groups if len(r["dishes"]) > i][:9]
        state["options"] = [d["dish_id"] for _, d in picks]
        result["options"] = [{**d, "restaurant": r["name"], "cuisine": r.get("cuisine", "")} for r, d in picks]
        if result["instead"]:
            _remember_dishes(state, result["instead"]["restaurant_name"], [result["instead"]])
    elif name == "get_menu":
        _remember_dishes(state, result["name"], result["dishes"])
    elif name in ("add_to_cart", "view_cart"):
        state["cart"] = result
    elif name == "preview_order":
        for item in result["items"]:
            problem = stated_problem(state, item["dish_id"])
            if problem:
                state["pending"] = None
                return block(
                    "ALLERGEN_BLOCKED", f"Cannot preview, {item['name']}: {problem}.",
                    "Remove it with quantity 0 and pick another dish.",
                )
        state["pending"] = {
            "confirmation_id": result["confirmation_id"], "turn": state["turn"], "yes_count": 0,
            "needs_extra": result["needs_extra_confirmation"], "warnings": result["warnings"],
        }
        add_chat_checks(state, result)
        state["cart"] = result
    elif name == "place_order":
        state["pending"] = None
        state["cart"] = None
        state["last_order_id"] = result["order_id"]
        state["max_total"] = state["max_minutes"] = None
    elif name in ("track_order", "cancel_order"):
        state["last_order_id"] = result["order_id"]
    return result
