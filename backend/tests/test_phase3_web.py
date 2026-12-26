"""Phase 3 web smoke test; uses an isolated temporary SQLite database."""

import asyncio
import faulthandler
import os
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace

faulthandler.dump_traceback_later(60, exit=True)

BACKEND_DIR = Path(__file__).resolve().parents[1]
_tmpdir = tempfile.TemporaryDirectory(prefix="twiggy_phase3_test_")
_db_path = Path(_tmpdir.name) / "test.sqlite3"
os.environ["DATABASE_URL"] = f"sqlite:///{_db_path.as_posix()}"
os.environ["LLM_MODEL"] = "fake-ui-model"
sys.path.insert(0, str(BACKEND_DIR))

import httpx2

from app import database
from app.main import app


class FakeLLM:
    def __init__(self):
        self.chat = SimpleNamespace(
            completions=SimpleNamespace(create=self.create)
        )

    async def create(self, **_kwargs):
        async def chunks():
            delta = SimpleNamespace(content="Hello from the test Genie.", tool_calls=None)
            yield SimpleNamespace(choices=[SimpleNamespace(delta=delta)], usage=None)

        return chunks()


async def run_smoke_test() -> None:
    transport = httpx2.ASGITransport(app=app)
    app.state.internal_mcp_transport = transport
    app.state.llm_client_factory = lambda _config: FakeLLM()

    try:
        async with app.router.lifespan_context(app):
            async with httpx2.AsyncClient(
                transport=transport,
                base_url="http://localhost:8000",
                timeout=10.0,
            ) as client:
                home = await client.get("/")
                assert home.status_code == 200
                assert "Twiggy Genie" in home.text

                css = await client.get("/static/styles.css")
                js = await client.get("/static/app.js")
                assert css.status_code == 200 and "max-width: 720px" in css.text
                assert js.status_code == 200 and "textContent" in js.text
                assert "innerHTML" not in js.text

                signup = await client.post(
                    "/api/auth/signup",
                    json={
                        "name": "Test User",
                        "email": "phase3@example.test",
                        "password": "test-password",
                    },
                )
                assert signup.status_code == 201, signup.text
                token = signup.json()["token"]
                headers = {"Authorization": f"Bearer {token}"}

                profile = await client.get("/api/me", headers=headers)
                assert profile.status_code == 200
                updated = await client.put(
                    "/api/me",
                    headers=headers,
                    json={
                        "city": "Bengaluru",
                        "address_text": "Test address",
                        "diet": "veg",
                        "allergens": [],
                        "default_budget": 500,
                    },
                )
                assert updated.status_code == 200
                assert updated.json()["city"] == "Bengaluru"
                assert updated.json()["default_budget"] == 500

                cart = await client.get("/api/cart", headers=headers)
                assert cart.status_code == 200 and cart.json()["items"] == []

                login = await client.post(
                    "/api/auth/login",
                    json={
                        "email": "phase3@example.test",
                        "password": "test-password",
                    },
                )
                assert login.status_code == 200
                login_headers = {
                    "Authorization": f"Bearer {login.json()['token']}"
                }
                chat = await client.post(
                    "/api/chat",
                    headers=login_headers,
                    json={"message": "hello"},
                )
                assert chat.status_code == 200
                assert "event: text" in chat.text
                assert "Hello from the test Genie." in chat.text
                assert "event: done" in chat.text

                assert app.router.routes[-1].path == "/mcp"
                print("[PASS] root and static UI assets")
                print("[PASS] signup, login, profile, and cart APIs")
                print("[PASS] streamed chat API and final /mcp mount")
    finally:
        app.state.internal_mcp_transport = None
        app.state.llm_client_factory = None
        database.engine.dispose()
        _tmpdir.cleanup()
        faulthandler.cancel_dump_traceback_later()


if __name__ == "__main__":
    asyncio.run(run_smoke_test())
