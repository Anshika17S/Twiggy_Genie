import math
import os
from pathlib import Path

from dotenv import load_dotenv

ENV_PATH = Path(__file__).resolve().parent.parent / ".env"
load_dotenv(dotenv_path=ENV_PATH)

TOKEN_TTL_DAYS = 30
ORDER_CONFIRMATION_TTL_MINUTES = 10
HIGH_VALUE_ORDER_THRESHOLD = 2000.0


def get_database_url() -> str:
    url = os.getenv("DATABASE_URL", "").strip()
    if not url:
        raise RuntimeError(
            "DATABASE_URL is not set. Define it in backend/.env or the environment."
        )
    return url


def get_sim_speed() -> float:
    raw = os.getenv("SIM_SPEED", "1.0").strip()
    if not raw:
        return 1.0
    try:
        value = float(raw)
    except ValueError as exc:
        raise RuntimeError("SIM_SPEED must be a positive number.") from exc
    if not math.isfinite(value) or value <= 0:
        raise RuntimeError("SIM_SPEED must be a positive finite number.")
    return value
