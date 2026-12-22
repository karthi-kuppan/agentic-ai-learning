# /// script
# requires-python = ">=3.11"
# dependencies = ["mcp>=2.4,<3"]
# ///
"""Contract tests for server.py through the MCP protocol, in memory. No model calls.

uv run test_server.py   (--dry-run is accepted; this script never calls a model)
"""
import asyncio
import json
import os
import tempfile

from mcp import Client

import server

GOOD = {"queue": "access", "summary": "Needs read access to the analytics database", "priority": "low"}


async def main() -> int:
    failures = 0

    def check(name, ok):
        nonlocal failures
        failures += not ok
        print(("PASS " if ok else "FAIL ") + name)

    with tempfile.TemporaryDirectory() as tmp:
        os.environ.update(HELPDESK_TICKETS=f"{tmp}/t.jsonl", HELPDESK_GROUPS="all-eng", HELPDESK_ALLOW_WRITE="0")
        async with Client(server.mcp) as c:
            tools = {t.name: t for t in (await c.list_tools()).tools}
            check("three tools listed", set(tools) == {"search_runbooks", "get_service_status", "create_ticket"})
            check("only create_ticket is not read-only",
                  [n for n, t in tools.items() if not t.annotations.read_only_hint] == ["create_ticket"])

            async def call(name, args):
                r = await c.call_tool(name, args)
                return r.is_error, "".join(b.text for b in r.content if b.type == "text")

            for label, name, args in [
                ("unknown service rejected", "get_service_status", {"service": "payroll"}),
                ("short query rejected", "search_runbooks", {"query": "a"}),
                ("missing argument rejected", "create_ticket", {"queue": "access"}),
                ("write refused when read-only", "create_ticket", GOOD),
            ]:
                err, text = await call(name, args)
                check(f"{label}: {text[:90]!r}", err)

            os.environ["HELPDESK_ALLOW_WRITE"] = "1"
            err, text = await call("create_ticket", {**GOOD, "queue": "unsure"})
            check("unknown queue rejected", err)
            err, text = await call("create_ticket", {**GOOD, "summary": "   "})
            check("empty summary rejected with a useful message", err and "1 to 200" in text)
            err, text = await call("create_ticket", {**GOOD, "summary": "x" * 201})
            check("201 character summary rejected", err and "got 201" in text)
            _, first = await call("create_ticket", GOOD)
            _, second = await call("create_ticket", GOOD)
            check("retry does not duplicate", json.loads(second)["duplicate"]
                  and json.loads(first)["id"] == json.loads(second)["id"])
            _, text = await call("search_runbooks", {"query": "leaked credential break-glass production password"})
            ids = {h["id"] for h in json.loads(text)["results"]}
            check(f"all-eng cannot see restricted runbooks (got {sorted(ids)})",
                  not ids & {"breakglass", "secret-leak", "rb-leaked-key"})

    print(f"\n{failures} failure(s)")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
