from .models import Dish, User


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
