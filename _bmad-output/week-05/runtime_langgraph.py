# /// script
# requires-python = ">=3.11"
# dependencies = ["mcp>=2.4,<3", "langgraph>=1.3,<2", "langchain-anthropic>=1.9,<2"]
# ///
"""Runtime A: LangGraph. Two nodes, approval as an interrupt, state in a checkpointer.

uv run runtime_langgraph.py --dry-run [task]
"""
import argparse
import json

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, MessagesState, StateGraph
from langgraph.types import Command, interrupt

import common


def build(dry_run: bool, steps: list):
    if not dry_run:
        from langchain_anthropic import ChatAnthropic
        llm = ChatAnthropic(model=common.MODEL, max_tokens=16000, timeout=60).bind_tools(common.tool_specs())

    def model(state: MessagesState):
        msgs = state["messages"]
        if dry_run:
            done = sum(isinstance(m, ToolMessage) for m in msgs)
            nxt = common.scripted_call(msgs[0].content, done)
            reply = (AIMessage(content="", tool_calls=[{"name": nxt[0], "args": nxt[1], "id": f"t{done}"}])
                     if nxt else AIMessage(content=common.DRY_ANSWER))
        else:
            reply = llm.invoke([SystemMessage(common.SYSTEM), *msgs])
        return {"messages": [reply]}

    def tools(state: MessagesState):
        # A node restarts from its top on resume, so ask for every approval BEFORE any side effect.
        calls = state["messages"][-1].tool_calls
        ok = {c["id"]: c["name"] not in common.NEEDS_APPROVAL
              or interrupt({"tool": c["name"], "input": c["args"]}) for c in calls}
        out = []
        for c in calls:
            text, err = (common.call_tool(c["name"], c["args"]) if ok[c["id"]] else (common.DECLINED, True))
            steps.append(common.step(c["name"], c["args"], text, err))
            out.append(ToolMessage(content=text, tool_call_id=c["id"], status="error" if err else "success"))
        return {"messages": out}

    g = StateGraph(MessagesState)
    g.add_node("model", model)
    g.add_node("tools", tools)
    g.add_edge(START, "model")
    g.add_conditional_edges("model", lambda s: "tools" if s["messages"][-1].tool_calls else END, ["tools", END])
    g.add_edge("tools", "model")
    return g.compile(checkpointer=InMemorySaver())


def run_agent(task, *, approve, max_steps=8, dry_run=False):
    steps: list = []
    app = build(dry_run, steps)
    config = {"configurable": {"thread_id": "cli"}, "recursion_limit": 2 * max_steps + 1}
    from langgraph.errors import GraphRecursionError
    status = "completed"
    try:
        state = app.invoke({"messages": [HumanMessage(task)]}, config)
        while "__interrupt__" in state:
            ask = state["__interrupt__"][0].value
            state = app.invoke(Command(resume=bool(approve(ask["tool"], ask["input"]))), config)
    except GraphRecursionError:
        status = "max_steps"
    msgs = app.get_state(config).values["messages"]
    usage = {"input_tokens": 0, "output_tokens": 0}
    for m in msgs:
        for k in usage:
            usage[k] += (getattr(m, "usage_metadata", None) or {}).get(k, 0)
    last = msgs[-1]
    if status == "completed" and last.response_metadata.get("stop_reason") in ("refusal", "max_tokens"):
        status = last.response_metadata["stop_reason"]
    return {"status": status, "answer": last.text, "steps": steps, "usage": usage}


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("task", nargs="?", default=common.TASKS[0])
    p.add_argument("--dry-run", action="store_true")
    a = p.parse_args()
    ask = lambda n, i: input(f"APPROVE {n} {json.dumps(i)} ? [yes/N] ").strip().lower() == "yes"
    print(json.dumps(run_agent(a.task, approve=ask, dry_run=a.dry_run), indent=2))
