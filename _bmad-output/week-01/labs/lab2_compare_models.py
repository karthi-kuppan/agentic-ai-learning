# /// script
# requires-python = ">=3.10"
# dependencies = ["anthropic>=1"]
# ///
"""Lab 2: one prompt on a small and a large model: quality (you judge), latency, cost.

uv run lab2_compare_models.py --dry-run
uv run lab2_compare_models.py --runs 3      # billed: 2 models x 3 runs = 6 calls
"""
import argparse, statistics, time

import anthropic

# USD per million tokens (input, output). Re-check the pricing page before quoting figures.
MODELS = {"claude-haiku-5-5": (0.10, 0.50), "claude-opus-5-5": (4.00, 20.00)}
PROMPT = ("Production checkout is returning 500 errors for every customer. "
          "Which queue: platform, cicd, access, incidents or unsure? Give the queue, then one sentence why.")


def cost(model, input_tokens, output_tokens):
    price_in, price_out = MODELS[model]
    return (input_tokens * price_in + output_tokens * price_out) / 1e6


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--runs", type=int, default=3)
    p.add_argument("--dry-run", action="store_true")
    args = p.parse_args()
    if args.dry_run:
        for m in MODELS:
            print(f"{m}: {args.runs} calls; e.g. 100 in + 200 out would cost ${cost(m, 100, 200):.6f} per call")
        return
    client = anthropic.Anthropic(timeout=60.0)
    for model in MODELS:
        times, costs = [], []
        for i in range(args.runs):
            start = time.perf_counter()
            r = client.messages.create(model=model, max_tokens=2000, output_config={"effort": "low"},
                                       messages=[{"role": "user", "content": PROMPT}])
            times.append(time.perf_counter() - start)
            costs.append(cost(model, r.usage.input_tokens, r.usage.output_tokens))
            text = "".join(b.text for b in r.content if b.type == "text")
            print(f"[{model} run {i + 1}] stop={r.stop_reason} in={r.usage.input_tokens} "
                  f"out={r.usage.output_tokens}\n  {text}")
        print(f"== {model}: median {statistics.median(times):.2f}s, mean ${statistics.mean(costs):.6f}/call\n")


if __name__ == "__main__":
    main()
