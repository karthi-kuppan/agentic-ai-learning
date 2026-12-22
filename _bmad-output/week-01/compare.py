# /// script
# requires-python = ">=3.10"
# dependencies = ["anthropic>=1"]
# ///
"""Compare a single prompt with a fixed workflow for question routing, on two Claude models.

uv run compare.py --dry-run   # no API calls, checks the script and data
uv run compare.py             # real calls, billed
"""
import argparse, csv, json, sys, time
from datetime import datetime
from pathlib import Path

import anthropic

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE / "labs"))
from redact import redact  # ADR 001: redact secrets and emails before any model call
# USD per million tokens (input, output). Check current pricing before trusting cost figures.
MODELS = {"claude-haiku-5-5": (0.10, 0.50), "claude-opus-5-5": (4.00, 20.00)}

# "production" alone is not here: it also appears in routine requests (access, promotions to production).
# These phrases over-flag on purpose (ADR 001: doubt means incident); the false-alarm count shows the price.
KEYWORDS = ["500 error", "outage", "is down", "leaked", "data loss", "breach",
            "charged twice", "double charge", "other people's", "another customer's"]

QUEUE_GUIDE = """platform: clusters, infrastructure, resource limits, queues, dashboards.
cicd: builds, pipelines, deploy jobs to non-production environments.
access: permissions, accounts, sign-in.
unsure: none of the above fits, or the question is too vague to route."""

INCIDENT_RULE = """An incident is anything that may be harming customers, production, security or data now.
If in doubt, treat it as an incident."""

SINGLE = f"Route an engineering help question to one queue.\n{INCIDENT_RULE}\nincidents: any incident.\n{QUEUE_GUIDE}"
IS_INCIDENT = f"Decide whether an engineering help question is an incident.\n{INCIDENT_RULE}"
CLASSIFY = f"Route an engineering help question, already screened for incidents, to one queue.\n{QUEUE_GUIDE}"


def ask(client, model, system, question, key, choices, usage):
    """One structured call. Returns the chosen value, or None if it failed (goes to on-call)."""
    if client is None:  # dry run
        return "unsure" if key == "queue" else "no"
    params = dict(
        model=model,
        max_tokens=4000,
        system=system,
        messages=[{"role": "user", "content": question}],
        output_config={
            "effort": "low",
            "format": {"type": "json_schema", "schema": {
                "type": "object",
                "properties": {key: {"type": "string", "enum": choices}},
                "required": [key],
                "additionalProperties": False,
            }},
        },
    )
    try:
        if model == "claude-opus-5-5":  # server-side fallback if a request is refused
            r = client.beta.messages.create(
                betas=["server-side-fallback-2026-07-01"], fallbacks="default", **params)
        else:
            r = client.messages.create(**params)
    except (anthropic.APIConnectionError, anthropic.RateLimitError, anthropic.InternalServerError) as e:
        print(f"  call failed ({type(e).__name__}); sending to on-call")
        usage["errors"] += 1
        return None
    price_in, price_out = MODELS.get(r.model, MODELS[model])
    usage["cost"] += (r.usage.input_tokens * price_in + r.usage.output_tokens * price_out) / 1e6
    if r.model != model:
        print(f"  answered by fallback model {r.model}; cost is approximate")
    if r.stop_reason != "end_turn":
        print(f"  no answer (stop_reason={r.stop_reason}); sending to on-call")
        usage["errors"] += 1
        return None
    return json.loads(next(b.text for b in r.content if b.type == "text"))[key]


def single_prompt(client, model, q, usage):
    q = redact(q)
    queues = ["incidents", "platform", "cicd", "access", "unsure"]
    return ask(client, model, SINGLE, q, "queue", queues, usage) or "unsure"


def workflow(client, model, q, usage):
    q = redact(q)
    if any(word in q.lower() for word in KEYWORDS):
        return "incidents"
    flag = ask(client, model, IS_INCIDENT, q, "incident", ["yes", "no"], usage)
    if flag == "yes":
        return "incidents"
    if flag is None:  # could not screen: a person must look
        return "unsure"
    return ask(client, model, CLASSIFY, q, "queue", ["platform", "cicd", "access", "unsure"], usage) or "unsure"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true", help="no API calls")
    args = parser.parse_args()
    client = None if args.dry_run else anthropic.Anthropic(timeout=10.0, max_retries=0)

    with open(HERE / "questions.csv", newline="") as f:
        questions = list(csv.DictReader(f))
    incidents = sum(q["expected"] == "incidents" for q in questions)
    others = len(questions) - incidents

    rows, summary = [], []
    for model in MODELS:
        for name, route in (("single", single_prompt), ("workflow", workflow)):
            print(f"Running {name} on {model}...")
            usage = {"cost": 0.0, "errors": 0}
            results = []
            for q in questions:
                start = time.perf_counter()
                got = route(client, model, q["question"], usage)
                seconds = time.perf_counter() - start
                results.append((q["expected"], got, seconds))
                rows.append([model, name, q["id"], q["expected"], got, f"{seconds:.2f}"])
            correct = sum(e == g for e, g, _ in results)
            missed = sum(e == "incidents" and g != "incidents" for e, g, _ in results)
            false_alarms = sum(e != "incidents" and g == "incidents" for e, g, _ in results)
            times = sorted(t for _, _, t in results)
            summary.append(
                f"| {model} | {name} | {correct}/{len(questions)} | {missed}/{incidents} | "
                f"{false_alarms}/{others} | {times[len(times) // 2]:.2f} | {times[-1]:.2f} | "
                f"{usage['cost'] / len(questions):.6f} | {usage['errors']} |")

    print("\n| Model | Approach | Correct | Missed incidents | False alarms | Median s | Slowest s | USD/question | Errors |")
    print("|---|---|---|---|---|---|---|---|---|")
    print("\n".join(summary))

    if not args.dry_run:
        out = HERE / f"run-{datetime.now():%Y%m%d-%H%M%S}.csv"
        with open(out, "w", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(["model", "approach", "id", "expected", "got", "seconds"])
            writer.writerows(rows)
        print(f"\nPer-question results: {out}")


if __name__ == "__main__":
    main()
