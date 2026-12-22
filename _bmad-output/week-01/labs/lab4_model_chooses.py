# /// script
# requires-python = ">=3.10"
# dependencies = ["anthropic>=1"]
# ///
"""Lab 4: the same routing job where the MODEL picks the next step (contrast with compare.py).

uv run lab4_model_chooses.py --dry-run
uv run lab4_model_chooses.py "The site feels slow since lunch"    # billed
"""
import argparse, os

import anthropic

MODEL = os.environ.get("MODEL", "claude-sonnet-5-5")
STATUS = {"checkout": "degraded: 7% errors", "search": "ok", "billing": "ok", "ci-runner": "ok"}
QUEUES = ["platform", "cicd", "access", "incidents", "unsure"]


def tool(name, description, prop, values):
    return {"name": name, "description": description, "strict": True, "input_schema": {
        "type": "object", "properties": {prop: {"type": "string", "enum": values}},
        "required": [prop], "additionalProperties": False}}


TOOLS = [
    tool("get_service_status", "Current health of one service. Use when the question may be about an outage.",
         "service", list(STATUS)),
    tool("route", "Record the final queue. Call exactly once, when you are done.", "queue", QUEUES),
]


def main():
    p = argparse.ArgumentParser()
    p.add_argument("question", nargs="?", default="The site feels really slow for customers since lunch")
    p.add_argument("--dry-run", action="store_true")
    args = p.parse_args()
    if args.dry_run:
        print("Tools offered:", [t["name"] for t in TOOLS], "\nQuestion:", args.question)
        return
    client = anthropic.Anthropic(timeout=60.0)
    messages = [{"role": "user", "content": args.question}]
    for turn in range(1, 6):                      # hard cap: never loop without one
        r = client.messages.create(model=MODEL, max_tokens=4000, tools=TOOLS, messages=messages,
                                   system="Route an engineering help question. Doubtful cases are incidents.")
        calls = [b for b in r.content if b.type == "tool_use"]
        print(f"turn {turn}: stop={r.stop_reason} calls={[(c.name, c.input) for c in calls]}")
        if r.stop_reason != "tool_use":
            break
        messages.append({"role": "assistant", "content": r.content})
        results = []
        for c in calls:
            if c.name == "route":
                print("ROUTED TO", c.input["queue"])
                return
            results.append({"type": "tool_result", "tool_use_id": c.id,
                            "content": STATUS.get(c.input.get("service"), "unknown service")})
        messages.append({"role": "user", "content": results})
    print("No route recorded; send to on-call")


if __name__ == "__main__":
    main()
