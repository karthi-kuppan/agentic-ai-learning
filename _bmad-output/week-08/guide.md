# Week 8 detailed guide: scale and cost

Prices and limits were checked on 2026-12-20 for the Claude API (first party, global routing). Other platforms
differ. All workload numbers are invented.

## What you will be able to do
- Work out cost per completed task and show every assumption.
- Use prompt caching and confirm from the usage fields that it works.
- Choose a model and effort per route using your own results.
- Name the first limit you hit at ten times the load, and what you will do about it.

## Schedule (core path, about 7.5 hours)

| Hour | Do | Output you keep |
|---|---|---|
| 0:00-1:00 | Concepts 1-2 and the worked cost table; redo it by hand | Your own per-task estimate, before measuring |
| 1:00-1:45 | Concepts 3-5 | A one-paragraph degradation plan |
| 1:45-2:15 | "Reading, distilled" | Answers |
| 2:15-3:15 | Code walkthrough and Lab 1 | Baseline table |
| 3:15-4:15 | Lab 2: caching, then break it | Hit rate with and without the break |
| 4:15-5:15 | Lab 3: effort, smaller model, routing | Filled comparison table |
| 5:15-6:00 | Lab 4: ten times the load | First limit, with numbers |
| 6:00-6:30 | Lab 5: retries | |
| 6:30-7:30 | ADR 008, exercises, rubric | `adr-008.md` |

Optional: deep dives A (batch), B (latency), C (load testing), D (tokens before you send), E (cost controls in code).
If money is tight, do Lab 1 once with `--repeat 1` and do the rest on paper from those rows.

## Concept 1: the unit that matters
`cost per completed task = all spend (including failures and retries) / tasks completed correctly`

A cheap model that fails 30% of the time, and sends those to a person, can cost more than an expensive one.

Price per million tokens:

| Model | Input | 5-min cache write | Cache read | Output |
|---|---|---|---|---|
| `claude-haiku-5-5` (prompts up to 100K) | $0.10 | $0.125 | $0.01 | $0.50 |
| `claude-sonnet-5-5` | $2.00 | $2.50 | $0.10 | $10.00 |
| `claude-opus-5-5` | $4.00 | $5.00 | $0.20 | $20.00 |

Worked example (Sonnet 5.5, 4 calls per task, 3,000 input and 300 output tokens per call):
`4 × (3,000 × 2 + 300 × 10) / 1,000,000 = $0.036`.

Agent loops resend the whole conversation on every call, so input grows each step and total input grows roughly
with the **square** of the step count. Fewer steps and smaller tool results often save more than a cheaper model.

### Counting what goes into a task
Every call pays for everything sent: tool definitions, system prompt, the whole conversation so far, and then the
reply. Here is one four-call task with a 1,500-token stable prefix (tools plus system), a 500-token request and 500
tokens added per step (illustrative round numbers):

| Call | Prefix | Conversation | Total input | Output |
|---|---|---|---|---|
| 1 | 1,500 | 500 | 2,000 | 300 |
| 2 | 1,500 | 1,000 | 2,500 | 300 |
| 3 | 1,500 | 1,500 | 3,000 | 300 |
| 4 | 1,500 | 2,000 | 3,500 | 300 |
| **Sum** | 6,000 | 5,000 | **11,000** | **1,200** |

On Sonnet 5.5 without caching: input `11,000 × $2 / 1M = $0.022`, output `1,200 × $10 / 1M = $0.012`, total
**$0.034**. Input is about two thirds, and more than half of it is the same prefix sent four times.

Now let each task be eight calls instead of four: input becomes `8 × 1,500 + 500 × (1+…+8) = 30,000` tokens, 2.7
times as much for twice the steps. This is why a tool that returns one useful line beats one that returns a page,
and why giving the model the obvious facts up front can be cheaper than letting it fetch them.

### What belongs in the numerator
- Failed and abandoned runs
- SDK retries that reached the model, and your own retries
- Judge and router calls (a routing call on every request is not free, even on a small model)
- Cache writes, not only reads
- Human time: approvals, corrections, triage of wrong answers

**Counter-example.** A team reports "we cut cost per request by 60%" after moving to a smaller model. Requests per
task rose from 4 to 7, and one task in five now needs a person. Cost per completed task went **up**. The unit was
wrong, not the arithmetic.

**Second counter-example.** "Average cost is $0.03" hides that 2% of runs loop to the step limit and cost $0.30
each. Those 2% are a sixth of the bill: `0.02 × 0.30 = 0.006` of an average `0.98 × 0.03 + 0.006 = 0.0354`.
Always look at the distribution and the most expensive ten runs.

## Concept 2: prompt caching
The cache matches an exact **prefix**, in the order tools → system → messages. Change one byte and everything
after it is missed.

```text
[tools][system + handbook]▲[task][reply][tool result]▲
└──── stable, shared ─────┘└── grows within one task ──┘
```
The lab sets one breakpoint (▲) on the system block, shared across tasks, and top-level automatic caching, which
follows the growing conversation.

Rules to remember:
- Minimum cacheable length is 512 tokens on the 5.5 models. Shorter prompts are silently not cached.
- Default lifetime 5 minutes, refreshed on use. A 1-hour option costs 2× input to write.
- A write costs 1.25× input; a read costs 0.05× on Sonnet and Opus 5.5, 0.1× on Haiku 5.5. So a 5-minute entry
  pays for itself after one read.
- Caches are per model. Routing between models splits your cache.
- Changing tools, and on some models thinking or effort settings, invalidates it.
- A new entry is usable only once the first response has started, so do not fire identical requests in parallel
  and expect hits.
- Verify with `usage.cache_read_input_tokens`. Zero on repeated requests means something is varying: a timestamp,
  a user name, unsorted JSON, a changing tool list.

### Caching, worked through the same task
Assume another task already warmed the prefix. One breakpoint sits on the system block and one follows the newest
message:

| Call | Read from cache | Written to cache |
|---|---|---|
| 1 | 1,500 | 500 |
| 2 | 2,000 | 500 |
| 3 | 2,500 | 500 |
| 4 | 3,000 | 500 |
| **Sum** | **9,000** | **2,000** |

Input cost: `9,000 × $0.10 + 2,000 × $2.50 = $5,900 per million`, so **$0.0059** against $0.022, about 73% less.
Output is unchanged at $0.012, so the task goes from $0.034 to about **$0.018**, and output is now the larger part.
The next lever is therefore shorter replies and lower effort, not more caching.

If no task had warmed the prefix (quiet hours, more than 5 minutes apart), call 1 writes 2,000 tokens and reads
none, adding about $0.0036. **Traffic pattern changes your cost.** At 60 tasks a day, one every few minutes in
working hours, expect many cold starts; at 600, few. A 1-hour lifetime writes at 2× but survives the gaps.

### Counter-examples: caching that does not help

| Situation | Why |
|---|---|
| `system=f"Today is {now}. ..."` | The prefix differs every time. Put changing facts in the latest user message |
| Tool list built from a set or unordered query | Order changes, so the first bytes change |
| Per-user name or groups in the system prompt | One cache per user. Keep identity out of the shared prefix |
| 300-token system prompt, no tools | Below the 512-token minimum, silently |
| One-off requests with a long unique document | You pay the write premium and never read |
| A long turn adding more than 20 content blocks | The lookback may miss the previous entry; add a breakpoint |
| Ten identical requests fired at once, cold | None can read an entry that does not exist yet |

Privacy note: caching does not change who can see what inside your application. Do not treat "it is cached" as a
reason to put restricted runbook text into a prefix shared by users who may not read it.

## Concept 3: limits and what hitting them looks like
Start-tier figures for `claude-sonnet-5-5`: 4,000 requests, 2,000,000 input tokens and 400,000 output tokens per
minute; $500 monthly spend cap. Read your own in the Console: new organisations may start lower.

| You see | Meaning | Do |
|---|---|---|
| 429 with `retry-after` | Rate limit | Wait at least that long; add jitter |
| 429, `ramp_limit_exceeded` | Traffic rose too fast | Hold, then increase gradually |
| 429, `enforced_spend_limit_reached`, no `retry-after` | Tier spend cap | Retrying cannot help; degrade and raise the limit |
| 400, "reached your specified API usage limits" | Your own spend limit | Same: degrade, then decide whether to raise it |
| 529 | Service overloaded | Back off |

Cache reads do not count toward the input-token rate limit, so caching also buys throughput.

"Degrade" for this help desk means: send the question to the on-call engineer. Decide that before you need it.

## Concept 4: choosing a model and effort
Treat each (model, effort) pair as a candidate and test it on your tasks. Do not argue from the price list.

1. Start with a capable model and make the task pass.
2. Lower effort. Re-run.
3. Try a smaller model on the same tasks. Re-run, and **read the failures**: a small model that fails only by
   over-filing tickets is a different risk from one that misses incidents.
4. Only then consider routing.

Count errors by their harm, not only their number:

| Error | Harm in this help desk |
|---|---|
| Missed incident | Serious, can break the 15-minute requirement |
| False incident | On-call interruption |
| Wrong queue otherwise | Hours of delay |
| Ticket nobody asked for | A few minutes of triage, and approval fatigue |

A variant with a higher overall score but one missed incident should lose. Write that rule down **before** you see
the results, or you will be tempted to move it.

**How sure can you be?** With 7 of 10 correct, a 95% interval for the true rate is roughly 40% to 89%. With 27 of
30, roughly 74% to 97%. With zero failures in 30, the true failure rate could still be about 10%. Ten tasks catch a
broken variant; they cannot rank two good ones. `--repeat` tells you how much the same task varies, but it does not
add new tasks.

**Routing has a price.** Two caches, two sets of evals, a router to maintain, and a new failure: a hard request
sent to the small model. Route only if the saving at your volume pays for that.

## Concept 5: throughput, queues and degrading gracefully
**Little's law:** `runs in progress = arrival rate × time each takes`. At 30 calls a minute and 5 s a call, about
`0.5 × 5 = 2.5` calls are in flight. At a burst of 100 requests at once, you need admission control, or you will
create your own 429s.

```mermaid
flowchart LR
  A[Requests] --> Q[Queue] --> W[N workers<br/>fixed concurrency] --> M[Model API]
  W -->|429 retry-after| Q
  W -->|spend cap or outage| H[On-call engineer]
```

Controls, from cheapest: a concurrency limit; a per-user request limit; a priority lane so that anything that looks
like an incident goes first; a maximum queue age after which the request goes to a person.

Write the degradation plan now:

| Trigger | Behaviour | Who is told |
|---|---|---|
| Rate limited for over 60 s | New requests go to on-call with a note | help desk channel |
| Spend at 80% of the cap | Alert; non-urgent work paused | owner |
| Spend cap reached | Agent disabled; manual triage | owner and on-call |
| Model unavailable | Keyword incident rules still page (ADR 001) | on-call |

## Code walkthrough: `measure.py`
**Variants** are dictionaries: model, caching, effort, routing. Add one by adding a line; change one thing per
variant so that a difference has one explanation.

**The breakpoints** live in `week-07/helpdesk.py`:
```python
if cache:
    params["system"][0]["cache_control"] = {"type": "ephemeral"}   # stable, shared across tasks
    params["cache_control"] = {"type": "ephemeral"}                # follows the conversation
```

**The handbook** pads the system prompt with realistic policy, repeated three times. The repetition is a lab
device to make the prefix large enough to see; do not do it in a real prompt.

**The grader** is one comparison: `r["queues"] == expected`. It ignores priority, summary quality and whether the
answer was right. A ticket in the right queue with a useless summary passes. Extend it, or use your week 6 grader.

**The meter** prices each reply with `cost_usd`, using the model that **answered** (a refusal fallback can change
it). Two limitations: a task that raises an exception is recorded with cost 0 although earlier calls were billed,
and prices are constants in `helpdesk.py` that you must keep current. Reconcile with the Console.

**Budget guard.** `--max-usd` is checked before each task, so one task can overshoot. It exits without writing the
CSV: raise the limit rather than lose a long run, or improve the script to save as it goes.

## Labs
Work in `week-08/`. It imports `../week-07/helpdesk.py`.

Files: `tasks.jsonl` (10 tasks with the expected ticket queue), `measure.py`, `capacity.py`, `ratelimit_sim.py`.

### Lab 1: baseline (60 min)
First read `tasks.jsonl`. Predict which two tasks a model is most likely to get wrong, and write them down.
```bash
uv run measure.py --dry-run
```
Dry-run output looks like this. **The numbers are invented by the fake model** (so all variants "complete" the
same tasks and nothing is cached); it only proves the script runs.
```text
| Variant | Completed | USD per completed task | Median s | p95 s | Calls/task | Input from cache |
| baseline   | 7/10 | 0.01579 | 0.07 | 0.10 | 3.1 | 0% |
| cached     | 7/10 | 0.01579 | 0.07 | 0.10 | 3.1 | 0% |
| small      | 7/10 | 0.00079 | 0.07 | 0.10 | 3.1 | 0% |
| routed     | 7/10 | 0.00914 | 0.07 | 0.10 | 3.1 | 0% |
```
Then a real, billed baseline. My guess is under $1; `--max-usd` stops it:
```bash
uv run measure.py --variants baseline --repeat 3 --max-usd 1.00
```
Read the columns in this order: **Completed** (is it usable at all), **USD per completed task**, **p95** (what the
unlucky user waits), **Calls/task** (your loop's efficiency), **Input from cache**.

Then open the CSV. For each row with `ok` false, decide which of these it is:

| Cause | Fix |
|---|---|
| Model was wrong | Prompt, tool description or model |
| Expected answer is debatable | Fix the task, and record why |
| Tool gave poor results | Fix the tool (runbook search here is crude) |
| Run hit the step limit or errored | Read the trace; fix the loop |

Also sort by `cost` and read the most expensive row.

### Lab 2: caching (60 min)
```bash
uv run measure.py --variants baseline,cached --repeat 3 --max-usd 2.00
```
You should see "Input from cache" clearly above 0% for `cached`, lower cost, and similar completion. In the CSV,
compare `cache_read_input_tokens` and `cache_creation_input_tokens` for the first task and a later one.

Before running, predict the saving with the worked table above and your Lab 1 token counts. A large gap between
prediction and result means you misunderstand something; find it.

Then break it on purpose: in `run_task`, change `system=SYSTEM` to `system=f"Time: {time.time()}\n{SYSTEM}"`,
rerun, and watch the hit rate and cost. The conversation breakpoint no longer survives between tasks or calls, so
you pay write premiums for nothing. Undo it.

### Lab 3: effort, smaller model, routing (60 min)
```bash
uv run measure.py --variants cached,cached-low,small,routed --repeat 3 --max-usd 2.00
```
Fill in:

| Variant | Completed | USD/completed task | p95 s | Missed incidents | Which tasks failed | Keep? |
|---|---|---|---|---|---|---|
| | | | | | | |

The router is a word list on purpose: you can read it and test it.
```python
RISKY = ("error", "payment", "users", "leak", "security", "slow", "data", "orders", "down")
```
Add this task and run `routed`:
```json
{"id": "t11", "task": "checkout is broken, please file it", "ticket_queue": "incidents", "hard": true}
```
"broken" is not in the list, so it goes to the small model. Adding the word fixes this case, not the problem. A
safer default is the reverse: everything goes to the large model unless it clearly matches an easy pattern. Rewrite
`pick_model` that way and compare the saving you give up.

### Lab 4: ten times the load (45 min)
```bash
python3 capacity.py                                 # 10x, no caching
python3 capacity.py --uncached-in 800 --cached-in 2200
python3 capacity.py --scale 1
```
Expected for the first:
```text
limit                                       need          have    used
approver hours per day                       6.0           2.0    300%  <-- over
monthly spend USD (30 days)                648.0         500.0    130%  <-- over
uncached input tokens per minute        90,000.0   2,000,000.0      4%
output tokens per minute                 9,000.0     400,000.0      2%
requests per minute (peak)                  30.0       4,000.0      1%
```
Check one row by hand: 600 tasks × 40% tickets × 1.5 minutes ÷ 60 = 6 hours of approvals a day.

The lesson: at this size the first limit is **people**, then money. API rate limits are far off. Caching brings
spend to $347 but does nothing for approvals. Options for approvals: auto-approve low-priority non-incident
tickets (with an audit sample), batch them, or give each queue its own approver. Each changes your risk, so it
belongs in an ADR, not a config tweak.

Now find where the API does become the limit: try `--scale 100`, then `--scale 1000`. Which row overtakes which?
Then replace the assumptions with your measured tokens and calls, and mark which are still guesses. Vary each
guess by half and double; the one that moves the answer most is the one to measure next.

Ramp limits are not in this model: a launch that jumps from nothing to peak can get 429s while every row looks
fine. Plan a gradual rollout.

### Lab 5: retry behaviour (30 min)
```bash
python3 ratelimit_sim.py
```
Expected:
```text
strategy                served  gave up  attempts  last served s
immediate                   10       90       820            0.0
retry-after                 15       85       795            1.0
retry-after+jitter         100        0       536           26.7
```
100 clients arrive at once against a bucket of 10 that refills 5 a second. Obeying `retry-after` alone fails
because they all come back together. Jitter spreads them, and serves everyone with fewer attempts. The price is
that the last one waits 27 seconds: decide whether a person at a help desk would rather wait or be passed to
on-call.

Change `CLIENTS` to 20 and 500 and the retry limit from 8 to 3. When does jitter stop being enough? That is where
a queue belongs. The SDK already backs off and honours `retry-after`; do not replace it with a tight loop.

## Deep dive A: batch
The Message Batches API is 50% cheaper and asynchronous. Good for nightly re-runs of evals or re-labelling old
questions; not for someone waiting in chat. It fits single calls, not a tool loop that needs each result before the
next step.

Sketch for the eval re-run: build one request per case with a `custom_id` equal to the case id, submit with
`client.messages.batches.create(requests=[...])`, poll until `processing_status` is `"ended"`, and match results by
`custom_id` because they arrive in any order. Server-side fallbacks are not accepted in batches.

## Deep dive B: latency
Measure where time goes first (your week 7 spans). Levers, roughly in order: fewer steps (give the model the
service status up front), parallel tool calls, smaller tool results, streaming so people see progress, lower
effort, a faster model. Re-run evals after each.

## Deep dive C: a real load test
Only against your own deployment, with the model faked or a strict budget. Ramp up gradually. Watch queue length
and approval backlog, not only error rate.

## Deep dive D: know the tokens before you send
`client.messages.count_tokens(model=..., system=..., tools=..., messages=...)` returns the input count without
running the model. Use it to size a prefix against the caching minimum, to reject an oversized tool result, and to
compare two versions of a prompt. Do not use another vendor's tokenizer: counts differ, and models from 4.7 on
produce about 30% more tokens than older ones for the same text.

## Deep dive E: cost controls in code, in layers
| Layer | Control | Fails when |
|---|---|---|
| Request | `max_tokens`, effort | Set so low that answers are truncated and retried |
| Run | Step and money limits (week 7) | Many small runs |
| User or team | Request quota | Shared service accounts |
| Workspace | Workspace spend and rate limits | One workspace shared by everything |
| Organisation | Spend limit and alerts | Reached: everything stops at once |

Put development and production in separate workspaces so an experiment cannot spend the production budget.

## Worked ADR (all numbers invented for illustration)
> # ADR 008: Which optimisations are worth their complexity
> **Status:** sample. **Date:** (yours). **Owner:** (yours).
>
> ## Context
> 600 tasks a day expected within a year, 60 now. Measured on 120 tasks (invented): baseline $0.036 per attempted
> task, 92% completed, p95 11 s, 4 calls per task. Start-tier spend cap $500 a month.
>
> ## Decision rules, agreed before testing
> No variant may miss an incident in the incident set. Completion may fall by at most 2 points. p95 under 15 s.
>
> ## Options
> | Option | USD/completed | Completion | Missed incidents | p95 | Monthly at 600/day | Added complexity |
> |---|---|---|---|---|---|---|
> | Baseline | 0.039 | 92% | 0 | 11 s | $648 | none |
> | Caching | 0.021 | 92% | 0 | 10 s | $347 | stable-prefix discipline |
> | Caching + low effort | 0.017 | 90% | 0 | 8 s | $275 | low |
> | Caching + routing | 0.013 | 87% | 1 | 9 s | $205 | router, two caches, two eval runs |
>
> ## Decision
> Adopt caching. Keep effort as it is for now: low effort saves about $70 a month and costs 2 points, at the edge
> of our rule, on a sample too small to tell 92% from 90%. Reject routing: it breaks the incident rule.
>
> ## Including people
> Routing would save about $140 a month over caching alone. Its 5 extra failures per 100 tasks would be about
> 30 extra triages a day at 600, far more expensive than the saving.
>
> ## Consequences
> A test fails the build if two consecutive requests do not share a prefix. Cache hit rate is added to the alerts.
> Approval capacity (6 hours a day needed, 2 available) is **not solved** by this ADR and gets its own decision.
>
> ## Revisit if
> Volume passes 5,000 a day, prices change, hit rate falls below 50%, or a smaller model meets the rules on 300
> cases.

## Exercises
1. A 5,000-token stable prefix is used by 100 Sonnet 5.5 requests within 5 minutes of each other. Input cost of
   the prefix with and without caching?
2. Your cache hit rate dropped to zero after a release. Name three suspects.
3. Model A: $0.02 per attempt, 95% correct. Model B: $0.004, 70% correct. A failure costs $1 of engineer time.
   Which is cheaper?
4. Why can lower effort save more than a smaller model in an agent loop?
5. A task has 6 calls: prefix 2,000, request 500, 500 added per step, 200 output per call. Sonnet 5.5, no cache.
   What does it cost?
6. A 3,000-token prefix is requested once every 10 minutes. 5-minute cache, 1-hour cache, or none?
7. You get a 429 with no `retry-after`. What are you looking at, and what do you do?
8. 5,000 input tokens a call of which 4,000 are cache reads, 40 calls a minute. What counts against the
   input-token rate limit?
9. A colleague says p95 improved from 12 s to 9 s on 10 tasks. Convinced?
10. Approvals need 6 hours a day and you have 2. Give two options and the risk of each.

<details><summary>Answers</summary>

1. Without: 100 × 5,000 × $2/M = $1.00. With: one write 5,000 × $2.50/M = $0.0125, plus 99 × 5,000 × $0.10/M =
   $0.0495; total about $0.062.
2. A timestamp or id in the system prompt; tools reordered or changed; model or settings changed; also the prefix
   fell below the minimum.
3. A: 0.02 + 0.05 × 1 = $0.07. B: 0.004 + 0.30 × 1 = $0.304. A, by a wide margin.
4. It can mean fewer tool calls and shorter replies, and every avoided step avoids resending the conversation. You
   keep one cache. Measure it; it is not guaranteed.
5. Input 6 × 2,000 + 500 × 21 = 22,500 tokens = $0.045. Output 1,200 = $0.012. Total $0.057.
6. 5-minute never hits: you pay 1.25× each time, worse than none. 1-hour: each use refreshes it, so you write
   once at 2× and then read at 0.05×. Six requests cost about 2.25 units against 6 uncached. Use 1-hour.
7. Probably a spend cap (`enforced_spend_limit_reached`). Retrying cannot help: degrade to people, tell the owner.
8. Only the 1,000 uncached and cache-write tokens: 40,000 a minute.
9. No. On 10 tasks the p95 is essentially one or two requests. Use more samples and look at the distribution.
10. Auto-approve low-priority non-incidents (wrong tickets reach queues unreviewed); add approvers per queue (slower
    hand-offs, inconsistent standards). Raising the bar for creating tickets risks missing real ones.
</details>

## Common failures and fixes

| Symptom | Likely cause | How to confirm | Fix |
|---|---|---|---|
| Cache read always 0 | Prefix varies or too short | Diff two requests byte for byte | Freeze the prefix |
| Reads fine in tests, 0 in production | Traffic more than 5 minutes apart | Timestamps of requests | 1-hour lifetime |
| Cost up after adding caching | Writes never reused | Writes high, reads low | Move or remove the breakpoint |
| Cost up after "optimising" | More retries or steps | Calls per task | Compare per completed task |
| Cheap variant "wins" but users complain | Grader too lenient | Read passing answers | Grade summary and priority too |
| Answers cut off | `max_tokens` too low for the effort | `stop_reason == "max_tokens"` | Raise it |
| 429s at low volume | Burst or ramp limit | Error code | Queue and ramp up |
| Meter disagrees with the bill | Failed runs uncounted, stale prices | Compare with Console usage | Count every call; update prices |
| Variants look identical | Dry run | Command line | Run real calls |
| Script stops: budget reached | `--max-usd` too low | Message | Raise it deliberately or cut `--repeat` |
| Results swing between runs | Small sample | Repeat | More tasks; report ranges |

## Self-check rubric

| | Not yet | Good | Strong |
|---|---|---|---|
| Estimate | A single number | Assumptions shown, peak and average | Measured inputs, sensitivity to the biggest one |
| Optimising | Changed several things at once | One change, evals re-run | Kept and rejected options recorded |
| Limits | "We will scale" | First limit named with numbers | Degradation path tested |

## Reading, distilled

**[Prompt caching](https://platform.claude.com/docs/en/build-with-claude/prompt-caching).** The idea to take: an
exact-prefix match, written only at breakpoints, found by looking back at most 20 blocks, expiring after 5 minutes
unless refreshed or extended.
- Which changes in your agent would invalidate tools, system and messages respectively?
- Where would you put breakpoints if runbook text were in the system prompt and updated daily?

**[Pricing](https://platform.claude.com/docs/en/about-claude/pricing).** The idea to take: output costs five times
input; cache reads are a small fraction; batch halves both; some models price long prompts higher.
- What is your most expensive token category today?
- Which of your calls could wait and be batched?

**[Rate limits](https://platform.claude.com/docs/en/api/rate-limits).** The idea to take: a token bucket per model
class, separate ramp limits, separate spend limits with different error shapes.
- Which of your limits is per organisation, so that another team can use it up?
- How would your code tell a rate limit from a spend cap?

## Bridge to week 9
Multiple agents multiply tokens. Carry this week's measure, cost per completed task, into next week's comparison.
