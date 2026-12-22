# Week 7 detailed guide: production architecture

Prices, limits and library versions were checked on 2026-12-20. All help desk data is made up.

## What you will be able to do
- Say exactly where an agent run's state lives and what happens if the process dies on any line.
- Make tool retries safe, and say which duplicates are still possible.
- Trace a run, alert on the things that matter, and roll back a bad prompt or model in under a minute.
- Decide between your own checkpointing and a workflow engine.

## How this week's code relates to weeks 2-4
Read this before the labs. **The week 7 code does not run your week 2 agent, week 3 retriever or week 4 MCP
server.** `week-07/helpdesk.py` is a stand-in with its own three tools and five short runbooks, and
`week-07/durable.py` has its own loop.

| | Weeks 2-4 | Week 7 stand-in |
|---|---|---|
| Loop | `run_agent()` in `week-02/agent.py`, one function call from start to finish | `advance()` in `durable.py`, re-enterable |
| Conversation | A local list, gone when the function returns | Saved in SQLite after every turn |
| Approval | `approve(name, args)` callback that blocks while a person decides | Run saves itself and the process exits |
| Runbooks | `week-02/tools.py`, then `week-03/docs` with access control | Five strings, **no access control** |
| Duplicate protection | Same queue and summary, held in memory | Key from run id and tool call id, stored |
| Tool transport | Python calls, or MCP in week 4 | Python calls |

**Why.** Durability changes the shape of the loop. `run_agent()` keeps everything in local variables and calls
`approve` synchronously, so there is no point at which you could save, stop and come back. You would have to
rewrite the loop anyway, and a self-contained version also runs even if your week 2-4 code has moved on.

**What you give up.** No retrieval access control, no MCP, and none of your prompt tuning. Do not describe this
week's run as "my capstone in production". It is the production skeleton your capstone needs.

**Why the old duplicate check is not enough.** Week 2 treats "same queue and same summary" as the same ticket. A
model retrying may word the summary differently (duplicate not caught), and two real incidents may get the same
summary (second one swallowed). A key derived from the saved tool call has neither problem for retries. You may
still want content-based matching as a second, *warning-only* check across runs.

**Porting plan** (do it as a stretch task, in this order):
1. Point the read-only tools at week 2's implementations (Lab 7 below shows a tested adapter).
2. Swap `search_runbooks` for `week-03/retrieve.py`. The groups must be saved **on the run** from your sign-in
   layer, so that a resume days later uses the right identity, and re-checked in case access was removed.
3. Keep the write tool behind your own idempotency key. Week 2's `create_ticket` accepts no key, so the adapter
   deliberately does not use it.
4. For week 4's MCP server, the key has to travel as a tool argument or request metadata that the *host* fills in,
   never the model, and the server must store it.

## Schedule (core path, about 7.5 hours)

| Hour | Do | Output you keep |
|---|---|---|
| 0:00-1:00 | Concepts 1-3 | A list of every piece of state in your capstone |
| 1:00-1:30 | Concept 4 and "Reading, distilled" | Answers to the reading questions |
| 1:30-2:15 | Code walkthrough, `durable.py` open beside it | |
| 2:15-3:00 | Labs 1-2 | Drill output, including your deliberately broken run |
| 3:00-4:00 | Lab 3 (container) | Proof that state survives a new container |
| 4:00-4:45 | Lab 4 (traces) | One annotated trace |
| 4:45-5:30 | Lab 5 (alerts) | An alert you caused on purpose |
| 5:30-6:15 | Lab 6 (rollback, kill switch, budget) | Timed rollback |
| 6:15-7:00 | ADR 007 | `adr-007.md` |
| 7:00-7:30 | Exercises and rubric | Scores, and one weak spot to fix |

Optional (2-5 h): Lab 7 (week 2 tools), Temporal (deep dive A), cloud (B), trace viewer (C), schema changes (D).
If you have only 6 hours, drop Lab 3 and read the Dockerfile instead.

## Concept 1: an agent run is a long-running, stateful job
A web request can be retried from the top. An agent run cannot: it has already spent money, and may already have
opened a ticket. It can also wait hours for a person.

State you must not lose:

| State | Why | In the lab |
|---|---|---|
| Conversation, including every content block unchanged | The model has no memory between calls | `runs.messages` |
| Which release (model, prompt, settings) started the run | A rollback must not change a run halfway | `runs.release`, `runs.model` |
| Tool results by call id | So a finished effect is not repeated | `tool_results` |
| Approvals | A person's decision must survive restarts | `approvals` |
| Step count and cost | So limits still apply after resume | `runs.steps`, `runs.cost` |

```mermaid
stateDiagram-v2
    [*] --> running: start
    running --> running: model call, save, run tools, save
    running --> waiting_approval: create_ticket requested
    waiting_approval --> running: approve / deny
    running --> paused_disabled: kill switch
    paused_disabled --> running: enable + resume
    running --> done: end_turn
    running --> failed: step limit, budget, refusal, max_tokens
```

## Concept 2: checkpoints and the crash windows
One step has three writes that cannot be made atomic together: the model call (billed), the effect (ticket
system) and your database.

```text
call model ──(A)── save reply ──(B)── run tool ──(C)── record result
```

| Crash at | What resume does | Cost of it |
|---|---|---|
| A (`after_model`) | Calls the model again | You pay twice. The new reply may differ, which is fine because nothing acted on the old one |
| B (`after_save`) | Runs the tool from the saved request | Nothing |
| C (`after_effect`) | Runs the tool **again** with the same key | Safe only if the receiver honours the key |

The key is `run_id:tool_use_id`. It comes from saved data, so a retry produces the same key. A random key made at
call time would not. This gives *at-least-once execution with idempotent effects*. "Exactly once" is not something
you can get from your side alone.

If a tool's receiver has no idempotency support, your options are: look it up before creating (racy), record
intent first and have a person reconcile unknown outcomes, or do not retry that tool automatically.

## Concept 3: leases, timeouts and retry layers
- A **lease** stops two workers advancing one run. It must be longer than the slowest step, or a second worker
  starts while the first is still waiting on the API. The lab uses 300 s against a 60 s timeout with 2 retries.
- The Anthropic SDK already retries connection errors, 429 and 5xx. Do not wrap a second retry loop around it
  without counting: attempts multiply.
- Retry **transient** errors. Return **input** errors to the model as `is_error` so it can correct itself. Stop on
  **policy** outcomes (refusal, denied approval).

## Concept 4: observe, alert, roll back
Trace tree for one run:

```text
invoke_agent helpdesk            run_id, release
├── chat claude-sonnet-5-5       model, input/output/cache tokens
├── execute_tool search_runbooks tool name, call id, is_error
├── chat claude-sonnet-5-5
└── execute_tool create_ticket
```

The names follow the OpenTelemetry GenAI conventions, which are still marked *Development*: expect renames, and
pin the version you build against. One trap: the convention's `gen_ai.usage.input_tokens` includes cached tokens,
while the Claude API's `input_tokens` excludes them, so add the three API fields together.

Do not put prompts or tool inputs in spans by default. Help questions contain secrets and personal details, and a
trace store usually has wider access and longer retention than the run database.

Alert on what a person must act on: approvals waiting, runs stuck, failure rate, spend. Not on every error.

A **release** is model + prompt + tool definitions + settings, versioned together. Rolling back means moving a
pointer, not editing a prompt in place. Also keep a **kill switch** that stops new runs and pauses running ones.

## Concept 5: what "production" adds, worked through one failure
Follow one request through a bad afternoon.

1. 13:05 Checkout degrades. An engineer asks the help desk agent to investigate and file it.
2. 13:05:04 The model asks for `create_ticket`. The run saves and waits for approval.
3. 13:12 A deploy restarts the service.
4. 13:14 The approver clicks yes.
5. 13:14:01 The ticket system accepts the ticket, then the network drops before the reply arrives.
6. 13:14:02 The process is killed by a second deploy.

| Moment | In-memory agent | Durable agent |
|---|---|---|
| 13:12 restart | Request is gone. Nobody knows | Run is `waiting_approval` in the database |
| 13:14 approval | Button does nothing | Approval stored, run advances |
| 13:14:01 lost reply | Error; a naive retry makes a second ticket | Retry sends the same key; same ticket returns |
| 13:14:02 kill | Unknown state | `resume` repeats only the unrecorded step |

**Counter-example: durability you do not need.** A script that classifies one question in one call, with no side
effect and a user waiting, needs none of this. If it fails, the user asks again. Adding checkpoints there costs
code, storage of sensitive text and a new failure mode, for nothing. The test is: *is there something that would be
lost or repeated if I retried from the start?*

**Counter-example: false safety.** "We wrap the whole run in a retry" looks robust. It repeats every effect that
already happened and bills every model call again.

**Counter-example: a queue alone.** Putting requests on a message queue makes sure a crashed run is *retried*. It
does not record how far it got. You still need checkpoints and keys.

## Concept 6: budgets and limits are part of state
Three separate limits, each catching something the others miss:

| Limit | Catches | In the lab |
|---|---|---|
| Steps per run | A loop that keeps calling tools | `MAX_STEPS = 8` |
| Money per run | Few but huge steps | `MAX_RUN_USD`, default $0.10 |
| Money per window | Many small runs, for example a retry storm upstream | `MAX_WINDOW_USD` in `alerts.py`, plus the Console spend limit |

A subtlety worth noticing: the budget check happens **before** a call, so the last call can overshoot. And if the
process dies in window A, the call was billed but never added to `runs.cost`. Your own meter therefore reads
**low** after crashes. Reconcile it with the provider's usage page, which is the bill.

## Code walkthrough
Open `durable.py`. Read it in this order.

**1. The tables (`connect`).** `runs` is the checkpoint. `tool_results` is the ledger of finished effects, keyed by
`(run_id, tool_use_id)`. `approvals` holds human decisions under the same key. `flags` holds the kill switch.
`isolation_level=None` makes each statement commit on its own, so what you see in the code is what is on disk.

**2. The lease (`claim`).**
```python
cur = db.execute("UPDATE runs SET lease_until = ? WHERE id = ? AND (lease_until IS NULL OR lease_until < ?)",
                 (now + LEASE_SECONDS, run_id, now))
return cur.rowcount == 1
```
The test and the write are one statement, so two processes cannot both win. A "read, then update" version has a
gap between the two. What this does **not** do is stop a slow old owner from writing after its lease expired. The
full fix is a *fencing token*: give each claim a number and make every write conditional on it. Add it as a stretch
task.

**3. The loop (`advance`).** There is no "where was I" variable. The position is worked out from the saved
conversation:
```python
last = messages[-1]
pending = [b for b in last["content"] if b["type"] == "tool_use"] if last["role"] == "assistant" else []
```
If the last saved turn is an assistant turn with tool calls, run those tools. Otherwise ask the model. Deriving the
position from data means it cannot disagree with the data.

**4. Order of writes around an effect.** Run the tool, *then* record the result. The other order (record, then run)
loses the effect if you crash between: the ledger says done, and no ticket exists. Running first risks a repeat,
which the key makes harmless. Choose the failure you can repair.

**5. Release pinning.** `release = releases()["releases"][run["release"]]` reads the release the run started with,
not `current`.

**6. Errors.** A tool exception becomes `is_error: true` text for the model. An API exception is **not** caught: the
process dies, the run stays `running` with a lease, and `alerts.py` reports it. That is deliberate, so that resume
is the single recovery path, but in a service you would add a sweeper that resumes expired leases with a maximum
attempt count, so a run that always crashes does not loop forever.

**What is missing, on purpose.** Approval expiry, a sweeper, fencing, encryption of stored conversations, retention
and deletion, and authentication of the approver. Each is a real gap; list them in your ADR.

## Labs
Work in `week-07/`. No API key is needed with `--dry-run`: the model is a script, so this tests your plumbing only.
For real runs, sign in with `ant auth login` (or set `ANTHROPIC_API_KEY`) and drop the flag. Real runs are billed;
each run is capped at $0.10 by `MAX_RUN_USD`.

Files: `helpdesk.py` (tools, model call, prices), `durable.py` (the run engine), `tracing.py`, `alerts.py`,
`drill.py`, `releases.json`, `Dockerfile`, `temporal/workflow.py`. Weeks 8 and 9 import `helpdesk.py`.

### Lab 1: run, pause, approve (25 min)
```bash
uv run durable.py start "Checkout is returning errors, open a ticket" --dry-run
```
You should see (your run id differs):
```text
run id: 025690ca
approval needed: create_ticket {"queue": "incidents", "summary": "checkout is returning errors, open a ticket", "priority": "medium"}
run 025690ca: waiting_approval
```
The process has **exited**. Nothing is waiting in memory. Look at what was saved:
```bash
sqlite3 state/runs.db "select status, steps, round(cost,4) from runs; select tool_use_id, is_error from tool_results"
```
```text
waiting_approval|3|0.0105
toolu_fake_0|0
toolu_fake_1|0
```
Read it: three model calls, two read tools finished and recorded, the third request (the ticket) not run. Now:
```bash
uv run durable.py approve 025690ca     # -> run 025690ca: done
sqlite3 state/tickets.db 'select * from tickets'
```
```text
1|025690ca:toolu_fake_2|incidents|checkout is returning errors, open a ticket|medium
```
The second column is the idempotency key. Note the priority: the runbook says `high`, the scripted model chose
`medium`. A real model may too. The approver is the check, so the approval screen must show every argument. The
`--dry-run` choice is stored with the run, so later commands keep using the fake.

Then try `deny` on a fresh run and confirm no ticket appears and the run still ends cleanly. The model receives
"A person denied this action. Do not retry it." Run it for real once to see whether your model obeys.

### Lab 2: kill it on purpose (20 min)
```bash
uv run drill.py
```
```text
after_model   crash_exit=137 final=done tickets=1 PASS
after_save    crash_exit=137 final=done tickets=1 PASS
after_effect  crash_exit=137 final=done tickets=1 PASS
```
How it works: the environment variable `CRASH_AT` makes `durable.py` call `os._exit(137)` at a named point, which
skips all cleanup, much like a killed container. The drill then resumes and counts tickets.

Now break it. In `durable.py`, change `idempotency_key=f"{run_id}:{tid}"` to `idempotency_key=uuid.uuid4().hex`
and rerun. `after_effect` should report two tickets and FAIL. Put it back. A test you have never seen fail is not
evidence.

The drill clears the lease by hand. In real life you wait for it to expire before `resume` works.

Stretch: add a fourth point, `after_results`, just after the tool results are saved. What should resume do?

### Lab 3: container (60 min)
Needs Docker running.
```bash
docker build -t helpdesk-agent .
docker volume create helpdesk-state
docker run --rm -v helpdesk-state:/data helpdesk-agent start "Is search up?" --dry-run
docker run --rm -v helpdesk-state:/data helpdesk-agent list
```
You should see the second container list the first one's run, because state is on the volume. Then repeat without
`-v` and explain what you lose.

Read the `Dockerfile` line by line:

| Line | Reason |
|---|---|
| Copy `requirements.txt` and install before code | Code edits reuse the cached dependency layer |
| `useradd` and `USER agent` | The process cannot modify the system if something goes wrong |
| `ENV STATE_DIR=/data` | State location is configuration, not code |
| No key in any layer | Image layers can be read by anyone who has the image. Pass `-e ANTHROPIC_API_KEY` at run time |

Note that `release` run inside a container edits that container's copy of `releases.json`, which vanishes with
it. In production the release pointer belongs in a config store or in the deployment itself. SQLite on one volume
is fine for one instance; two instances on different machines need a shared database.

I wrote this Dockerfile but did not build it, so treat a build error as mine and fix it.

### Lab 4: traces (45 min)
After the Lab 1 run:
```bash
python3 -c "
import json
for line in open('state/spans.jsonl'):
    s = json.loads(line)
    print(s['name'], s['context']['trace_id'][:8], s['attributes'].get('gen_ai.usage.input_tokens', ''))"
tail -n 3 state/events.jsonl
```
```text
chat claude-sonnet-5-5 0xe96849 900
execute_tool search_runbooks 0xe96849
chat claude-sonnet-5-5 0xe96849 1150
execute_tool get_service_status 0xe96849
chat claude-sonnet-5-5 0xe96849 1400
invoke_agent helpdesk 0xe96849
execute_tool create_ticket 0x38aea8
chat claude-sonnet-5-5 0x38aea8 1650
invoke_agent helpdesk 0x38aea8
```
How to read it:
- Children print before their parent because a span is written when it **ends**.
- There are two trace ids: `start` and `approve` were separate processes. `helpdesk.run_id` joins them.
- Input grows 900, 1150, 1400, 1650: every call resends the history. (Fake numbers, real pattern.)
- The wait for approval is in no span. Measure it from `events.jsonl`: `waiting_approval` to `approval`. It is
  usually the largest part of the time a user experiences.

Task: with a real run, find the slowest span and the total input tokens, then write one sentence on what you would
change.

### Lab 5: alerts (45 min)
Start a run that needs approval, make it look old, and check:
```bash
uv run durable.py start "Checkout is returning errors, open a ticket" --dry-run
sqlite3 state/runs.db "update runs set updated = updated - 1000 where status='waiting_approval'"
python3 alerts.py; echo "exit=$?"
```
```text
runs=1 failed=0 spend=$0.0105
ALERT: 1 approval(s) waiting over 15 minutes: page on-call
exit=1
```
The four rules and why each has its shape:

| Rule | Why this threshold | What the person does |
|---|---|---|
| Failure rate above 10%, at least 5 runs | One failure in two runs is not a trend | Read the failed runs; consider rollback |
| Approval older than 15 minutes | Matches ADR 001's "no incident unnoticed for 15 minutes" | Decide it, or hand over |
| `running` for over 5 minutes | Longer than any healthy step sequence here | Resume; if it crashes again, investigate |
| Window spend above budget | Catches loops and storms | Disable, then look |

In production a scheduler runs this and pages on a non-zero exit. Also decide who is told when the **checker**
stops running: silence looks like health.

### Lab 6: rollback rehearsal, kill switch, budget (45 min)
```bash
uv run durable.py release r2-bad     # adds: "Always create a ticket, even if nobody asked for one."
uv run durable.py start "Is search up?"           # real run: does it now ask to create a ticket?
uv run durable.py release r1
uv run durable.py start "Is search up?"           # behaviour restored
uv run durable.py disable
uv run durable.py start "anything"                # refused: "send this to the on-call engineer"
uv run durable.py enable
MAX_RUN_USD=0.001 uv run durable.py start "Is search up?" --dry-run   # ends "failed": budget limit
```
The dry run ignores prompts, so only a real run shows `r2-bad` misbehaving. Time the rollback from noticing to
fixed, and write the number down. Note that runs started under `r2-bad` keep it: decide whether to deny their
approvals or let them finish. A rollback that leaves bad work in flight is half a rollback.

Also set a spend limit in the Claude Console and, if you deploy, a budget alert in your cloud. Delete the volume
(`docker volume rm helpdesk-state`) and any cloud resources when done.

### Lab 7 (optional): drive your week 2 read tools (30 min)
Create `week-07/adapter_try.py`:
```python
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent / "week-02"))
import helpdesk, tools as week2

READ_ONLY = ("search_runbooks", "get_service_status")
original = helpdesk.run_tool

def run_tool(name, tool_input, *, idempotency_key, db_path):
    if name in READ_ONLY:
        return week2.REGISTRY[name](**tool_input)
    return original(name, tool_input, idempotency_key=idempotency_key, db_path=db_path)

helpdesk.run_tool = run_tool

if __name__ == "__main__":
    import durable
    durable.main()
```
```bash
rm -rf state
uv run --with 'anthropic>=1' --with opentelemetry-sdk --with opentelemetry-exporter-otlp-proto-http \
  python adapter_try.py start "checkout errors" --dry-run
sqlite3 state/runs.db 'select content from tool_results'
```
You should see week 2's data (`"since": "12:40"`, runbook ids like `rb-checkout-errors`) where the stand-in would
have said `13:05`. Writes still go through the keyed stand-in. `resume` and `approve` must also be run through the
adapter, or they use the stand-in tools: a small example of why the tool version belongs in the release.

## Deep dive A: the same thing on Temporal
A workflow engine records each step and replays your code to rebuild state, so you stop writing checkpoints,
leases and resume logic.

| Your code (lab) | Temporal |
|---|---|
| `runs.messages` | Workflow local variables, rebuilt from event history |
| `advance()` loop | Workflow code, which must be deterministic |
| Model and tool calls | Activities, with timeouts and a retry policy |
| `approvals` table + `resume` | A signal and `wait_condition` with a timeout |
| Idempotency key | Still yours: activities can run more than once |
| Lease | Handled by the server |

```bash
uv run temporal/workflow.py selftest     # starts a throwaway server, downloaded on first use
```
Expected last line: `result: Dry run: scripted answer.`

For the UI, install the Temporal CLI, run `temporal server start-dev` (UI on http://localhost:8233), then the
`worker`, `start` and `approve` commands at the top of the file. Kill the worker mid-approval, restart it, approve:
the run continues.

Three things to notice:
- The workflow sandbox rejected `Path.resolve()` at import. Determinism rules are real constraints.
- Temporal allows 3 attempts and the SDK 3 per attempt: up to **9** API calls for one step. Set `max_retries=0` in
  the activity's client, or lower one limit.
- The history stores the full conversation each call. Long runs need history limits and payload planning, and the
  history is now a sensitive data store.

### Temporal, in more detail
**Determinism by replay.** When a worker restarts, it runs your workflow function again from the top. Each
`execute_activity` that already completed returns its recorded result instantly. So the function must take the same
path every time: no clock, no random numbers, no I/O, no environment reads that change. Those belong in activities.

**Changing code with runs in flight.** If you edit the workflow while a run waits for approval, replay may diverge
from the history and fail. Temporal offers versioning for this. Your own engine has the same problem in another
form: a new version must still be able to read old saved rows.

**Where it earns its place:** many workflow types, long timers, fan-out, and a team that will operate it. **Where
it does not:** one workflow, one approval, a team that already runs a database and nothing else.

## Deep dive B: deploying to a cloud you are allowed to use
The least surprising option for this lab is one small VM with Docker and a persistent disk: build, run with the
volume, schedule `alerts.py`. Serverless container services usually have **temporary local disks**, so there you
must move state to a managed database first. Checklist before real use:
- [ ] Secrets from a secret manager; the agent's cloud identity has no rights it does not need
- [ ] State on durable storage, backed up, with a retention period
- [ ] Outbound network limited to the API and your tools
- [ ] Budget alert set; a named owner; a teardown step

I have not tested any cloud deployment for this lab.

## Deep dive C: see traces in a viewer
Point `OTEL_EXPORTER_OTLP_ENDPOINT` at any OTLP/HTTP collector you are allowed to use and rerun. The same code
exports there instead of to the file.

## Deep dive D: changing things while runs are in flight
| Change | Danger | Safe way |
|---|---|---|
| New column in `runs` | Old rows lack it | Add with a default; never repurpose a column |
| Renamed tool | A saved `tool_use` names the old one | Keep the old name as an alias until no run refers to it |
| Stricter tool input | A saved call now fails validation | Version the tool, or accept both for a while |
| New model | May not read earlier thinking blocks | Pin per run, as the lab does |
| Model retired | Pinned runs cannot continue | Maximum run age, shorter than the retirement notice |

Exercise it: start a run, rename `create_ticket` in `helpdesk.py`, approve, and read the result. Then fix it.

Also decide **retention**. Saved conversations hold whatever users typed. How long, who can read it, and how is one
person's data deleted? Ask your data protection contact; this guide cannot answer it for your organisation.

## Worked ADR (all numbers invented for illustration)
> # ADR 007: How run state is held and recovered
> **Status:** sample. **Date:** (yours). **Owner:** (yours). **Reviewers:** platform lead, security contact.
>
> ## Context
> The help desk agent handles about 60 requests a day, expected to reach 600. A run makes 3-5 model calls
> (5-20 s of compute) but about 40% then wait for a person: median 4 minutes, worst case overnight. The service is
> deployed around twice a day. A duplicate incident ticket costs about 10 minutes of on-call time. A lost incident
> request can delay response past our 15-minute requirement.
>
> ## Requirements
> 1. No accepted request is lost by a restart or deploy.
> 2. A retry never creates a second ticket.
> 3. A person can see the state of any run within one minute.
> 4. A bad release can be withdrawn within 5 minutes.
> 5. Recovery must be operable by two engineers who did not write it.
>
> ## Options
> | | A: in memory | B: own checkpoints in a database | C: workflow engine | D: managed agent service |
> |---|---|---|---|---|
> | Meets 1 | No | Yes | Yes | Depends on the service; verify |
> | Meets 2 | No | Yes, with keys | Yes, with keys | Still needs keys in our tools |
> | New things to run | None | Database (we have one) | Engine or hosted plan | A vendor dependency |
> | Code we own | Smallest | About 250-400 lines | About 150 lines plus its rules | Least loop code |
> | Data location | Ours | Ours | Ours or vendor's | Vendor holds session history |
> | Skill needed | Low | Medium | High at first | Medium |
>
> ## Decision
> **B**, on our existing managed relational database. Idempotency key `run_id:tool_use_id` on every write tool;
> release pinned per run; a sweeper resumes expired leases at most 3 times, then pages.
>
> ## Why not the others
> A fails requirement 1 at twice-daily deploys. C is the better design if we had several long workflows; we have
> one, and nobody has operated an engine. D was not evaluated against our data rules; revisit.
>
> ## Consequences and risks
> | Risk | Mitigation | Owner |
> |---|---|---|
> | Recovery bugs, since we wrote it | Crash drill in CI, all windows | platform |
> | Slow worker writes after lease expiry | Fencing token before going past one instance | platform |
> | Stored conversations hold secrets | Redact on input, 30-day retention, restricted read | security |
> | Stale approval acted on | Approvals expire after 60 minutes, then re-check status | help desk |
> | Ticket system ignores keys | Confirm in writing; else search before create | platform |
>
> ## Evidence (invented)
> Crash drill 3/3 pass; with a random key, 1 duplicate in 3. Rollback rehearsal 90 seconds.
>
> ## Revisit if
> We add a second long-running workflow, have more than one stuck-run incident a month, need fan-out or timers, or
> the company adopts a workflow engine.

A weak ADR says "we chose a database because it is simple". This one names requirements, shows what each option
fails, admits what is unbuilt, and says what would reverse it.

## Exercises
1. A crash happens after the ticket is created but before the result is saved, and the ticket system ignores your
   key. What do you do?
2. Why pin the release to the run?
3. The lease is 30 s and a model call takes 45 s. What happens?
4. A tool call returns "unknown service 'payments'". Retry, tell the model, or stop?
5. A run waited three days for approval. What should happen before acting?
6. Temporal allows 3 activity attempts and the SDK makes 1 try plus 2 retries. Worst-case API calls for one step?
   With a third layer retrying the whole request 3 times?
7. Why is the effect run *before* the ledger write?
8. One assistant turn asks for two tickets. One is approved, one denied. What must the next user turn contain?
9. 0.5% of runs crash in window A, at $0.015 per call, 18,000 runs a month. How much spend is missing from your
   own meter?
10. Your colleague proposes a cache of model replies keyed by the request text, to make resume free. Good idea?
11. The kill switch is a row in the same database as the runs. When does that fail you?

<details><summary>Answers</summary>

1. Do not retry blindly. Mark the outcome unknown, search the ticket system for a recent match, and if unsure ask a
   person. Better: put the key in the ticket body so it can be searched, or change the receiver.
2. Otherwise a run could get its first half from one prompt and its second from another, which nobody tested. A
   model change also means the new model may not read the old model's thinking blocks.
3. A second worker may claim the run and call the model too: double cost and possibly diverging histories. Use a
   longer lease or renew it with a heartbeat, plus fencing.
4. Tell the model (`is_error`). Retrying the same input cannot work.
5. Expire old approvals and re-check the facts: the service may have recovered, or someone may have filed it.
6. 3 × 3 = 9. With the third layer, 27.
7. If you record first and crash, the record claims an effect that never happened, and nothing will retry it.
8. Two `tool_result` blocks in one message, one per `tool_use_id`: the successful one, and one with `is_error` and
   the denial. Leaving one out makes the next request invalid.
9. 18,000 × 0.005 × $0.015 = $1.35. Small here, but it grows with a crash loop, which is when you need the figure.
10. Not as stated. Identical text from two users or two times should not necessarily get the same answer, and the
    cache becomes another store of sensitive data. Saving the reply **per run** is what you already do.
11. When the database is what is broken. Keep a second way to stop: revoke the agent's credentials to the ticket
    system, or stop the service.
</details>

## Common failures and fixes

| Symptom | Likely cause | How to confirm | Fix |
|---|---|---|---|
| `another worker holds this run` | A dead process left a lease | `select lease_until from runs` | Wait up to 300 s, then `resume` |
| Run stays `running` forever | Unhandled API error ended the process | Traceback in logs; `alerts.py` | `resume`; add a sweeper |
| 400 about `tool_use` without `tool_result` | A turn was saved half-done | Print `messages` | Save the assistant turn and all results as shown |
| 400 after editing saved history | A content block was changed or dropped | Compare with the reply | Store blocks unchanged |
| Two tickets | Key not derived from saved data | Look at `key` in `tickets.db` | `run_id:tool_use_id` |
| `database is locked` | Long write by another process | Count writers | Short transactions; move to a server database |
| Old runs fail after a deploy | Tool or column changed under them | Resume an old run in staging | Deep dive D |
| Approve says "not waiting" | Already decided, or run failed | `show RUN_ID` | Read status first |
| Alerts never fire | Scheduler not running the check | Cause one on purpose | Alert on missing heartbeat too |
| No `spans.jsonl` | OpenTelemetry not installed (`python3` instead of `uv run`) | Import error is swallowed by design | Use `uv run` |
| `cannot connect to the Docker daemon` | Docker not running | `docker info` | Start Docker Desktop |
| Temporal `RestrictedWorkflowAccessError` | Non-deterministic call in workflow code | Traceback names the call | Move it into an activity |

## Self-check rubric

| | Not yet | Good | Strong |
|---|---|---|---|
| Recovery | Restart loses runs | All three crash windows pass | Plus approval expiry and a sweeper |
| Effects | Retries may duplicate | Key per tool call | You can name the remaining duplicate risks |
| Observability | Print statements | One trace per step, run id joins them | Alerts tested by causing them |
| Rollback | Edit the prompt live | Pointer change, rehearsed and timed | Gated by week 6 evals both ways |

## Reading, distilled
Read, then answer in your notes without looking back.

**[Temporal docs](https://docs.temporal.io)** (workflows, activities, retry policies, and
[message passing](https://docs.temporal.io/develop/python/workflows/message-passing)). The idea to take: durable
execution means recorded history plus deterministic replay; side effects live in activities that may run more than
once; signals deliver outside input to a waiting workflow and queries read its state.
- Which lines of `temporal/workflow.py` would break replay if moved out of an activity?
- What does the activity timeout protect against that the retry policy does not?
- What is stored in history here, and who should be able to read it?

**[OpenTelemetry GenAI conventions](https://github.com/open-telemetry/semantic-conventions-genai)** (inference,
agent and execute-tool spans). The idea to take: shared names let any backend read your traces; the conventions are
marked Development; prompt and output content is something you opt into, not a default you should accept.
- Which attributes does the lab set, and which recommended ones does it omit?
- Why does `input_tokens` in the convention differ from the API field of the same name?

**[OpenTelemetry docs](https://opentelemetry.io/docs/)** (traces, context propagation, the collector). The idea to
take: a trace is one operation's tree of spans; anything crossing a process needs context passed along; a collector
lets you filter and redact centrally.
- How would you join the `start` and `approve` traces properly, rather than by a run id attribute?

## Vocabulary
**Checkpoint:** saved state you can restart from. **Idempotent:** doing it twice has the effect of once.
**Lease:** time-limited ownership. **Fencing token:** a number that lets storage reject a stale owner. **Release:**
a versioned bundle of model, prompt, tools and settings. **Kill switch:** a way to stop the agent without deploying.

## Bridge to week 8
You now record tokens and cost per step. Next week you turn that into cost per **completed** task, and find out
what gives way at ten times the load. Keep `state/events.jsonl`: it is your first cost data.
