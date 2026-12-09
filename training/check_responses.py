"""Collect outputs for a human review through a running Loki backend."""
import argparse
import json
from pathlib import Path
from time import monotonic
from urllib.request import Request, urlopen


def cases():
    yield "explain", "chat", {
        "mode": "general",
        "question": "Why does len(set([1, 1, 2])) return 2 in Python? Explain in plain English and give one different example.",
    }
    yield "conversation", "chat", {
        "mode": "general",
        "history": [
            {"role": "user", "content": "I have 30 minutes before a lecture. I want to review binary search and leave five minutes to walk to class."},
            {"role": "assistant", "content": "Spend 25 minutes reviewing binary search, then walk to class for five minutes."},
        ],
        "question": "Actually I only have 15 minutes total. How should I split it now?",
    }
    yield "build", "work/generate", {
        "brief": "Build a tiny counter. Show 0 initially, a button labeled Add one that increments the visible count, and a Reset button that returns it to 0. Make both buttons keyboard accessible.",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="New directory for responses and generated HTML")
    parser.add_argument("--url", default="http://127.0.0.1:8000")
    parser.add_argument("--provider", choices=["ollama", "gemini"], default="ollama")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    for name, route, payload in cases():
        request = Request(f"{args.url.rstrip('/')}/api/{route}", json.dumps({
            **payload, "provider": args.provider,
        }).encode(), {"Content-Type": "application/json"})
        started = monotonic()
        with urlopen(request, timeout=240) as response:
            result = json.load(response)
        (args.output / f"{name}.json").write_text(json.dumps(result, indent=2))
        if name == "build":
            (args.output / "index.html").write_text(result["html"])
        print(name, f"{monotonic() - started:.1f}s", flush=True)


if __name__ == "__main__":
    main()
