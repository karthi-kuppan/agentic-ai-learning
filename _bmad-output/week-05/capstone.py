# /// script
# requires-python = ">=3.11"
# dependencies = ["mcp>=2.4,<3", "anthropic>=2.23"]
# ///
"""Capstone thin slice: redact, screen for incidents in code, agent loop, approval, log. No framework.

uv run capstone.py --dry-run "Production checkout is returning 500 errors"
uv run capstone.py "..."      # real, billed
"""
import argparse
import json
import os
import re
import time
from pathlib import Path
from types import SimpleNamespace as NS

import common

INCIDENT_WORDS = ["500 error", "outage", "is down", "production", "leaked", "data loss", "breach",
                  "other people's", "twice", "api key"]
SECRET = re.compile(r"(sk-[A-Za-z0-9_-]{8,}|AKIA[0-9A-Z]{16}|(?i:password|token)\s*[:=]\s*\S+|[\w.+-]+@[\w-]+\.[\w.]+)")


def redact(text: str) -> str:
    return SECRET.sub("[REDACTED]", text)


def _scripted(task, turn):
    nxt = common.scripted_call(task, turn)
    block = (NS(type="tool_use", id=f"t{turn}", name=nxt[0], input=nxt[1]) if nxt
             else NS(type="text", text=common.DRY_ANSWER))
    return NS(stop_reason="tool_use" if nxt else "end_turn", content=[block],
              usage=NS(input_tokens=0, output_tokens=0))


def run_agent(task, *, approve, max_steps=8, dry_run=False, system=common.SYSTEM):
    started = time.time()
    task = redact(task)
    flagged = any(w in task.lower() for w in INCIDENT_WORDS)
    steps, usage, turns = [], {"input_tokens": 0, "output_tokens": 0}, 0
    if not dry_run:
        import anthropic
        client = anthropic.Anthropic(timeout=60.0)
        tools = common.tool_specs()
    note = "\n[Automated screen: this may be an incident.]" if flagged else ""
    messages = [{"role": "user", "content": task + note}]
    status, answer = "max_steps", ""

    def use(name, args):
        if name in common.NEEDS_APPROVAL and not approve(name, args):
            out, err = common.DECLINED, True
        else:
            out, err = common.call_tool(name, args)
        out = out if len(out) <= 4000 else out[:4000] + " [truncated]"
        steps.append(common.step(name, args, out, err))
        return out, err

    try:
        for turns in range(1, max_steps + 1):
            if dry_run:
                reply = _scripted(task, turns - 1)
            else:
                extra = {}
                if not common.MODEL.startswith("claude-haiku"):
                    extra = {"betas": ["server-side-fallback-2026-07-01"], "fallbacks": "default"}
                reply = client.beta.messages.create(
                    model=common.MODEL, max_tokens=16000, system=system, tools=tools, messages=messages,
                    output_config={"effort": os.environ.get("EFFORT", "medium")}, **extra)
            usage["input_tokens"] += reply.usage.input_tokens
            usage["output_tokens"] += reply.usage.output_tokens
            answer = "".join(b.text for b in reply.content if b.type == "text")
            if reply.stop_reason != "tool_use":
                status = "completed" if reply.stop_reason == "end_turn" else reply.stop_reason
                break
            messages.append({"role": "assistant", "content": reply.content})
            results = []
            for b in (b for b in reply.content if b.type == "tool_use"):
                out, err = use(b.name, b.input)
                results.append({"type": "tool_result", "tool_use_id": b.id, "content": out, "is_error": err})
            messages.append({"role": "user", "content": results})
    except Exception as exc:  # fail to a human, never silently
        status, answer = "error", f"{type(exc).__name__}: {exc}"

    # Code guarantee: a flagged request always reaches a human as a proposed incidents ticket.
    if flagged and not any(s["tool"] == "create_ticket" and s["input"].get("queue") == "incidents" for s in steps):
        use("create_ticket", {"queue": "incidents", "summary": task[:200], "priority": "high"})
    if status != "completed":
        answer = f"I could not finish this ({status}). Please contact the on-call engineer."

    result = {"status": status, "answer": answer, "steps": steps, "usage": usage,
              "flagged_incident": flagged, "model": "dry-run" if dry_run else common.MODEL,
              "turns": turns, "seconds": round(time.time() - started, 2)}
    log = Path(os.environ.get("HELPDESK_LOG", Path(__file__).parent / "runs.jsonl"))
    with log.open("a") as f:
        f.write(json.dumps({"ts": int(started), "task": task, **result}) + "\n")
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("task")
    p.add_argument("--dry-run", action="store_true")
    a = p.parse_args()
    os.environ.setdefault("HELPDESK_ALLOW_WRITE", "1")
    ask = lambda n, i: input(f"APPROVE {n} {json.dumps(i)} ? [yes/N] ").strip().lower() == "yes"
    print(json.dumps(run_agent(a.task, approve=ask, dry_run=a.dry_run), indent=2))
