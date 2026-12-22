# /// script
# requires-python = ">=3.10"
# dependencies = ["anthropic>=1", "opentelemetry-sdk>=1.25", "opentelemetry-exporter-otlp-proto-http>=1.25"]
# ///
"""A help desk agent run that survives restarts.

  uv run durable.py start "Checkout is returning errors, open a ticket" --dry-run
  uv run durable.py resume RUN_ID --dry-run
  uv run durable.py approve RUN_ID           (or: deny RUN_ID)
  uv run durable.py show RUN_ID | list
  uv run durable.py release r2-bad | release r1 | disable | enable

State lives in $STATE_DIR (default ./state): runs.db is ours, tickets.db stands in for the ticket system.
"""
import argparse
import json
import os
import sqlite3
import sys
import time
import uuid
from pathlib import Path

import helpdesk
import tracing

HERE = Path(__file__).parent
STATE = Path(os.environ.get("STATE_DIR", HERE / "state"))
RELEASES = HERE / "releases.json"
LEASE_SECONDS = 300  # must exceed the slowest step: 3 attempts x 60 s timeout, plus backoff
MAX_STEPS = 8
MAX_RUN_USD = float(os.environ.get("MAX_RUN_USD", "0.10"))


def connect():
    STATE.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(STATE / "runs.db", timeout=10, isolation_level=None)  # autocommit
    db.row_factory = sqlite3.Row
    db.executescript("""
      PRAGMA journal_mode=WAL;
      CREATE TABLE IF NOT EXISTS runs(id TEXT PRIMARY KEY, release TEXT, model TEXT, dry INTEGER,
        status TEXT, messages TEXT, steps INTEGER, cost REAL, answer TEXT, lease_until REAL,
        created REAL, updated REAL);
      CREATE TABLE IF NOT EXISTS tool_results(run_id TEXT, tool_use_id TEXT, content TEXT, is_error INTEGER,
        PRIMARY KEY(run_id, tool_use_id));
      CREATE TABLE IF NOT EXISTS approvals(run_id TEXT, tool_use_id TEXT, decision TEXT,
        PRIMARY KEY(run_id, tool_use_id));
      CREATE TABLE IF NOT EXISTS flags(name TEXT PRIMARY KEY, value TEXT);
    """)
    return db


def releases():
    return json.loads(RELEASES.read_text())


def save(db, run_id, **fields):
    fields["updated"] = time.time()
    if "messages" in fields:
        fields["messages"] = json.dumps(fields["messages"])
    cols = ", ".join(f"{k} = ?" for k in fields)
    db.execute(f"UPDATE runs SET {cols} WHERE id = ?", (*fields.values(), run_id))


def disabled(db):
    row = db.execute("SELECT value FROM flags WHERE name = 'disabled'").fetchone()
    return bool(row and row["value"] == "1")


def claim(db, run_id):
    """Only one worker may advance a run at a time."""
    now = time.time()
    cur = db.execute("UPDATE runs SET lease_until = ? WHERE id = ? AND (lease_until IS NULL OR lease_until < ?)",
                     (now + LEASE_SECONDS, run_id, now))
    return cur.rowcount == 1


def crash(point):
    if os.environ.get("CRASH_AT") == point:
        print(f"simulated crash at {point}", file=sys.stderr)
        os._exit(137)


def advance(db, run_id):
    """Drive one run until it finishes, pauses for approval or hits a limit. Safe to call again."""
    if not claim(db, run_id):
        print("another worker holds this run; try again after its lease expires")
        return
    run = db.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone()
    release = releases()["releases"][run["release"]]  # pinned at start, not "current"
    system = f"{helpdesk.SYSTEM}\n{release['prompt_suffix']}".strip()
    client = None if run["dry"] else helpdesk.make_client()
    messages, steps, cost = json.loads(run["messages"]), run["steps"], run["cost"]

    def stop(status, **extra):
        save(db, run_id, status=status, lease_until=None, **extra)
        tracing.log_event("run_status", run_id=run_id, status=status, steps=steps, cost_usd=round(cost, 6))
        print(f"run {run_id}: {status}")

    with tracing.span("invoke_agent helpdesk", {"gen_ai.operation.name": "invoke_agent",
                                                "gen_ai.agent.name": "helpdesk", "helpdesk.run_id": run_id,
                                                "helpdesk.release": run["release"]}):
        while run["status"] not in ("done", "failed"):
            if disabled(db):
                return stop("paused_disabled")
            last = messages[-1]
            pending = [b for b in last["content"] if b["type"] == "tool_use"] if last["role"] == "assistant" else []
            if not pending:
                if steps >= MAX_STEPS:
                    return stop("failed", answer="step limit reached")
                if cost >= MAX_RUN_USD:
                    return stop("failed", answer="budget limit reached")
                with tracing.span(f"chat {run['model']}", {"gen_ai.operation.name": "chat",
                                  "gen_ai.provider.name": "anthropic", "gen_ai.request.model": run["model"]}) as sp:
                    r = helpdesk.call_model(client, model=run["model"], messages=messages, system=system,
                                            effort=release["effort"])
                    sp.set_attribute("gen_ai.response.model", r["model"])
                    u = r["usage"]  # the convention's input_tokens includes cached tokens; the API's does not
                    sp.set_attribute("gen_ai.usage.input_tokens", u["input_tokens"]
                                     + u["cache_read_input_tokens"] + u["cache_creation_input_tokens"])
                    sp.set_attribute("gen_ai.usage.cache_read.input_tokens", u["cache_read_input_tokens"])
                    sp.set_attribute("gen_ai.usage.cache_write.input_tokens", u["cache_creation_input_tokens"])
                    sp.set_attribute("gen_ai.usage.output_tokens", r["usage"]["output_tokens"])
                cost += helpdesk.cost_usd(r["model"] if r["model"] in helpdesk.PRICES else run["model"], r["usage"])
                crash("after_model")  # nothing saved yet: resume repeats the call and pays twice
                if r["stop_reason"] not in ("tool_use", "end_turn"):
                    return stop("failed", answer=f"model stopped: {r['stop_reason']}", cost=cost)
                messages.append({"role": "assistant", "content": r["content"]})
                steps += 1
                save(db, run_id, messages=messages, steps=steps, cost=cost, lease_until=time.time() + LEASE_SECONDS)
                crash("after_save")
                if r["stop_reason"] == "end_turn":
                    return stop("done", answer=helpdesk.text_of(r))
                continue

            results = []
            for block in pending:
                tid, name, args = block["id"], block["name"], block["input"]
                saved = db.execute("SELECT * FROM tool_results WHERE run_id = ? AND tool_use_id = ?",
                                   (run_id, tid)).fetchone()
                if saved:
                    content, is_error = saved["content"], bool(saved["is_error"])
                else:
                    decision = None
                    if name in helpdesk.NEEDS_APPROVAL:
                        row = db.execute("SELECT decision FROM approvals WHERE run_id = ? AND tool_use_id = ?",
                                         (run_id, tid)).fetchone()
                        if row is None:
                            print(f"approval needed: {name} {json.dumps(args)}")
                            return stop("waiting_approval")
                        decision = row["decision"]
                    with tracing.span(f"execute_tool {name}", {"gen_ai.operation.name": "execute_tool",
                                      "gen_ai.tool.name": name, "gen_ai.tool.call.id": tid}) as sp:
                        if decision == "deny":
                            content, is_error = "A person denied this action. Do not retry it.", True
                        else:
                            try:
                                out = helpdesk.run_tool(name, args, idempotency_key=f"{run_id}:{tid}",
                                                        db_path=STATE / "tickets.db")
                                content, is_error = json.dumps(out), False
                            except Exception as e:  # the model sees the error and can react
                                content, is_error = f"{type(e).__name__}: {e}", True
                        sp.set_attribute("helpdesk.tool.is_error", is_error)
                    crash("after_effect")  # effect done, not yet recorded: idempotency key must save us
                    db.execute("INSERT OR IGNORE INTO tool_results VALUES (?,?,?,?)",
                               (run_id, tid, content, int(is_error)))
                results.append({"type": "tool_result", "tool_use_id": tid, "content": content, "is_error": is_error})
            messages.append({"role": "user", "content": results})
            save(db, run_id, messages=messages, lease_until=time.time() + LEASE_SECONDS)
    db.execute("UPDATE runs SET lease_until = NULL WHERE id = ?", (run_id,))


def main():
    p = argparse.ArgumentParser()
    p.add_argument("command", choices=["start", "resume", "approve", "deny", "show", "list",
                                       "release", "disable", "enable"])
    p.add_argument("arg", nargs="?")
    p.add_argument("--dry-run", action="store_true", help="scripted model, no API calls")
    a = p.parse_args()
    db = connect()
    if a.command in ("start", "resume", "approve", "deny", "show", "release") and not a.arg:
        p.error(f"{a.command} needs an argument")

    if a.command == "start":
        if disabled(db):
            sys.exit("agent is disabled; send this to the on-call engineer")
        data = releases()
        model = data["releases"][data["current"]]["model"] or helpdesk.DEFAULT_MODEL
        run_id, now = uuid.uuid4().hex[:8], time.time()
        db.execute("INSERT INTO runs VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                   (run_id, data["current"], model, int(a.dry_run), "running",
                    json.dumps([{"role": "user", "content": a.arg}]), 0, 0.0, None, None, now, now))
        print(f"run id: {run_id}", flush=True)
        advance(db, run_id)
    elif a.command in ("resume", "approve", "deny"):
        run = db.execute("SELECT * FROM runs WHERE id = ?", (a.arg,)).fetchone()
        if not run:
            sys.exit("no such run")
        if a.command != "resume":
            if run["status"] != "waiting_approval":
                sys.exit(f"run is {run['status']}, not waiting for approval")
            last = json.loads(run["messages"])[-1]["content"]
            tid = next(b["id"] for b in last if b["type"] == "tool_use" and b["name"] in helpdesk.NEEDS_APPROVAL
                       and not db.execute("SELECT 1 FROM approvals WHERE run_id=? AND tool_use_id=?",
                                          (a.arg, b["id"])).fetchone())
            db.execute("INSERT INTO approvals VALUES (?,?,?)", (a.arg, tid, a.command))
            tracing.log_event("approval", run_id=a.arg, tool_use_id=tid, decision=a.command)
        advance(db, a.arg)
    elif a.command == "show":
        run = db.execute("SELECT * FROM runs WHERE id = ?", (a.arg,)).fetchone()
        if not run:
            sys.exit("no such run")
        print(json.dumps({k: run[k] for k in ("id", "release", "model", "status", "steps", "cost", "answer")},
                         indent=2))
    elif a.command == "list":
        for r in db.execute("SELECT id, release, status, steps, cost FROM runs ORDER BY created"):
            print(r["id"], r["release"], r["status"], f"steps={r['steps']}", f"${r['cost']:.4f}")
    elif a.command == "release":
        data = releases()
        if a.arg not in data["releases"]:
            sys.exit(f"unknown release; known: {', '.join(data['releases'])}")
        previous, data["current"] = data["current"], a.arg
        RELEASES.write_text(json.dumps(data, indent=2) + "\n")
        tracing.log_event("release_changed", previous=previous, current=a.arg)
        print(f"{previous} -> {a.arg} (applies to new runs; in-flight runs keep their pinned release)")
    else:
        db.execute("INSERT OR REPLACE INTO flags VALUES ('disabled', ?)", ("1" if a.command == "disable" else "0",))
        print(a.command + "d")


if __name__ == "__main__":
    main()
