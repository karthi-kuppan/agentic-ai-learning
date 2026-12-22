# /// script
# requires-python = ">=3.11"
# dependencies = ["mcp>=2.4,<3", "google-adk>=2.17,<3", "anthropic>=2.23"]
# ///
"""Runtime B: Google Agent Development Kit, calling Claude. Approval is a before-tool callback.

uv run runtime_adk.py --dry-run [task]
"""
import argparse
import asyncio
import json
import os

from google.adk.agents import LlmAgent
from google.adk.agents.run_config import RunConfig
from google.adk.models import BaseLlm, LlmResponse
from google.adk.models.anthropic_llm import AnthropicLlm
from google.adk.runners import InMemoryRunner
from google.genai import types

import common


class Scripted(BaseLlm):
    task: str

    async def generate_content_async(self, llm_request, stream=False):
        done = sum(bool(p.function_response) for c in llm_request.contents for p in c.parts or [])
        nxt = common.scripted_call(self.task, done)
        part = (types.Part(function_call=types.FunctionCall(id=f"t{done}", name=nxt[0], args=nxt[1]))
                if nxt else types.Part(text=common.DRY_ANSWER))
        yield LlmResponse(content=types.Content(role="model", parts=[part]))


async def _run(task, approve, max_steps, dry_run):
    steps: list = []

    async def execute(name, args):
        text, err = await common.acall_tool(name, args)
        steps.append(common.step(name, args, text, err))
        return {"result": text, "is_error": err}

    async def search_runbooks(query: str) -> dict:
        """Search the engineering runbooks before answering how-to or troubleshooting questions."""
        return await execute("search_runbooks", {"query": query})

    async def get_service_status(service: str) -> dict:
        """Current status of a service: checkout, search, billing or ci-runner."""
        return await execute("get_service_status", {"service": service})

    async def create_ticket(queue: str, summary: str, priority: str) -> dict:
        """Create a ticket. queue: platform, cicd, access or incidents. priority: low, medium or high.
        summary: 1 to 200 characters. Needs human approval."""
        return await execute("create_ticket", {"queue": queue, "summary": summary, "priority": priority})

    def gate(tool, args, tool_context):
        if tool.name in common.NEEDS_APPROVAL and not approve(tool.name, args):
            steps.append(common.step(tool.name, args, common.DECLINED, True))
            return {"result": common.DECLINED, "is_error": True}  # returning a dict skips the tool
        return None

    llm = Scripted(model="scripted", task=task) if dry_run else AnthropicLlm(model=common.MODEL, max_tokens=16000)
    agent = LlmAgent(name="helpdesk", model=llm, instruction=common.SYSTEM,
                     tools=[search_runbooks, get_service_status, create_ticket], before_tool_callback=gate)
    runner = InMemoryRunner(agent=agent, app_name="helpdesk")
    session = await runner.session_service.create_session(app_name="helpdesk", user_id="u1")
    answer, status, usage = "", "completed", {"input_tokens": 0, "output_tokens": 0}
    try:
        async for event in runner.run_async(
                user_id="u1", session_id=session.id,
                new_message=types.Content(role="user", parts=[types.Part(text=task)]),
                run_config=RunConfig(max_llm_calls=max_steps)):
            if event.usage_metadata:
                usage["input_tokens"] += event.usage_metadata.prompt_token_count or 0
                usage["output_tokens"] += event.usage_metadata.candidates_token_count or 0
            if event.is_final_response() and event.content:
                answer = "".join(p.text or "" for p in event.content.parts if not p.thought)
    except Exception as exc:
        status = "max_steps" if "LlmCallsLimit" in type(exc).__name__ else f"error: {type(exc).__name__}: {exc}"
    return {"status": status, "answer": answer, "steps": steps, "usage": usage}


def run_agent(task, *, approve, max_steps=8, dry_run=False):
    return asyncio.run(_run(task, approve, max_steps, dry_run))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("task", nargs="?", default=common.TASKS[0])
    p.add_argument("--dry-run", action="store_true")
    a = p.parse_args()
    ask = lambda n, i: input(f"APPROVE {n} {json.dumps(i)} ? [yes/N] ").strip().lower() == "yes"
    print(json.dumps(run_agent(a.task, approve=ask, dry_run=a.dry_run), indent=2))
