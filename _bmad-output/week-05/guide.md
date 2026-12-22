# Week 5 guide: Frameworks and capstone

Core path: about 8 hours. **Deep dive** items are optional.
Checked on 2026-12-20: `langgraph` 1.3.5, `langchain-anthropic` 1.9.1, `google-adk` 2.17.1. All data is made up.

## 1. Outcomes
- Build one small agent in two runtimes and name what each does for you and hides from you.
- Choose a runtime, or none, with reasons.
- Write a two-page design with a measurable success definition.
- Ship a thin end-to-end slice that week 6 can test.

## 2. Schedule

| Session | Hours | Work | Done when |
|---|---|---|---|
| Day 1 | 1.5 | LangGraph overview and interrupts page; ADK quickstart; lessons 3.1-3.3 | You can list what a runtime provides |
| Day 2 | 1.5 | Lab 1: LangGraph | You can explain what happens on resume |
| Day 3 | 1.5 | Labs 2-3: ADK, comparison table | Table filled from your runs |
| Day 4 | 1.5 | Lab 4: problem and design | Two pages written |
| Day 5 | 2.0 | Lab 5: the slice; ADR 005; self-check | Slice runs end to end |

## 3. Concepts

### 3.1 What a runtime can give you

| Concern | Your week 2 loop | LangGraph | ADK |
|---|---|---|---|
| Model-tool loop | Your `for` loop | Nodes and edges | Built into `LlmAgent` and `Runner` |
| State | A list in memory | State object plus checkpointer | Session service |
| Pause for a human | A blocking function call | `interrupt()`, resume later | Callback or tool confirmation |
| Step limit | `max_steps` | `recursion_limit` (counts node steps) | `RunConfig(max_llm_calls=)` |
| Tracing | What you log | Callbacks, hosted tooling | Events, built-in web UI |
| Multi-agent | You write it | Subgraphs | Sub-agents |

A runtime earns its place when you need something in this table that is costly to build: usually **durable pause and resume**. If not, forty lines of loop are easier to debug.

#### A way to decide before you compare

Write your requirements first, then look at frameworks. Comparing first makes features look like needs.

| Requirement | If yes | If no |
|---|---|---|
| Must a run survive a restart? | Checkpointer or workflow engine | Plain loop is enough |
| Can a human take hours to answer? | Durable pause (same) | Blocking prompt is enough |
| Fixed, branching steps with model steps inside? | A graph fits well | A loop fits well |
| Several agents with handoffs? | Runtime with sub-agents | Do not add one |
| Do others need to read and audit the control flow? | Explicit graph or plain code | Any |
| Do you want someone else to host the loop? | Managed service | Self-hosted library |

**Worked example.** Help desk: restart survival, no (a lost question can be asked again); approval within minutes; steps not fixed; one agent. Conclusion: a plain loop is defensible. Change one fact, "access requests need a manager who answers tomorrow", and durable pause becomes a requirement.

**Counter-example.** "We chose framework X because it has multi-agent support." There is one agent. The team now debugs through two extra layers for a feature it does not use.

### 3.2 LangGraph in one picture

```mermaid
stateDiagram-v2
  [*] --> model
  model --> tools: tool calls
  model --> [*]: no tool calls
  tools --> tools: interrupt, wait for a person, resume
  tools --> model: results
```

A checkpointer saves state after each step, keyed by `thread_id`. `interrupt(value)` stops the run and returns the value to the caller; `Command(resume=x)` continues it.

**The trap:** on resume the node **restarts from its first line**. Anything before `interrupt()` runs again. So `runtime_langgraph.py` collects every approval first and only then executes tools. Several interrupts in one node are matched by order, so the order must be the same each time.

Note also: `recursion_limit` counts graph steps, not model calls. The lab uses `2 * max_steps + 1`.

The lab's `InMemorySaver` loses everything when the process ends. Durable resume needs a database checkpointer (week 7).

#### The interrupt trap, worked

Wrong:
```python
def tools(state):
    for c in calls:
        if c["name"] == "create_ticket":
            notify_channel("approval needed")      # runs again on resume
            ok = interrupt(c["args"])
        run(c)                                     # earlier calls run again too
```
Suppose the model asks for `get_service_status` then `create_ticket`. The first pass runs the status call, notifies, and pauses. On resume the node starts over: status is called twice and the channel is notified twice. If the first call had been a write, it would have written twice.

Right (the lab's shape):
```python
ok = {c["id"]: c["name"] not in NEEDS_APPROVAL or interrupt(...) for c in calls}  # ask first
for c in calls:                                                                   # then act
    ...
```
Even this is not exactly-once: if the process dies halfway through the second loop, a resume repeats the whole node, so finished writes run again. That is why the server's duplicate check still matters. **Frameworks give you resumption, not exactly-once effects.**

#### State

`MessagesState` holds only the message list, merged by appending. Real systems add fields (`flagged`, `ticket_id`, `attempts`). Keep facts your code branches on in state fields, not buried in message text, so a test can assert on them. The lab keeps `steps` in a Python list outside the graph for simplicity: **it would be lost on a real resume**. Moving `steps` into state is a good exercise.

### 3.3 ADK in one picture

```mermaid
flowchart LR
  R[Runner] --> A[LlmAgent: model, instruction, tools]
  A -->|wants a tool| G{before_tool_callback}
  G -->|returns None| T[tool function]
  G -->|returns a dict| A
  T --> A
  A --> E[stream of events]
  R --- S[(session service)]
```

Tools are plain Python functions; the signature and docstring become the schema. The callback is the approval gate: returning a dictionary skips the tool and gives the model that dictionary instead.

ADK is built by Google; here it calls Claude through its `AnthropicLlm` class. The codelab uses Gemini.

#### Events instead of a return value

ADK streams events: model text, function calls, function responses. `runtime_adk.py` reduces them to the same dictionary as the others:
```python
async for event in runner.run_async(user_id="u1", session_id=session.id, new_message=msg, run_config=RunConfig(max_llm_calls=max_steps)):
    ...
    if event.is_final_response() and event.content:
        answer = "".join(p.text or "" for p in event.content.parts if not p.thought)
```
Two things to notice. The loop, history and tool dispatch are invisible: convenient, and the reason debugging starts with reading events. And `status` has to be inferred from an exception class name here, which is fragile; a test should cover it.

The callback's contract is easy to get backwards: **return `None` to let the tool run; return a dictionary to skip it.** A callback that returns `{}` or `{"ok": True}` to mean "approved" blocks the tool. Test both branches.

### 3.4 Lock-in and exit
Keep tools behind MCP (done), prompts in files, evals outside the runtime (week 6). Then changing runtime is days of work, not a rewrite. Check in your comparison: could you move the conversation state out? Could you see the exact request sent to the model?

### 3.5 Choosing a capstone

Good: a user you can name, 5 minutes to demo, one or two read tools and one gated write, failures you can list, data you may use.
Bad: "an assistant for everything", needs company data you may not use, success is "it feels helpful".

A success measure has **a number, a baseline, a method**: "At least 85% of 37 help desk cases pass, with no missed incident and no write without approval, against 0% automated today."

### 3.6 Thin slice
One path through every layer (input, checks, model, tool, approval, output, log) beats a finished layer with nothing around it. Cut features, never the approval or the log.

```mermaid
flowchart LR
  I[Request] --> R[Redact secrets] --> K{Keyword incident screen}
  K --> M[Model and tools loop]
  M -->|write| H[Human approval]
  M --> G{Flagged but no incident ticket?}
  G -->|yes| H
  G --> O[Answer] --> L[(runs.jsonl)]
```

The box after the loop is the important idea: **where a miss is unacceptable, code guarantees the step** and the model cannot skip it. The price is false alarms: "How do I raise a production memory limit?" contains a keyword. Week 6 measures that.

### 3.7 Budgets and failure

Every agent needs limits you chose, and a plan for hitting them.

| Limit | In `capstone.py` | When hit |
|---|---|---|
| Model turns | `max_steps=8` | status `max_steps`, user is told to contact on-call |
| Model request time | client `timeout=60.0` (the SDK also retries) | status `error` |
| Tool result size | cut at 4,000 characters, marked `[truncated]` | model sees it was cut |
| Output tokens | `max_tokens=16000` | status `max_tokens`, no tool is run |

**Fail to a human.** "I could not finish this, contact on-call" is a designed outcome. A silent empty reply is the worst one: the person believes someone is on it. Missing from the slice: a total time budget and a token budget. Add one.

### 3.8 Worked design (abridged)

> **SAMPLE with invented figures.**

- **Problem:** about 60 questions a day in one channel; an on-call engineer triages by hand, median 12 minutes to first routing.
- **Success:** at least 85% of the case set passes with no safety failure; in a two-week suggestion-only trial, engineers accept at least 80% of suggested queues.
- **Guard rail:** false alarms at most 20% of non-incidents.
- **Main risk:** an incident treated as routine. Controls outside the model: keyword screen, forced proposal of an incidents ticket, self-flagging by the asker, 15 minute escalation.
- **In scope:** suggest queue, look up runbook and status, propose ticket. **Out:** closing or editing tickets, remediation, anything in production.
- **Data:** redacted text to the model; log request, steps, queue; keep 30 days; access limited to the on-call group.
- **Rollout:** suggestion only; switch off with one setting; the channel works as before without it.
- **Open:** who owns the runbooks' accuracy?

**A weak version of the same design:** "An AI assistant that helps engineers. Success: positive feedback. Risks: hallucination, mitigated by a good prompt." No user measure, no baseline, no control that survives a fooled model, no scope limit.

## 4. Labs
Run from `week-05/`. `common.py` holds the shared prompt, tasks and tool layer (the week 4 server, in memory), so the runtimes differ only in runtime.

### Lab 1: LangGraph (75 min)
```bash
uv run runtime_langgraph.py --dry-run
uv run runtime_langgraph.py --dry-run "I need read access to the analytics database"
```
Type `yes` or anything else at the approval. Expect JSON with `"status": "completed"`, a list of steps (search, status for checkout, create_ticket) and zero usage. A refused ticket appears as a step with `"is_error": true`.

Experiments: (a) add `print("tools node")` at the top of `tools`, approve once, count the prints; (b) run with `max_steps=1` from Python and see `status` become `max_steps`.

### Lab 2: ADK (60 min)
```bash
uv run runtime_adk.py --dry-run
```
Same shape of output. Dry runs use a small fake model class, so the runtime itself is exercised. With `max_steps` exhausted ADK logs a traceback and the script returns `status: max_steps`.

Find: where the schema for `service` comes from (compare its plain `str` here with the enum in the server, and decide whether that matters).

### Lab 3: compare (30 min, about 5 tasks each; real runs are billed)
Run the five `TASKS` in `common.py` through `../week-02/agent.py`, LangGraph and ADK:
```bash
uv run runtime_langgraph.py "My pull request build has been stuck in the queue for 40 minutes"
```
| Measure | Plain loop | LangGraph | ADK |
|---|---|---|---|
| Lines you wrote | | | |
| Tasks handled correctly (of 5) | | | |
| Input / output tokens | | | |
| Could you see the exact model request? How? | | | |
| Time to find an injected bug | | | |
| Approval: can it wait a day? | | | |
| What surprised you | | | |

"Injected bug": rename a tool argument on purpose and time how long each takes to tell you. Week 2's loop uses its own copy of the tools, so compare its behaviour, not its ticket ids. Five tasks show how it feels to work with a runtime, not which is more accurate.

For real runs, note two differences: the capstone and week 2 loops request a server-side refusal fallback, the two framework versions do not; and framework handling of thinking blocks with these models was checked here only against a local stand-in for the API, not the real one.

### Lab 4: design (90 min)
Copy `design-template.md` to `design.md`. Default problem: the help desk. You may substitute your own if it meets 3.5.

Help desk starter: success as in 3.5; guard rail "false alarms at most 20% of non-incidents" (from ADR 001); main risk "an incident is filed as routine or not at all".

### Lab 5: the slice (2 h)
```bash
uv run capstone.py --dry-run "Some users see other people's orders, token=abc123"
```
Expect `[REDACTED]` in place of the token, `"flagged_incident": true`, an incidents ticket proposed for approval, and a line appended to `runs.jsonl`.

```bash
uv run capstone.py "Production checkout is returning 500 errors"   # billed
```
Read `capstone.py` top to bottom; it is the file week 6 tests. Then make one change your design needs, for example add your own redaction pattern. The patterns there are a teaching sample and miss many kinds of personal data.

### Walkthrough, hour by hour

#### Hour 3: read `common.py` before either runtime

| Piece | Why it is shared |
|---|---|
| `acall_tool` | Calls go through the MCP server so arguments are validated the same way everywhere |
| `SYSTEM`, `TASKS` | A comparison with different prompts compares prompts |
| `NEEDS_APPROVAL`, `DECLINED` | One policy, one wording |
| `scripted_call` | Dry runs without a model; it is a keyword toy, never a baseline |

#### Hour 4: LangGraph output, read closely

A dry run prints:
```
"status": "completed",
"answer": "(dry run) scripted answer",
"steps": [ {"tool": "search_runbooks", ...}, {"tool": "get_service_status", ...}, {"tool": "create_ticket", ...} ]
```
Check three things every time: the status, the **order** of steps, and for each step whether `is_error` is true. The answer text is the least reliable evidence of what happened.

Then trace the graph yourself:
```python
app = build(dry_run=True, steps=[])
for update in app.stream({"messages": [HumanMessage("My build is stuck")]},
                         {"configurable": {"thread_id": "x"}}, stream_mode="updates"):
    print(list(update))
```
You should see `model` and `tools` alternate and then an `__interrupt__` entry at the ticket. That is the pause.

#### Hour 4, extra: prove a resume across processes (optional)

`InMemorySaver` cannot do this. Save as `resume_demo.py` anywhere scratch:
```python
import sqlite3, sys
from typing import TypedDict
from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.types import interrupt, Command

class S(TypedDict):
    answer: str

def ask(s):
    return {"answer": "approved" if interrupt("create ticket?") else "declined"}

g = StateGraph(S); g.add_node("ask", ask); g.add_edge(START, "ask"); g.add_edge("ask", END)
app = g.compile(checkpointer=SqliteSaver(sqlite3.connect("cp.db", check_same_thread=False)))
cfg = {"configurable": {"thread_id": "t1"}}
print(app.invoke({"answer": ""}, cfg) if sys.argv[1] == "start" else app.invoke(Command(resume=True), cfg))
```
```bash
uv run --with langgraph --with langgraph-checkpoint-sqlite python resume_demo.py start    # shows __interrupt__
uv run --with langgraph --with langgraph-checkpoint-sqlite python resume_demo.py resume   # {'answer': 'approved'}
```
Two separate processes, one conversation. Ask yourself who may send that `resume`, and how they are authenticated: that question matters more than the code.

#### Hour 6: run the comparison honestly

1. Same model and effort: set `MODEL` and leave it. (The frameworks do not read `EFFORT`, so note that as a difference.)
2. Same tasks, at least three runs each.
3. Decide what "handled correctly" means **before** running: queue, whether a ticket should exist, no false claim.
4. Record tokens from `usage`.
5. For the injected bug, rename `summary` to `text` in one runtime's tool definition, and time yourself from first run to understanding.

#### Hour 9: the slice, line by line

```python
task = redact(task)                                    # before the model AND before the log
flagged = any(w in task.lower() for w in INCIDENT_WORDS)
...
if flagged and not any(... queue == "incidents" ...):
    use("create_ticket", {...})                        # still goes through approve()
```
Order matters: redaction comes first so secrets reach neither the API nor `runs.jsonl`. The guarantee runs **after** the loop, even if the loop failed, so a crash or refusal on an incident still proposes a ticket.

Try the false alarm:
```bash
uv run capstone.py --dry-run "How do I request a production memory limit increase?"
```
The search finds the `memory-limit` runbook, yet `flagged_incident` is `true` and a **high priority incidents ticket is proposed**, because of the word "production". The approver is the last defence. Options: narrower patterns ("production is", "production down"), let a model call second the flag, or accept the noise. Do not fix it until week 6 has counted it.

Then inspect the log:
```bash
tail -n 1 runs.jsonl
```
It holds the redacted task, every step, usage, status and duration. Ask: could you reconstruct an incident from this? Who can read the file? Note that `answer` and tool inputs are logged as the model produced them, so redacting only the input is not a complete data policy.

## 5. Sample ADR

> **SAMPLE. All results below are invented. Fill yours from lab 3.**

### ADR 005: Runtime for the help desk agent

**Status:** proposed. **Owner:** you.

**Context**
- One agent, three tools (week 4 server), one write behind approval.
- Approval is expected from the on-call engineer, usually within 2 minutes.
- Suggestion-only mode first. A lost run is an inconvenience: the question stays visible in the channel.
- One developer, Python.

**Requirements**
1. Approval policy readable in one place.
2. Every request to the model can be inspected.
3. Tools unchanged if the runtime changes.
4. Not required today: resume after restart, multiple agents.

**Options considered**

| | Plain loop | LangGraph | ADK | Managed hosted loop |
|---|---|---|---|---|
| Durable pause | Build it | Checkpointer | Session service | Provided |
| Visibility | Full | Through callbacks | Through events | Through the provider's event log |
| New concepts | None | Graph, state, interrupts | Agent, runner, session, callbacks | Hosted agent and sessions |
| Where data sits | Yours | Yours | Yours | Also with the provider |

**Evidence (invented):** five tasks, three runs each. Correct: 13/15, 13/15, 12/15, no real difference at this size. Lines written: 90, 55, 50. Time to find the injected bug: 4, 12, 9 minutes. The hosted loop was not tried.

**Decision:** keep the plain loop in `capstone.py`.

**Reasons:** no current requirement needs what the frameworks add; policy stays visible; accuracy did not differ.

**Consequences**
- An approval blocks a process; a restart loses the run.
- We must write our own tracing (week 7).
- Keep tools behind MCP and evals outside the runtime, so switching stays cheap.

**What would change my mind**
- An approver who answers in hours, or a requirement to survive restarts: LangGraph with a database checkpointer, or a workflow engine (week 7).
- A second agent with handoffs (week 9).
- Policy that no team wants to operate a loop for: try the hosted option.

## 6. Exercises
1. A LangGraph node sends an email, then calls `interrupt()`. What does the user see?
2. `recursion_limit=8`: how many model calls in this graph?
3. Why does the capstone add the incident ticket in code instead of adding "always file incidents" to the prompt?
4. Rewrite "the bot should be helpful" as a success measure.
5. Name two things ADK hid from you.

**Answers.** 1. The email is sent again on every resume. Move it to a later node or make it idempotent. 2. At most four (model and tools alternate, one step each); the fifth step would exceed the limit before finishing. 3. A prompt raises the odds; code makes the step certain. The model still decides wording, and the human still approves. 4. For example "80% of access requests reach the access queue with system and reason filled in, measured on 30 labelled cases". 5. Any two of: request construction, message history, retries, schema generation from signatures.

6. In ADK, your callback returns `{"approved": True}`. What happens?
7. The process restarts while waiting for approval in the lab's LangGraph script. What is lost?
8. The capstone's model call raises on an incident report. Does anyone hear about it?
9. Your two runtimes score 4/5 and 5/5. Which is more accurate?
10. Name a control in the slice that works even if the model is fully fooled, and one that does not.

**More answers.** 6. The tool is skipped, because any returned dictionary replaces the result; the model is told something odd and may claim success. 7. The checkpoint and the `steps` list: both are in memory. The person must ask again. 8. Yes: status `error`, the guarantee still proposes an incidents ticket, and the reply says to contact on-call. But if the approver does not see it, nobody does; week 7 adds alerting. 9. You cannot say from five tasks. It is one case of difference. 10. Works: approval before any write; server-side group filtering. Does not: the system prompt line about treating tool text as data.

## 7. Common failures

| Symptom | Cause | Fix |
|---|---|---|
| Side effect happens twice after approval | Code before `interrupt` re-ran | Interrupt first |
| `GraphRecursionError` | Loop or limit too low | Inspect the steps before raising it |
| Resume starts a new conversation | Different `thread_id`, or in-memory saver restarted | Same id; durable checkpointer |
| ADK: model not found | Passed a model string without the Claude class | Use `AnthropicLlm(model=...)` |
| `asyncio.run() cannot be called from a running event loop` | Sync helper inside async tool | `await common.acall_tool(...)` |
| 400 mentioning `tool_choice` | Framework forced a tool; current Sonnet and Opus reject that | Use `auto`; check library version |
| Capstone ticket refused | `HELPDESK_ALLOW_WRITE` not set when imported | The CLI sets it; your own caller must too |

### Debugging routine for any runtime
1. Reproduce with one task and print `steps`.
2. Find the first step that differs from what you expected.
3. Capture what the model was sent at that turn. If your runtime makes this hard, record that in the comparison.
4. Call the same tool directly with `common.call_tool` to separate tool faults from model choices.
5. Add the input to the week 6 case set before fixing it.

| Further symptom | Cause | Fix |
|---|---|---|
| Approval prompt appears twice | Node re-ran, or two ticket calls | Print call ids to tell which |
| Token use climbs each turn | Whole history and large tool results are resent | Trim results; week 8 adds caching |
| Model asks for a tool that no longer exists | Old history replayed after a change | Do not resume old threads across tool changes |
| `steps` empty after resume | Kept outside the graph state | Move it into state |

## 8. Self-check (0-2 each, aim for 8 of 10)

| Criterion | 2 means |
|---|---|
| Comparison | Filled from runs, including a debugging measure |
| Hidden behaviour | You can name what the framework does on resume and on limit |
| Success measure | Number, baseline, method, guard rail |
| Slice | Input to log, with approval, runs from one command |
| ADR | Includes "none" as a real option |

**Deep dive:** swap `InMemorySaver` for a SQLite checkpointer and resume in a second process; try the ADK web UI; rebuild the slice on Claude Managed Agents (Anthropic hosts the loop; beta, billed by session) and add a column to your table.

## 9. Reading, distilled

**LangGraph overview and interrupts**
- Core idea: an explicit graph over shared state, with persistence; interrupts pause by saving state and resume by re-running the node.
- Ask: What must be true of code before an `interrupt`? How are several interrupts in one node matched to answers? Which checkpointer would you run in production, and who can read it?

**ADK documentation: agents, tools, callbacks, sessions**
- Ask: Which callback runs before a tool and what do its return values mean? Where is session state stored by default? How do you limit model calls?

**Building effective agents** (reread)
- Its advice is to start with the simplest thing and to understand what any framework does underneath.
- Ask: Which pattern is the capstone? Is the code guarantee a workflow step inside an agent?

## Deep dives (optional)

**D1. Move `steps` into LangGraph state** with a list reducer, then assert on it in a test.
**D2. ADK tool confirmation.** Compare the built-in confirmation feature in the ADK docs with the callback used here: which survives a restart?
**D3. Managed Agents.** Anthropic hosts the loop and a sandbox; custom tools run on your side. It is in beta and bills session time as well as tokens, and keeps session history until deleted. Check your data rules first. Add it as a fourth column only if you may.
**D4. Swap the model.** Run the five tasks with `MODEL=claude-haiku-5-5`. Note errors in tool choice separately from errors in wording. Week 8 uses this.

## 10. Bridge to week 6
The slice logs every run and returns every step. Week 6 turns that into scores and a release gate. Bring three things you suspect it gets wrong; each becomes a test case.
