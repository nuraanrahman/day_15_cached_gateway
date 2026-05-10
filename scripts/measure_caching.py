"""
Proof script: calls /v1/chat-cached 10 times with the same prompt_name
and different user messages. Prints a table showing cache hit rate.

Usage:
  python scripts/measure_caching.py [--provider anthropic|openai] [--prompt coding_assistant|legal_reviewer]

Requires the server to be running: uvicorn app.main:app --reload
"""
import argparse
import sys
import time

import requests

BASE_URL = "http://localhost:8000"
ENDPOINT = f"{BASE_URL}/v1/chat-cached"

USER_MESSAGES = [
    "What is a closure in Python?",
    "Explain list comprehensions with an example.",
    "What is the difference between deepcopy and copy?",
    "How does the GIL work in CPython?",
    "What are decorators and how do I write one?",
    "Explain async/await in Python.",
    "What is a generator and how is yield different from return?",
    "When should I use dataclasses vs TypedDict?",
    "What is duck typing?",
    "Explain the difference between __str__ and __repr__.",
]


def check_server():
    try:
        r = requests.get(f"{BASE_URL}/health", timeout=3)
        r.raise_for_status()
    except Exception as e:
        print(f"ERROR: Server not reachable at {BASE_URL} — {e}")
        print("Start it with:  uvicorn app.main:app --reload")
        sys.exit(1)


def run(provider: str, prompt_name: str):
    check_server()

    print(f"\nProvider: {provider}  |  Prompt: {prompt_name}")
    print(f"{'Req':>4}  {'Cached':>8}  {'Total':>7}  {'Hit Rate':>9}  {'Latency':>8}  Reply (truncated)")
    print("-" * 80)

    for i, msg in enumerate(USER_MESSAGES, start=1):
        payload = {
            "provider": provider,
            "prompt_name": prompt_name,
            "user_message": msg,
        }
        t0 = time.perf_counter()
        try:
            r = requests.post(ENDPOINT, json=payload, timeout=30)
            r.raise_for_status()
        except requests.HTTPError as e:
            print(f"  {i:>2}  HTTP error {r.status_code}: {r.text[:120]}")
            continue
        except Exception as e:
            print(f"  {i:>2}  Request failed: {e}")
            continue

        elapsed_ms = round((time.perf_counter() - t0) * 1000)
        data = r.json()

        cached    = data["cached_tokens"]
        total     = data["total_tokens"]
        hit_rate  = data["cache_hit_rate"]
        reply     = data["reply"][:50].replace("\n", " ")

        hit_pct = f"{hit_rate * 100:.1f}%"
        note = " <-- cache WRITE" if i == 1 else (f" <-- {hit_pct} cached" if cached > 0 else "")

        print(
            f"  {i:>2}  {cached:>8}  {total:>7}  {hit_pct:>9}  {elapsed_ms:>6}ms  {reply}…{note}"
        )

    print()
    print("Expected: request 1 = 0% (cache write), requests 2-10 = 80-90% cached.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--provider", default="anthropic", choices=["anthropic", "openai"])
    parser.add_argument("--prompt",   default="coding_assistant",
                        choices=["coding_assistant", "legal_reviewer"])
    args = parser.parse_args()
    run(provider=args.provider, prompt_name=args.prompt)
