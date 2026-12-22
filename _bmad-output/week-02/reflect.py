"""Optional reflection pass around run_agent: a second model call critiques the answer."""
import json

import anthropic

from agent import MODEL, run_agent

VERDICT = {"type": "object", "additionalProperties": False, "required": ["ok", "problem"],
           "properties": {"ok": {"type": "boolean"}, "problem": {"type": "string"}}}


def critique(client, task: str, result: dict) -> dict:
    """Returns {'ok', 'problem', 'usage'}. An unfinished reply counts as ok, so reflection never blocks."""
    evidence = json.dumps([{k: s[k] for k in ("tool", "input", "output", "is_error")} for s in result["steps"]])
    r = client.messages.create(
        model=MODEL, max_tokens=4000,
        system=("You check a help desk answer. ok=false only if it states something the tool evidence does not "
                "support, skips an obvious check, or misreports an action."),
        messages=[{"role": "user", "content": f"Task: {task}\nEvidence: {evidence}\nAnswer: {result['answer']}"}],
        output_config={"effort": "low", "format": {"type": "json_schema", "schema": VERDICT}})
    if r.stop_reason != "end_turn":
        return {"ok": True, "problem": "", "usage": r.usage}
    return {**json.loads(next(b.text for b in r.content if b.type == "text")), "usage": r.usage}


def run_with_reflection(task: str, *, approve, max_steps: int = 8, client=None) -> dict:
    client = client or anthropic.Anthropic(timeout=60.0)
    first = run_agent(task, approve=approve, max_steps=max_steps, client=client)
    # Never re-run after a write was attempted: a second pass could repeat the side effect.
    if first["status"] != "completed" or any(s["tool"] == "create_ticket" for s in first["steps"]):
        return first
    verdict = critique(client, task, first)
    first["usage"]["model_calls"] += 1
    first["usage"]["input_tokens"] += verdict["usage"].input_tokens
    first["usage"]["output_tokens"] += verdict["usage"].output_tokens
    if verdict["ok"]:
        return first
    second = run_agent(f"{task}\n\nA reviewer found this problem in an earlier attempt: {verdict['problem']}",
                       approve=approve, max_steps=max_steps, client=client)
    for key in ("model_calls", "input_tokens", "output_tokens"):
        second["usage"][key] += first["usage"][key]
    return second
