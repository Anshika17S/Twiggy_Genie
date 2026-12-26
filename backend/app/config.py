import math
import os
from pathlib import Path

from dotenv import load_dotenv

ENV_PATH = Path(__file__).resolve().parent.parent / ".env"
load_dotenv(dotenv_path=ENV_PATH)

TOKEN_TTL_DAYS = 30
ORDER_CONFIRMATION_TTL_MINUTES = 10
HIGH_VALUE_ORDER_THRESHOLD = 2000.0
DEFAULT_MCP_ALLOWED_HOSTS = (
    "localhost",
    "localhost:*",
    "twiggy-genie-mzum.onrender.com",
    "twiggy-genie-mzum.onrender.com:*",
)
DEFAULT_MCP_ALLOWED_ORIGINS = (
    "http://localhost",
    "http://localhost:*",
    "https://localhost",
    "https://localhost:*",
    "https://twiggy-genie-mzum.onrender.com",
)


def _split_csv_env(name: str, defaults: tuple[str, ...]) -> list[str]:
    raw = os.getenv(name, "").strip()
    if not raw:
        return list(defaults)
    items = [item.strip() for item in raw.split(",") if item.strip()]
    return items or list(defaults)


def get_mcp_allowed_hosts() -> list[str]:
    return _split_csv_env("MCP_ALLOWED_HOSTS", DEFAULT_MCP_ALLOWED_HOSTS)


def get_mcp_allowed_origins() -> list[str]:
    return _split_csv_env("MCP_ALLOWED_ORIGINS", DEFAULT_MCP_ALLOWED_ORIGINS)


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
