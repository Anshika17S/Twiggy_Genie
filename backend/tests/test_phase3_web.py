"""Phase 3 web smoke test; uses an isolated temporary SQLite database."""

import asyncio
import faulthandler
import json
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

from app import database, main, order_service
from app.main import app
from app.models import Order, Restaurant, utcnow
from app.security import authenticate_token_value


class FakeLLM:
    def __init__(self):
        self.calls = []
        self.chat = SimpleNamespace(
            completions=SimpleNamespace(create=self.create)
        )

    async def create(self, **kwargs):
        self.calls.append(kwargs)

        async def chunks():
            delta = SimpleNamespace(content="Hello from the test Genie.", tool_calls=None)
            yield SimpleNamespace(choices=[SimpleNamespace(delta=delta)], usage=None)

        return chunks()


async def test_latest_order_restore_and_tracking(client, owner_token: str) -> None:
    other_signup = await client.post(
        "/api/auth/signup",
        json={
            "name": "Other User",
            "email": "phase3-other@example.test",
            "password": "test-password",
        },
    )
    assert other_signup.status_code == 201, other_signup.text
    other_headers = {"Authorization": f"Bearer {other_signup.json()['token']}"}

    with database.SessionLocal() as db:
        owner = authenticate_token_value(db, owner_token)
        db.add(
            Restaurant(
                id="R_PHASE3_TRACK",
                name="Tracking Test Kitchen",
                city="Bengaluru",
                cuisine="Indian",
                description="Test fixture",
                lat=12.9716,
                lng=77.5946,
                rating=4.5,
                open_hours="00:00-23:59",
                is_open=True,
                price_band=1,
            )
        )
        db.flush()
        previous_order = Order(
            user_id=owner.id,
            restaurant_id="R_PHASE3_TRACK",
            status="DELIVERED",
            total=80,
            eta_minutes=5,
            created_at=utcnow(),
            updated_at=utcnow(),
        )
        db.add(previous_order)
        db.flush()
        previous_order_id = previous_order.id
        order = Order(
            user_id=owner.id,
            restaurant_id="R_PHASE3_TRACK",
            status="PLACED",
            total=100,
            eta_minutes=5,
            created_at=utcnow(),
            updated_at=utcnow(),
        )
        db.add(order)
        db.commit()
        db.refresh(order)
        order_id = order.id

    previous_poll = main.ORDER_TRACKING_POLL_SECONDS
    previous_speed = order_service.get_sim_speed
    main.ORDER_TRACKING_POLL_SECONDS = 0.02
    order_service.get_sim_speed = lambda: 1.0

    owner_headers = {"Authorization": f"Bearer {owner_token}"}
    owner_orders = await client.get("/api/orders", headers=owner_headers)
    other_orders = await client.get("/api/orders", headers=other_headers)
    assert owner_orders.status_code == 200
    assert [item["id"] for item in owner_orders.json()] == [
        order_id,
        previous_order_id,
    ]
    assert other_orders.status_code == 200 and other_orders.json() == []

    async def cancel_order_during_stream() -> None:
        await asyncio.sleep(0.05)
        with database.SessionLocal() as db:
            db.query(Order).filter(Order.id == order_id).update(
                {Order.status: "CANCELLED", Order.updated_at: utcnow()}
            )
            db.commit()

    cancel_task = asyncio.create_task(cancel_order_during_stream())
    try:
        response = await asyncio.wait_for(
            client.get(
                f"/api/orders/{order_id}/events",
                headers=owner_headers,
            ),
            timeout=5,
        )
        await asyncio.wait_for(cancel_task, timeout=2)
    finally:
        main.ORDER_TRACKING_POLL_SECONDS = previous_poll
        order_service.get_sim_speed = previous_speed
        if not cancel_task.done():
            cancel_task.cancel()

    status_events = []
    for block in response.text.split("\n\n"):
        if block.startswith("event: status"):
            data_line = next(line for line in block.splitlines() if line.startswith("data:"))
            status_events.append(json.loads(data_line[5:].strip()))

    assert response.status_code == 200
    assert [event["status"] for event in status_events] == ["PLACED", "CANCELLED"]
    assert all(event["order_id"] == order_id for event in status_events)
    assert not response.request.url.query

    unauthenticated = await client.get(f"/api/orders/{order_id}/events")
    foreign_order = await client.get(
        f"/api/orders/{order_id}/events", headers=other_headers
    )
    assert unauthenticated.status_code == 401
    assert foreign_order.status_code == 404


async def run_smoke_test() -> None:
    transport = httpx2.ASGITransport(app=app)
    app.state.internal_mcp_transport = transport
    fake_llm = FakeLLM()
    app.state.llm_client_factory = lambda _config: fake_llm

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
                assert '<details class="trace-panel" open>' in home.text

                css = await client.get("/static/styles.css")
                js = await client.get("/static/app.js")
                assert css.status_code == 200 and "max-width: 720px" in css.text
                assert js.status_code == 200 and "textContent" in js.text
                assert "innerHTML" not in js.text
                assert 'request("/api/orders")' in js.text
                assert '["DELIVERED", "CANCELLED"].includes(latest.status)' in js.text
                voice_result = js.text.split("voiceRecognition.onresult = (event) => {", 1)[1].split(
                    "voiceRecognition.onerror", 1
                )[0]
                assert "input.value = transcript;" in voice_result
                assert "input.focus();" in voice_result
                assert "sendMessage" not in voice_result
                assert 'replace(/\\*\\*/g, "")' in js.text
                assert "traceState.pendingAsterisks" in js.text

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
                system_prompt = fake_llm.calls[0]["messages"][0]["content"]
                assert "plain text only" in system_prompt
                assert "such as ** or *" in system_prompt

                await asyncio.wait_for(
                    test_latest_order_restore_and_tracking(client, token),
                    timeout=10,
                )

                assert app.router.routes[-1].path == "/mcp"
                print("[PASS] root and static UI assets")
                print("[PASS] signup, login, profile, and cart APIs")
                print("[PASS] streamed chat API and final /mcp mount")
                print("[PASS] plain-text prompt and default-open tool activity")
                print("[PASS] latest-order restore and authenticated SSE tracking")
    finally:
        app.state.internal_mcp_transport = None
        app.state.llm_client_factory = None
        database.engine.dispose()
        _tmpdir.cleanup()
        faulthandler.cancel_dump_traceback_later()


if __name__ == "__main__":
    asyncio.run(run_smoke_test())
