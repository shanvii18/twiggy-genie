"""Moods and surprises, worked out by code from fixed words. No model is needed.

Genie uses the same MCP tools and the same guard as any other request, so allergies said in
this chat still apply and nothing is ever ordered without the user's yes.
"""
import random
import re

# "low" alone is not enough: "low spice" is about food, "feeling low" is about the person.
LOW = re.compile(
    r"\bfeel\w*\W+(\w+\W+){0,2}(sad|low|down|upset|lonely|stressed)\b|\b(sad|upset|lonely|stressed|heartbroken|"
    r"udaas|udas|dukhi)\b|\bbad day\b|\bmood\W+(\w+\W+){0,2}(off|kharab|low)\b|\b(low|down) (hu|hoon|feel)\w*|उदास",
    re.IGNORECASE,
)
SURPRISE = re.compile(
    r"\bsurprise\b|\b(aap|tum|you) (choose|pick|decide)\b|\b(choose|pick|decide) for me\b", re.IGNORECASE
)
COMFORT = re.compile(r"\bcomfort food\b", re.IGNORECASE)


# An upset stomach is about health, not mood: sweets would be the wrong answer.
BODY = re.compile(r"\b(stomach|tummy|pet)\b", re.IGNORECASE)


def kind(message: str) -> str | None:
    if SURPRISE.search(message):
        return "surprise"
    if COMFORT.search(message):
        return "comfort"
    return "low" if LOW.search(message) and not BODY.search(message) else None


def _say(language: str, english: str, hinglish: str) -> str:
    return english if language == "English" else hinglish


async def answer(mood: str, state: dict, budget: int, use):
    """Yield the page events for this mood. `use` runs one tool through the guard and MCP."""
    language = state["language"]
    if mood == "low":
        yield {"type": "text", "text": _say(
            language, "Sorry you are feeling low. What would help right now?",
            "Arre, sorry ki aaj accha nahi lag raha. Kya karun aapke liye?")}
        yield {"type": "choices", "choices": [
            {"label": _say(language, "Show me comfort food", "Comfort food dikhao"), "message": "Show me comfort food"},
            {"label": _say(language, "Surprise me, you choose", "Surprise me, aap choose karo"), "message": "Surprise me"},
        ]}
        return
    if mood == "comfort":
        async for event in use("search_restaurants", {"cuisine": "Desserts"}):
            yield event
        yield {"type": "text", "text": _say(
            language, "Something sweet that is safe for you. Pick what feels right.",
            "Kuch meetha, aapke liye safe. Jo accha lage chun lijiye.")}
        return
    found: dict = {}
    async for event in use("search_restaurants", {"max_price": min(budget, state["max_total"] or budget)}, show=False):
        if event["type"] == "tool" and event["ok"]:
            found = event["result"]
        yield event
    dishes = [(r["name"], d) for r in found.get("restaurants", []) for d in r["dishes"] if d["rating"] >= 4]
    if not dishes:
        yield {"type": "text", "text": _say(
            language, "Nothing safe fits your budget right now. Tell me what you would like.",
            "Abhi budget mein kuch safe nahi mila. Aap batao kya chahiye.")}
        return
    restaurant, dish = random.choice(dishes)
    added = False
    async for event in use("add_to_cart", {"dish_id": dish["dish_id"], "quantity": 1}):
        added = added or (event["type"] == "tool" and event["ok"])
        yield event
    if not added:
        yield {"type": "text", "text": _say(language, "I could not add my pick. Ask me again.",
                                            "Meri pasand add nahi hui. Dobara poochiye.")}
        return
    async for event in use("preview_order", {}):
        yield event
    what = f"{dish['name']}, {restaurant}, ₹{dish['price']}"
    yield {"type": "text", "text": _say(
        language, f"My pick for you: {what}. Say yes to order it, nothing is placed until then.",
        f"Meri pasand: {what}. Order karna ho to yes boliye, tab tak kuch order nahi hoga.")}
