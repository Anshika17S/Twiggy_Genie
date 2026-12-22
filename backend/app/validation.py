import math
import re

from fastapi import HTTPException

ALLOWED_DIETS = ("veg", "jain", "eggetarian", "nonveg")
ALLOWED_ALLERGENS = (
    "dairy",
    "gluten",
    "soy",
    "peanut",
    "tree_nut",
    "egg",
    "shellfish",
)
ALLERGEN_ALIASES = {
    "peanuts": "peanut",
    "nuts": "tree_nut",
    "tree nuts": "tree_nut",
    "milk": "dairy",
    "eggs": "egg",
}

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def normalize_email(email: str) -> str:
    value = email.strip().lower()
    if not value or not _EMAIL_RE.match(value):
        raise HTTPException(status_code=400, detail="Invalid email address.")
    return value


def normalize_diet(diet: str) -> str:
    value = diet.strip().lower()
    if value not in ALLOWED_DIETS:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid diet '{diet}'. Allowed values: {', '.join(ALLOWED_DIETS)}.",
        )
    return value


def normalize_allergens(allergens: list[str] | None) -> list[str]:
    if allergens is None:
        return []
    result: list[str] = []
    seen: set[str] = set()
    for raw in allergens:
        cleaned = " ".join(raw.strip().lower().split())
        canonical = ALLERGEN_ALIASES.get(cleaned, cleaned)
        if canonical not in ALLOWED_ALLERGENS:
            raise HTTPException(
                status_code=400,
                detail=(
                    f"Unknown allergen '{raw}'. "
                    f"Allowed values: {', '.join(ALLOWED_ALLERGENS)}."
                ),
            )
        if canonical not in seen:
            seen.add(canonical)
            result.append(canonical)
    return result


def validate_city(city: str) -> str:
    value = city.strip()
    if not value:
        raise HTTPException(
            status_code=400, detail="city must be a non-empty string."
        )
    return value


def validate_budget(budget: float) -> float:
    if not math.isfinite(budget) or budget <= 0:
        raise HTTPException(
            status_code=400, detail="budget must be a positive number."
        )
    return float(budget)
