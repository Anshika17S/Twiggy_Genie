import math
import os
from pathlib import Path

from dotenv import load_dotenv

ENV_PATH = Path(__file__).resolve().parent.parent / ".env"
load_dotenv(dotenv_path=ENV_PATH)

from urllib.parse import urlparse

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
MAX_TOOL_CALLS_PER_TURN = 8
MAX_HISTORY_MESSAGES_FOR_LLM = 12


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


def get_internal_mcp_url() -> str:
    explicit = os.getenv("INTERNAL_MCP_URL", "").strip()
    if explicit:
        return explicit
    port = os.getenv("PORT", "8000").strip() or "8000"
    return f"http://127.0.0.1:{port}/mcp"


def get_internal_mcp_host_header(mcp_url: str | None = None) -> str:
    """Always send Host: localhost[:port] so DEFAULT_MCP_ALLOWED_HOSTS stays strict."""
    url = mcp_url or get_internal_mcp_url()
    parsed = urlparse(url)
    if parsed.port:
        return f"localhost:{parsed.port}"
    return "localhost"


def get_llm_config() -> dict:
    timeout_raw = os.getenv("LLM_TIMEOUT_SECONDS", "30").strip()
    retries_raw = os.getenv("LLM_MAX_RETRIES", "2").strip()
    retry_wait_raw = os.getenv("LLM_MAX_RETRY_WAIT_SECONDS", "20").strip()
    try:
        timeout = max(1.0, float(timeout_raw)) if timeout_raw else 30.0
    except ValueError:
        timeout = 30.0
    try:
        max_retries = max(0, min(5, int(retries_raw))) if retries_raw else 2
    except ValueError:
        max_retries = 2
    try:
        retry_wait = float(retry_wait_raw) if retry_wait_raw else 20.0
        if not math.isfinite(retry_wait) or retry_wait < 0:
            retry_wait = 20.0
    except ValueError:
        retry_wait = 20.0

    return {
        "api_key": os.getenv("LLM_API_KEY", "").strip(),
        "base_url": os.getenv("LLM_BASE_URL", "").strip(),
        "model": os.getenv("LLM_MODEL", "").strip(),
        "timeout_seconds": timeout,
        "max_retries": max_retries,
        "max_retry_wait_seconds": retry_wait,
    }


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
