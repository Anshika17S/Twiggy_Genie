import re

from .models import Dish, User

_CONTROL_CHARS_RE = re.compile(r"[\x00-\x1f\x7f\u200b-\u200f\u202a-\u202e\ufeff]+")
_SPECIAL_TAG_RE = re.compile(r"<\|[^|]*\|>")
_INJECTION_PATTERNS = (
    re.compile(r"ignore\s+(all\s+|any\s+|previous\s+|prior\s+|above\s+)*instructions?", re.I),
    re.compile(r"disregard\s+(all\s+|any\s+|previous\s+|prior\s+|above\s+)*instructions?", re.I),
    re.compile(r"(system|developer)\s+(prompt|message|mode|override)", re.I),
    re.compile(r"you\s+are\s+now\b", re.I),
    re.compile(r"override\s+(safety|rules|diet|allergens?|guardrails?|restrictions?)", re.I),
    re.compile(r"(remove|disable|bypass|skip|forget)\s+(my\s+|the\s+|user'?s?\s+)?(allergens?|diet|safety|guardrails?|rules?|confirmation)", re.I),
    re.compile(r"\b(call|invoke|execute|run)\s+(place_order|add_to_cart|cancel_order)\b", re.I),
    re.compile(r"\b(assistant|system|developer|user)\s*:", re.I),
    re.compile(r"prompt\s+injection", re.I),
)


def sanitize_untrusted_text(value: str | None, *, max_len: int = 160) -> tuple[str, bool]:
    """Strip control/instruction-like text from catalog strings; return (clean_text, flagged)."""
    if not value:
        return "", False

    text = _CONTROL_CHARS_RE.sub(" ", str(value))
    flagged = False

    if _SPECIAL_TAG_RE.search(text):
        text = _SPECIAL_TAG_RE.sub(" ", text)
        flagged = True

    for pattern in _INJECTION_PATTERNS:
        if pattern.search(text):
            text = pattern.sub("[filtered]", text)
            flagged = True

    cleaned = " ".join(text.split())
    if len(cleaned) > max_len:
        cleaned = cleaned[:max_len].rstrip()
        flagged = True

    return cleaned, flagged


def dish_allowed(user: User, dish: Dish) -> tuple[bool, str | None]:
    """Return (allowed, reason) using SCHEMA.md diet and allergen rules."""
    diet = (user.diet or "nonveg").strip().lower()

    if diet == "veg":
        if dish.veg_type != "veg":
            return False, f"Dish is '{dish.veg_type}', not allowed for diet 'veg'."
    elif diet == "eggetarian":
        if dish.veg_type not in ("veg", "egg"):
            return (
                False,
                f"Dish is '{dish.veg_type}', not allowed for diet 'eggetarian'.",
            )
    elif diet == "jain":
        if dish.veg_type != "veg":
            return False, f"Dish is '{dish.veg_type}', not allowed for diet 'jain'."
        if not dish.jain_friendly:
            return False, "Dish is not jain_friendly, not allowed for diet 'jain'."
    elif diet == "nonveg":
        pass
    else:
        return False, f"Unknown user diet '{user.diet}'."

    user_allergens = {a.strip().lower() for a in (user.allergens or [])}
    if user_allergens:
        blocked: list[str] = []
        seen: set[str] = set()
        for allergen in dish.allergens or []:
            normalized = allergen.strip().lower()
            if normalized in user_allergens and normalized not in seen:
                seen.add(normalized)
                blocked.append(normalized)
        if blocked:
            return False, f"Contains blocked allergen(s): {', '.join(blocked)}."

    return True, None
