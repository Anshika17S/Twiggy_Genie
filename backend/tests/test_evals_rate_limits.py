"""Fake-provider coverage for eval-runner retry deadlines and daily limits."""

import faulthandler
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
os.environ["LLM_MAX_RETRIES"] = "2"
os.environ["LLM_TIMEOUT_SECONDS"] = "30"
os.environ["LLM_MAX_RETRY_WAIT_SECONDS"] = "20"
sys.path.insert(0, str(ROOT))

import httpx2
from openai import RateLimitError

from evals.run_evals import (
    DAILY_LIMIT_RETRY_AFTER_SECONDS,
    _chat_request_timeout_seconds,
    load_result_records,
    main,
)


class FakeRateLimitLLM:
    def __init__(self, retry_after: int) -> None:
        self.retry_after = retry_after
        self.calls = 0
        self.chat = SimpleNamespace(
            completions=SimpleNamespace(create=self._create)
        )

    async def _create(self, **_kwargs):
        self.calls += 1
        request = httpx2.Request("POST", "https://fake.invalid/v1/chat/completions")
        response = httpx2.Response(
            429,
            headers={"Retry-After": str(self.retry_after)},
            request=request,
        )
        raise RateLimitError(
            "fake provider rate limit",
            response=response,
            body=None,
        )


def run() -> None:
    assert _chat_request_timeout_seconds(
        {"timeout_seconds": 30, "max_retries": 2}
    ) > (30 * 3 + 2 * DAILY_LIMIT_RETRY_AFTER_SECONDS)

    regular_limit = FakeRateLimitLLM(3)
    daily_limit = FakeRateLimitLLM(86400)
    factory_calls = 0

    def llm_factory(_config):
        nonlocal factory_calls
        factory_calls += 1
        if factory_calls == 1:
            return regular_limit
        if factory_calls == 2:
            return daily_limit
        raise AssertionError("The runner should stop after the daily-limit response.")

    slept: list[float] = []

    async def record_sleep(seconds: float) -> None:
        slept.append(seconds)

    with tempfile.TemporaryDirectory(prefix="twiggy_eval_rate_limits_") as folder:
        output = Path(folder)
        main(
            [
                "--ids",
                "16",
                "23",
                "30",
                "--pause-seconds",
                "0",
                "--rate-limit-pause-seconds",
                "0",
            ],
            llm_client_factory=llm_factory,
            output_dir=output,
            sleep_fn=record_sleep,
        )
        records = load_result_records(output / "results.jsonl")
        assert [record["intent_id"] for record in records] == [16, 23], records

        exhausted = records[0]
        assert exhausted["status"] == "rate_limited", exhausted
        assert exhausted["rate_limit_error"], exhausted
        assert exhausted["retry_after_seconds"] == [3.0, 3.0, 3.0], exhausted
        assert exhausted["genie_retry_wait_seconds"] == [3.0, 3.0], exhausted
        assert exhausted["stop_run"] is False
        assert regular_limit.calls == 3

        daily = records[1]
        assert daily["status"] == "rate_limited", daily
        assert daily["retry_after_seconds"] == [86400.0], daily
        assert daily["genie_retry_wait_seconds"] == [], daily
        assert daily["stop_run"] is True
        assert daily_limit.calls == 1
        assert factory_calls == 2
        assert slept == [3.0, 3.0, 3.0], slept
        report = (output / "results.md").read_text(encoding="utf-8")
        assert "Retry-After headers: [3.0, 3.0, 3.0]" in report
        assert "Genie retry waits: [3.0, 3.0] seconds" in report
        assert "Retry-After headers: [86400.0]" in report
        assert "stopping this evaluation run" in report

    print("Eval retry deadline and daily-limit fake-provider test passed.")


if __name__ == "__main__":
    run()
