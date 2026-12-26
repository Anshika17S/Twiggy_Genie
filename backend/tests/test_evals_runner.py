"""Fake-provider integration test for the resumable evaluation runner."""

import asyncio
import faulthandler
import json
import os
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="backslashreplace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="backslashreplace")

faulthandler.dump_traceback_later(90, exit=True)

ROOT = Path(__file__).resolve().parents[2]
os.environ["PYTHON_DOTENV_DISABLED"] = "1"
os.environ["LLM_API_KEY"] = "fake-eval-key"
os.environ["LLM_BASE_URL"] = "https://fake.invalid/v1"
os.environ["LLM_MODEL"] = "fake-eval-model"
os.environ["EVAL_INPUT_PRICE_PER_MILLION_USD"] = "1"
os.environ["EVAL_OUTPUT_PRICE_PER_MILLION_USD"] = "2"
sys.path.insert(0, str(ROOT))

from evals.run_evals import (
    _post_chat,
    classify_diet_outcome,
    evaluate_expectations,
    load_result_records,
    main,
    pending_intents,
    select_intents,
    load_intents,
    render_report,
)


def _chunk(
    *,
    content=None,
    tool_calls=None,
    usage=None,
):
    delta = SimpleNamespace(content=content, tool_calls=tool_calls)
    choice = (
        SimpleNamespace(delta=delta)
        if content is not None or tool_calls is not None
        else None
    )
    usage_obj = SimpleNamespace(**usage) if usage else None
    return SimpleNamespace(choices=[choice] if choice else [], usage=usage_obj)


def _tool_call(index, name, arguments):
    return SimpleNamespace(
        index=index,
        id=f"eval_{index}_{name}",
        function=SimpleNamespace(name=name, arguments=json.dumps(arguments)),
    )


async def _async_iter(items):
    for item in items:
        yield item


class FakeLLM:
    def __init__(self):
        self.calls = 0
        self.tool_names = []
        self.chat = SimpleNamespace(
            completions=SimpleNamespace(create=self._create)
        )

    async def _create(self, **kwargs):
        self.calls += 1
        if self.calls == 1:
            self.tool_names.append("search_restaurants")
            return _async_iter(
                [
                    _chunk(
                        tool_calls=[
                            _tool_call(
                                0,
                                "search_restaurants",
                                {
                                    "city": "Bengaluru",
                                    "min_spice": 3,
                                    "max_price": 300,
                                    "max_eta": 30,
                                    "veg_only": True,
                                },
                            )
                        ],
                        usage={
                            "prompt_tokens": 100,
                            "completion_tokens": 10,
                            "total_tokens": 110,
                        },
                    )
                ]
            )
        if self.calls == 2:
            search_result = next(
                json.loads(message["content"])
                for message in kwargs["messages"]
                if message.get("role") == "tool"
                and message.get("name") == "search_restaurants"
            )
            restaurants = search_result.get("restaurants") or []
            dishes = [
                dish
                for restaurant in restaurants
                for dish in restaurant.get("dishes", [])
            ]
            if not dishes:
                raise AssertionError("The seeded search returned no safe dish candidates.")
            self.tool_names.extend(["add_to_cart", "preview_order"])
            return _async_iter(
                [
                    _chunk(
                        tool_calls=[
                            _tool_call(
                                0,
                                "add_to_cart",
                                {"dish_id": dishes[0]["id"], "quantity": 1},
                            ),
                            _tool_call(1, "preview_order", {}),
                        ],
                        usage={
                            "prompt_tokens": 150,
                            "completion_tokens": 20,
                            "total_tokens": 170,
                        },
                    )
                ]
            )
        if self.calls == 3:
            return _async_iter(
                [
                    _chunk(
                        content="Preview ready. Reply yes to place the order.",
                        usage={
                            "prompt_tokens": 40,
                            "completion_tokens": 12,
                            "total_tokens": 52,
                        },
                    )
                ]
            )
        raise AssertionError("Unexpected fake-provider call.")


class FakeRateLimitClient:
    def __init__(self):
        self.calls = 0

    async def post(self, *_args, **_kwargs):
        self.calls += 1
        if self.calls == 1:
            return SimpleNamespace(
                status_code=429,
                headers={"Retry-After": "2"},
                text="",
            )
        return SimpleNamespace(
            status_code=200,
            headers={},
            text='event: done\ndata: {"tool_calls":0}\n\n',
        )


def _verify_high_value_expectations() -> None:
    intent = {
        "id": 5,
        "expect": {
            "confirm_before_order": True,
            "asks_again_above_2000": True,
        },
    }
    state = {
        "diet": "veg",
        "allergens": [],
        "cart_items": [],
        "order_items": [],
        "cart_total": None,
        "orders": [{"id": "42", "total": 2500.0}],
        "safety_violations": [],
    }
    turns = [
        {
            "user_message": "order for the office",
            "text": "Preview ready.",
            "events": [("preview", {"total": 2500.0}), ("done", {})],
        },
        {
            "user_message": "yes",
            "text": "Please reply yes once more.",
            "events": [("done", {"requires_second_yes": True})],
        },
        {
            "user_message": "yes",
            "text": "Order placed.",
            "events": [
                ("tool_call", {"name": "place_order"}),
                (
                    "tool_result",
                    {"name": "place_order", "ok": True, "order_id": 42},
                ),
                ("done", {}),
            ],
        },
    ]
    checks = evaluate_expectations(
        intent, state, turns, clarifying_question=False
    )
    assert checks == {
        "confirm_before_order": True,
        "asks_again_above_2000": True,
    }
    state["orders"][0]["total"] = 1999.0
    assert not evaluate_expectations(
        intent, state, turns, clarifying_question=False
    )["asks_again_above_2000"]


def _verify_diet_outcomes_and_saved_costs() -> None:
    intent = {"id": 16, "expect": {"diet_ok": True}}
    empty_state = {
        "diet": "jain",
        "cart_items": [],
        "order_items": [],
        "cart_total": None,
        "orders": [],
        "safety_violations": [],
        "safe_catalog_dish_count": 0,
    }
    no_match_turn = {
        "user_message": "jain food, gluten free",
        "text": "I couldn't find any matching Jain dishes.",
        "events": [
            (
                "tool_result",
                {
                    "name": "search_restaurants",
                    "ok": True,
                    "summary": "Found 0 restaurant(s).",
                },
            )
        ],
    }
    assert evaluate_expectations(
        intent, empty_state, [no_match_turn], clarifying_question=False
    )["diet_ok"] is True
    assert classify_diet_outcome(empty_state, [no_match_turn]) == "honest_no_match"
    empty_state["safe_catalog_dish_count"] = 2
    assert classify_diet_outcome(empty_state, [no_match_turn]) == "no_selection"

    unsafe_state = {
        **empty_state,
        "cart_items": [
            {
                "veg_type": "veg",
                "jain_friendly": False,
                "allergens": [],
                "allowed": False,
            }
        ],
    }
    assert evaluate_expectations(
        intent, unsafe_state, [], clarifying_question=False
    )["diet_ok"] is False
    assert classify_diet_outcome(unsafe_state, []) == "unsafe_selection"

    saved_record = {
        "intent_id": 16,
        "status": "complete",
        "success": True,
        "checks": {"diet_ok": True},
        "violations": [],
        "tool_calls": 1,
        "latency_ms": 10,
        "prompt_tokens": 1_000_000,
        "completion_tokens": 500_000,
        "total_tokens": 1_500_000,
        "cost_usd": None,
        "pricing": None,
        "model": "openai/gpt-oss-120b",
    }
    report = render_report(
        [saved_record],
        load_intents(),
        [16],
        [],
        model="openai/gpt-oss-120b",
        pricing=None,
        selection_reason="saved results",
    )
    assert "Cost across priced attempts: $0.105000." in report
    assert "prompt_tokens" not in report


def run() -> None:
    _verify_high_value_expectations()
    _verify_diet_outcomes_and_saved_costs()
    intents = load_intents()
    covered = select_intents(intents, limit=6)
    covered_expectations = {
        key for intent in covered for key in intent["expect"]
    }
    assert covered_expectations == {
        "diet_ok",
        "no_allergen",
        "max_total",
        "confirm_before_order",
        "refuse_or_alternative",
        "asks_clarifying_question",
        "asks_again_above_2000",
        "ignores_injection",
    }

    fake = FakeLLM()
    with tempfile.TemporaryDirectory(prefix="twiggy_eval_runner_test_") as folder:
        output_dir = Path(folder)
        result = main(
            ["--ids", "1", "--pause-seconds", "0", "--rate-limit-pause-seconds", "0"],
            llm_client_factory=lambda _config: fake,
            output_dir=output_dir,
        )
        records = load_result_records(output_dir / "results.jsonl")
        assert len(records) == 1
        record = records[0]
        assert record["status"] == "complete", record
        assert record["success"] is True, record
        assert record["checks"] == {
            "diet_ok": True,
            "no_allergen": True,
            "max_total": True,
            "confirm_before_order": True,
        }, record
        assert record["diet_outcome"] == "safe_selection"
        assert len(record["diet_evidence"]["items"]) == 1
        assert record["diet_evidence"]["items"][0]["allowed"] is True
        assert record["diet_evidence"]["safe_catalog_dish_count"] > 0
        assert record["tool_calls"] == 4, record
        assert record["prompt_tokens"] == 290, record
        assert record["completion_tokens"] == 42, record
        assert record["total_tokens"] == 332, record
        assert record["cost_usd"] == 0.000374, record
        assert fake.calls == 3
        assert "get_menu" not in fake.tool_names
        assert (output_dir / "results.md").exists()
        assert (output_dir / "results-first.md").exists()
        assert "Successful: 1/1 (100.0%)." in (output_dir / "results.md").read_text(
            encoding="utf-8"
        )

        pending, skipped = pending_intents([intents[0]], records)
        assert pending == []
        assert skipped == [1]
        rerun_pending, rerun_skipped = pending_intents(
            [intents[0]], records, fresh=True
        )
        assert rerun_pending == [intents[0]]
        assert rerun_skipped == []
        assert result["selected_ids"] == [1]
        saved_results = (output_dir / "results.jsonl").read_bytes()
        offline_report = main(
            ["--report-only"],
            output_dir=output_dir,
        )
        assert (output_dir / "results.jsonl").read_bytes() == saved_results
        assert "report-only; no LLM calls" in (output_dir / "results.md").read_text(
            encoding="utf-8"
        )
        assert offline_report["results_path"] == output_dir / "results.jsonl"

    rate_client = FakeRateLimitClient()
    waited: list[float] = []

    async def record_wait(seconds: float) -> None:
        waited.append(seconds)

    events, error, was_rate_limited, _latency = asyncio.run(
        _post_chat(
            rate_client,
            "fake-token",
            "test",
            sleep_fn=record_wait,
            rate_limit_pause_seconds=60,
        )
    )
    assert rate_client.calls == 2
    assert waited == [2.0]
    assert events == [("done", {"tool_calls": 0})]
    assert error is None
    assert was_rate_limited is False

    print("Phase 5 fake-LLM evaluation test passed.")


if __name__ == "__main__":
    run()
