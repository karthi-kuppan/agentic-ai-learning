# /// script
# requires-python = ">=3.10"
# dependencies = ["anthropic>=1"]
# ///
"""Lab 1: one model call, printed with everything worth looking at.

uv run lab1_call.py --dry-run
uv run lab1_call.py "Where are the CPU dashboards?"     # billed
"""
import argparse, os, time

import anthropic

MODEL = os.environ.get("MODEL", "claude-sonnet-5-5")
SYSTEM = "You answer questions for an engineering help desk. Be brief. If you do not know, say so."


def main():
    p = argparse.ArgumentParser()
    p.add_argument("question", nargs="?", default="How do I request a new Kubernetes namespace?")
    p.add_argument("--dry-run", action="store_true")
    args = p.parse_args()
    request = dict(model=MODEL, max_tokens=2000, system=SYSTEM,
                   messages=[{"role": "user", "content": args.question}])
    if args.dry_run:
        print("Would send:", request)
        return
    client = anthropic.Anthropic(timeout=60.0)
    start = time.perf_counter()
    r = client.messages.create(**request)
    seconds = time.perf_counter() - start
    print("stop_reason:", r.stop_reason)          # check this before trusting the content
    print("block types:", [b.type for b in r.content])
    print("answer:", "".join(b.text for b in r.content if b.type == "text"))
    print(f"input={r.usage.input_tokens} output={r.usage.output_tokens} seconds={seconds:.2f}")


if __name__ == "__main__":
    main()
