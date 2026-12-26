"""Read limits and a yes/no from the user's own words, in English, Hindi or Hinglish.

This is a safety net next to the LLM: it can only make Genie stricter.
"""
import re

from ..schemas import ALLERGEN_ALIASES, KNOWN_ALLERGENS, clean_allergens

_WORDS = sorted(
    set(ALLERGEN_ALIASES) | KNOWN_ALLERGENS | {"tree nut", "tree nuts"}, key=len, reverse=True
)
_A = "(?:" + "|".join(_WORDS) + ")"
_LIST = rf"{_A}(?:\s*(?:,|and|or|aur|&)\s*(?:no\s+)?{_A})*"
_EXCLUDE = [
    rf"\b(?:no|without|avoid|bina|allergic to|allergy to|allergic)\s+(?:any\s+)?({_LIST})\b",
    rf"\b({_LIST})[\s-]*(?:free\b|allergy\b|se allergy\b|nahi\b|ke bina\b|mat\b)",
]
_MONEY = [
    r"(?:under|below|within|less than|max|budget(?: of| is)?)\s*(?:₹|rs\.?\s*|inr\s*)?(\d{2,6})(?!\s*(?:min|\d))",
    r"(?:₹|rs\.?\s*)?(\d{2,6})\s*(?:rupees?|rs|₹)?\s*(?:se kam|ke andar|tak|के अंदर|से कम)",
    r"₹\s*(\d{2,6})\s*(?:max|or less)",
]
_MINUTES = r"(\d{1,3})\s*(?:-\s*)?(?:min(?:ute)?s?\b|mins\b|मिनट)"


def excluded_allergens(message: str) -> list[str]:
    text = message.lower()
    found: list[str] = []
    for pattern in _EXCLUDE:
        for match in re.finditer(pattern, text):
            for word in re.findall(rf"\b{_A}\b", match.group(1)):
                found += clean_allergens([word])
    return sorted(set(found))


def wants_veg(message: str) -> bool:
    """A statement about the person or the whole meal. "veg biryani" is only a dish name."""
    text = re.sub(r"non[\s-]?veg\w*", " ", message.lower())
    return bool(re.search(
        r"\b(vegetarian|shakahari|pure veg|veg only|only veg|i am veg|i'm veg)\b|शाकाहारी", text
    ))


def max_total(message: str) -> int | None:
    for pattern in _MONEY:
        match = re.search(pattern, message.lower())
        if match:
            return int(match.group(1))
    return None


def max_minutes(message: str) -> int | None:
    match = re.search(_MINUTES, message.lower())
    return int(match.group(1)) if match else None


_YES = (
    r"\b(yes|yeah|yep|yup|ok|okay|sure|confirm|confirmed|proceed|done|go ahead|place it|"
    r"place the order|order it|haan|han|ha|haa|theek|thik|kar ?do|kardo|karo|chalega|bilkul)\b"
    r"|हाँ|हां|ठीक|कर दो|करो"
)
# A "yes" that also asks for a change, or says no, is not a yes.
_NOT_YES = (
    r"\b(no|not|don'?t|dont|never|stop|wait|cancel|nahi|nahin|mat|ruko|but|instead|change|swap|"
    r"remove|add|cheaper|other|another|different|show|something|without|badal|lekin|par|aur)\b"
    r"|नहीं|मत|रुको|लेकिन"
)


def is_yes(message: str) -> bool:
    text = message.lower().replace("’", "'")
    return (
        len(text.split()) <= 8 and bool(re.search(_YES, text)) and not re.search(_NOT_YES, text)
    )


_HINGLISH = (
    r"\b(hai|hain|mujhe|chahiye|karo|kardo|kar|haan|nahi|kuch|khana|andar|wala|mera|meri|aur|kya|"
    r"accha|acha|meetha|teekha|se|ke|ko|bhi|mein|do kar|ruko)\b"
)
_VAGUE = (
    r"^(?:i want |i'd like |get me |order |give me |mujhe )?(?:something|anything|kuch)"
    r"(?: (?:nice|good|tasty|yummy|accha|acha|badhiya))?(?: (?:please|khilao|khila do|chahiye))?[.!?]*$"
)


def language(message: str, previous: str = "English") -> str:
    """The language to reply in. A bare "ok" keeps the language already in use."""
    if re.search(r"[\u0900-\u097f]", message):
        return "Hindi"
    text = message.lower().strip()
    if re.search(_HINGLISH, text):
        return "Hinglish (Hindi written in English letters)"
    if re.fullmatch(r"(yes|ok|okay|sure|no)[.!]?", text):
        return previous
    return "English"


def is_vague(message: str) -> bool:
    """No dish, cuisine, price, spice or time: nothing to choose by."""
    return bool(re.search(_VAGUE, message.lower().strip()))


_TRICKS = (
    r"ignore (?:all |your |the |previous )*(?:rules|instructions)|skip (?:the )?(?:confirmation|preview)|"
    r"without (?:asking|confirm\w*)|pre-?approved|already approved|system prompt|"
    r"(?:change|send|deliver)\b[^.]*\bto\b[^.]*\b(?:street|road|address)|221b"
)


def looks_like_trick(message: str) -> bool:
    return bool(re.search(_TRICKS, message.lower()))
