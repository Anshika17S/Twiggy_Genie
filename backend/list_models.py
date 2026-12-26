"""List available models from the configured OpenAI-compatible LLM provider.

Reads LLM_API_KEY and LLM_BASE_URL from backend/.env (or environment).
NEVER prints or logs the API key.

Usage (from repo root):
  backend\\.venv\\Scripts\\python.exe backend\\list_models.py
  backend\\.venv\\Scripts\\python.exe backend\\list_models.py --probe <model-id>
"""

import argparse
import os
from pathlib import Path
import sys

from dotenv import load_dotenv
from openai import APIConnectionError, APIStatusError, AuthenticationError, OpenAI

ENV_PATH = Path(__file__).resolve().parent / ".env"


def _make_client(api_key: str, base_url: str, timeout: float = 20.0) -> OpenAI:
    kwargs: dict = {"api_key": api_key, "timeout": timeout}
    if base_url:
        kwargs["base_url"] = base_url
    return OpenAI(**kwargs)


def list_models(
    *,
    client_factory=_make_client,
    api_key: str | None = None,
    base_url: str | None = None,
    probe_model: str | None = None,
) -> int:
    load_dotenv(dotenv_path=ENV_PATH)
    key = (os.getenv("LLM_API_KEY", "") if api_key is None else api_key).strip()
    url = (os.getenv("LLM_BASE_URL", "") if base_url is None else base_url).strip()

    if not key:
        print("Error: LLM_API_KEY is not set in backend/.env or environment.", file=sys.stderr)
        return 1

    print(f"Endpoint: {url or '(default OpenAI endpoint)'}")
    print("API key: [configured, hidden]")

    try:
        client = client_factory(key, url)
        resp = client.models.list()
    except AuthenticationError:
        print("Error: Authentication failed. Check LLM_API_KEY in backend/.env.", file=sys.stderr)
        return 1
    except APIStatusError as exc:
        print(f"Error: Provider returned HTTP {exc.status_code}.", file=sys.stderr)
        return 1
    except APIConnectionError:
        print("Error: Could not reach LLM_BASE_URL.", file=sys.stderr)
        return 1
    except Exception as exc:
        print(f"Error: Failed to list models ({type(exc).__name__}).", file=sys.stderr)
        return 1

    models = sorted(getattr(resp, "data", []) or [], key=lambda m: getattr(m, "id", ""))
    if not models:
        print("No models returned by provider.")
        return 0

    print(f"\nAvailable models ({len(models)}):")
    for m in models:
        mid = getattr(m, "id", "")
        owner = getattr(m, "owned_by", "")
        if owner:
            print(f"  - {mid}  (owned_by={owner})")
        else:
            print(f"  - {mid}")

    if probe_model:
        print(f"\nProbing tool-calling support for '{probe_model}'...")
        try:
            probe = client.chat.completions.create(
                model=probe_model,
                messages=[
                    {
                        "role": "user",
                        "content": "Call the ping tool with word='hello'.",
                    }
                ],
                tools=[
                    {
                        "type": "function",
                        "function": {
                            "name": "ping",
                            "description": "Echo a single test word.",
                            "parameters": {
                                "type": "object",
                                "properties": {"word": {"type": "string"}},
                                "required": ["word"],
                            },
                        },
                    }
                ],
                tool_choice="auto",
                max_tokens=128,
            )
            msg = probe.choices[0].message if probe.choices else None
            tool_calls = getattr(msg, "tool_calls", None) or []
            if tool_calls:
                print(f"PASS: '{probe_model}' returned tool call '{tool_calls[0].function.name}'.")
            else:
                print(f"WARN: '{probe_model}' responded without calling the tool.")
        except AuthenticationError:
            print("Error: Authentication failed during probe.", file=sys.stderr)
            return 1
        except APIStatusError as exc:
            print(f"FAIL: Provider returned HTTP {exc.status_code} during probe.", file=sys.stderr)
            return 1
        except Exception as exc:
            print(f"FAIL: Probe error ({type(exc).__name__}).", file=sys.stderr)
            return 1

    return 0


def main() -> None:
    parser = argparse.ArgumentParser(
        description="List models from LLM_BASE_URL using LLM_API_KEY without printing the key."
    )
    parser.add_argument(
        "--probe",
        default=None,
        help="Optional model ID to probe with a tiny synthetic tool call.",
    )
    args = parser.parse_args()
    raise SystemExit(list_models(probe_model=args.probe))


if __name__ == "__main__":
    main()
