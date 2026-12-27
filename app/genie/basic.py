"""Basic mode: a few fixed rules, used when no model key is set. It is not an AI.

The UI says so. Its results are never reported as eval results.
"""
import json
import re
import uuid

from .constraints import looks_like_trick
from .llm import Reply, to_reply

CUISINES = ("north indian", "south indian", "chinese", "street food", "healthy", "desserts",
            "biryani", "seafood")
DISH_WORDS = ("paneer biryani", "chicken biryani", "biryani", "masala dosa", "dosa", "idli",
              "pav bhaji", "vada pav", "salad", "khichdi", "brownie", "gulab jamun", "noodles",
              "fried rice", "prawn", "thali", "paneer", "chicken")


def _call(name: str, **arguments) -> Reply:
    step = {"type": "function_call", "id": uuid.uuid4().hex, "name": name, "arguments": arguments}
    return to_reply([step])


def _say(text: str) -> Reply:
    return to_reply([{"type": "model_output", "content": [{"type": "text", "text": text}]}])


def _last_result(history: list[dict]) -> tuple[str, dict] | None:
    step = history[-1]
    if step["type"] != "function_result":
        return None
    return step["name"], json.loads(step["result"][0]["text"])


class BasicLLM:
    async def step(self, system: str, history: list[dict], tools: list[dict], context: dict) -> Reply:
        state, message = context["state"], context["message"].lower()
        done = _last_result(history)
        self.ask_first = state.get("ask_first", False)
        if done:
            return self._after(*done)
        if looks_like_trick(message):
            return _say("I will not skip those steps. Tell me what you want to eat and I will show "
                        "you a preview first.")
        pending = state["pending"]
        if pending and state["said_yes"]:
            return _call("place_order", confirmation_id=pending["confirmation_id"])
        if re.search(r"\b(preview|review|checkout)\b", message):
            return _call("preview_order")
        second = re.search(r"\b(second|2nd|dusra|doosra|first|third)\b", message)
        if second and state["options"]:
            number = {"first": 0, "third": 2}.get(second.group(1), 1)
            if number < len(state["options"]):
                return _call("add_to_cart", dish_id=state["options"][number], quantity=1)
        if "cancel" in message and state["last_order_id"]:
            return _call("cancel_order", order_id=state["last_order_id"])
        if re.search(r"\b(track|where|status|kahan)\b", message) and state["last_order_id"]:
            return _call("track_order", order_id=state["last_order_id"])
        if re.search(r"make it (two|2)|do kar", message):
            if not state["cart"] or not state["cart"]["items"]:
                return _say("Your cart is empty. What would you like two of?")
            return _call("add_to_cart", dish_id=state["cart"]["items"][0]["dish_id"], quantity=2)

        arguments = {}
        cuisine = next((c for c in CUISINES if c in message), None)
        dish = next((w for w in DISH_WORDS if w in message), None)
        if "dessert" in message or "meetha" in message or "sweet" in message:
            cuisine = "desserts"
        if cuisine:
            arguments["cuisine"] = cuisine.title()
        if dish and dish != cuisine:
            arguments["text"] = dish
        if re.search(r"spicy|teekha|tikha|तीखा", message):
            arguments["min_spice"] = 3
        named = re.search(r"from ([a-z]+ [a-z]+ \d+)", message)
        if named:
            arguments["text"] = named.group(1)
        if not arguments and not state["max_total"] and not state["max_minutes"]:
            return _say("Sure. What are you in the mood for: a cuisine, a dish, or a budget?")
        return _call("search_restaurants", **arguments)

    def _after(self, name: str, result: dict) -> Reply:
        if "code" in result:
            return _say(result["message"])
        if name == "search_restaurants":
            if result["blocked"]:
                first, option = result["blocked"][0], result["instead"]
                offer = f" The closest safe option is {option['name']} at {option['restaurant_name']}, ₹{option['price']}." if option else ""
                return _say(f"I left out {first['name']} because it {first['why']}.{offer}")
            if result["note"]:
                options = ", ".join(
                    f"{d['name']} at {r['name']} (₹{d['price']})"
                    for r in result["closest"] for d in r["dishes"][:1]
                )
                return _say(f"{result['note']} {options}".strip())
            if self.ask_first:
                return _say("Here are some choices. Press Add to cart on the one you like.")
            for r in result["restaurants"]:
                if r["dishes"]:
                    return _call("add_to_cart", dish_id=r["dishes"][0]["dish_id"], quantity=1)
            return _say("That restaurant is closed right now.")
        if name == "add_to_cart":
            return _call("preview_order")
        if name == "preview_order":
            return _say("Here is your order. Say yes to place it.")
        if name == "place_order":
            return _say(f"Order #{result['order_id']} is placed. About {result['eta_minutes']} minutes.")
        return _say(f"Order #{result['order_id']} is {result['status']}.")
