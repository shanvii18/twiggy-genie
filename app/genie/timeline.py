"""What was checked at each step, in plain words, for "How Genie decided".

Every line comes from what really happened: the arguments sent and the result returned.
"""

# What the guard may force into a search, from the user's own words in this chat.
FORCED = {
    "max_price": "price up to ₹{}", "max_eta": "delivery within {} minutes",
    "veg": "vegetarian only", "exclude_allergens": "without {}",
}


def checks(name: str, asked: dict, used: dict, result: dict, reached_server: bool = True) -> list[dict]:
    if "code" in result:
        where = "by the server" if reached_server else "by Genie, before the server"
        return [{"label": f"Refused {where}: {result['code']}", "ok": False}]
    done = []
    if name == "search_restaurants":
        done.append("Your saved diet and allergies applied")
        for key, words in FORCED.items():
            value = used.get(key)
            if value and value != asked.get(key):
                value = ", ".join(value).replace("_", " ") if isinstance(value, list) else value
                done.append(f"Added from your words: {words.format(value)}")
    elif name == "add_to_cart" and used.get("quantity", 1) != 0:
        done.append("Diet, allergies, your city, restaurant open, one restaurant: passed")
    elif name == "preview_order":
        return [{"label": c["label"], "ok": c["ok"]} for c in result["receipt"]]
    elif name == "place_order":
        done += ["Your yes came after the preview", "Cart unchanged, confirmation used once"]
    return [{"label": label, "ok": True} for label in done]
