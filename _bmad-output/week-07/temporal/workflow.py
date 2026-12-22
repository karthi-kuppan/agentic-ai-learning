# /// script
# requires-python = ">=3.10"
# dependencies = ["temporalio>=1.20", "anthropic>=1"]
# ///
"""Optional deep dive: the same run as a Temporal workflow.

  temporal server start-dev                         (terminal 1, needs the Temporal CLI)
  uv run temporal/workflow.py worker --dry-run      (terminal 2, from week-07/)
  uv run temporal/workflow.py start "Checkout is returning errors, open a ticket"
  uv run temporal/workflow.py approve WORKFLOW_ID

  uv run temporal/workflow.py selftest              (in-process test server, downloaded on first use)
"""
import asyncio
import json
import os
import sys
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from pathlib import Path

from temporalio import activity, workflow
from temporalio.client import Client
from temporalio.common import RetryPolicy
from temporalio.worker import Worker

with workflow.unsafe.imports_passed_through():
    # the sandbox re-imports this file and blocks filesystem calls such as Path.resolve()
    ROOT = Path(__file__).parent.parent
    sys.path.insert(0, str(ROOT))
    import helpdesk

QUEUE = "helpdesk"
DRY = {"on": False}


@activity.defn
def model_step(model: str, messages: list) -> dict:
    client = None if DRY["on"] else helpdesk.make_client()
    return helpdesk.call_model(client, model=model, messages=messages)


@activity.defn
def tool_step(name: str, args: dict, key: str) -> dict:
    state = Path(os.environ.get("STATE_DIR", ROOT / "state"))
    state.mkdir(parents=True, exist_ok=True)
    try:
        out = helpdesk.run_tool(name, args, idempotency_key=key, db_path=state / "tickets.db")
        return {"content": json.dumps(out), "is_error": False}
    except ValueError as e:  # bad input: tell the model; anything else is retried by Temporal
        return {"content": str(e), "is_error": True}


@workflow.defn
class HelpdeskRun:
    def __init__(self) -> None:
        self.decisions: dict[str, bool] = {}
        self.waiting: str | None = None

    @workflow.signal
    def decide(self, tool_use_id: str, approved: bool) -> None:
        self.decisions[tool_use_id] = approved

    @workflow.query
    def pending(self) -> str | None:
        return self.waiting

    @workflow.run
    async def run(self, task: str, model: str) -> str:
        messages = [{"role": "user", "content": task}]
        retry = RetryPolicy(maximum_attempts=3)
        for _ in range(8):
            r = await workflow.execute_activity(model_step, args=[model, messages],
                                                start_to_close_timeout=timedelta(minutes=3), retry_policy=retry)
            messages.append({"role": "assistant", "content": r["content"]})
            if r["stop_reason"] == "end_turn":
                return helpdesk.text_of(r)
            if r["stop_reason"] != "tool_use":
                return f"stopped: {r['stop_reason']}"
            results = []
            for b in (b for b in r["content"] if b["type"] == "tool_use"):
                approved = True
                if b["name"] in helpdesk.NEEDS_APPROVAL:
                    self.waiting = b["id"]
                    try:
                        await workflow.wait_condition(lambda: b["id"] in self.decisions,
                                                      timeout=timedelta(hours=24))
                        approved = self.decisions[b["id"]]
                    except asyncio.TimeoutError:
                        approved = False
                    self.waiting = None
                if approved:
                    out = await workflow.execute_activity(
                        tool_step, args=[b["name"], b["input"], f"{workflow.info().workflow_id}:{b['id']}"],
                        start_to_close_timeout=timedelta(seconds=30), retry_policy=retry)
                else:
                    out = {"content": "A person did not approve this action.", "is_error": True}
                results.append({"type": "tool_result", "tool_use_id": b["id"], **out})
            messages.append({"role": "user", "content": results})
        return "step limit reached"


def make_worker(client, pool):
    return Worker(client, task_queue=QUEUE, workflows=[HelpdeskRun], activities=[model_step, tool_step],
                  activity_executor=pool)


async def main():
    argv = [a for a in sys.argv[1:] if a != "--dry-run"]
    DRY["on"] = "--dry-run" in sys.argv
    command = argv[0] if argv else "selftest"
    with ThreadPoolExecutor(8) as pool:
        if command == "selftest":
            from temporalio.testing import WorkflowEnvironment
            DRY["on"] = True
            async with await WorkflowEnvironment.start_local() as env, make_worker(env.client, pool):
                h = await env.client.start_workflow(
                    HelpdeskRun.run, args=["Checkout errors, open a ticket", helpdesk.DEFAULT_MODEL],
                    id="selftest", task_queue=QUEUE)
                for _ in range(100):
                    tid = await h.query(HelpdeskRun.pending)
                    if tid:
                        await h.signal(HelpdeskRun.decide, args=[tid, True])
                        break
                    await asyncio.sleep(0.1)
                print("result:", await asyncio.wait_for(h.result(), 30))
            return
        client = await Client.connect("localhost:7233")
        if command == "worker":
            async with make_worker(client, pool):
                print("worker running; Ctrl-C to stop")
                await asyncio.Event().wait()
        elif command == "start":
            h = await client.start_workflow(HelpdeskRun.run, args=[argv[1], helpdesk.DEFAULT_MODEL],
                                            id=f"helpdesk-{uuid.uuid4().hex[:8]}", task_queue=QUEUE)
            print("workflow id:", h.id)
        elif command in ("approve", "deny"):
            h = client.get_workflow_handle(argv[1])
            tid = await h.query(HelpdeskRun.pending)
            if not tid:
                sys.exit("nothing is waiting")
            await h.signal(HelpdeskRun.decide, args=[tid, command == "approve"])
            print(command, tid)


if __name__ == "__main__":
    asyncio.run(main())
