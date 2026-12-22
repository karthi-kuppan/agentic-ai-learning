# Week 11 guide: the enterprise view

Companion to [README.md](README.md). All organisations, prices and volumes are made up.
Sources checked 2026-12-20.

## Outcomes
By Sunday you can:
1. Draw a reference architecture and explain why each box exists.
2. Compare build and buy with weighted criteria and an exit plan.
3. Show value and cost with assumptions, sensitivity and an honest verdict.
4. Propose team guardrails and an adoption plan with stop criteria.
5. Explain it to a non-technical leader in five minutes.

## Schedule
| Session | Hours | Do | Done when |
|---|---|---|---|
| 1 | 1.0 | Lessons 1-2; skim one cloud's guidance | Notes on three patterns |
| 2 | 1.0 | Read your employer's cloud guidance | Mapping table filled |
| 3 | 1.0 | Lab 1: reference architecture | Diagram and capability owners |
| 4 | 1.0 | Lab 2: build vs. buy | Scored table and exit plan |
| 5 | 1.0 | Lab 3: value and cost | Sensitivity table and verdict |
| 6 | 1.0 | Lab 4: guardrails and adoption | One-page proposal |
| 7 | 1.0 | ADR 011, five-minute pitch | ADR saved as `adr-011.md` |

Core total: 7 h.

## Lesson 1: From one agent to a capability
The first team builds an agent. The third team builds the same gateway, logging and approval flow again. An enterprise architecture decides what is **shared** and what each team **owns**.

| Usually shared (platform) | Usually owned by the team |
|---|---|
| Model access, keys, budgets, rate limits | Prompts and workflow |
| Identity and permission propagation | Tools for their own domain |
| Tracing, audit log, cost reporting | Test cases and pass marks |
| Approved tool and MCP server registry | On-call and incident ownership |
| Kill switch, policy checks | User feedback and improvement |

Do not build the platform first. Extract it after two real uses, when you know what repeats.

## Lesson 2: Reference architecture

```mermaid
flowchart TB
  subgraph Channels
    C[Chat channel / CLI / portal]
  end
  subgraph Apps[Team applications]
    A[Orchestrator: workflow or agent]
    H[Human approval]
  end
  subgraph Platform[Shared platform]
    I[Identity and permissions]
    G[Model gateway<br/>routing, limits, budget, redaction]
    TG[Tool gateway<br/>MCP registry, policy]
    O[Traces, audit, cost]
    E[Eval service and release gate]
  end
  subgraph External
    M[Model providers]
    S[(Knowledge stores)]
    X[Systems of record: tickets, status]
  end
  C --> I --> A
  A --> G --> M
  A --> TG --> X
  TG --> S
  A --> H --> TG
  G --> O
  TG --> O
  A --> O
  E -->|gates releases| A
```

| Box | Job | Without it | Smallest version |
|---|---|---|---|
| Model gateway | One door to models | Keys everywhere, no spend view | A shared client library |
| Tool gateway | Check and log every action | Each agent invents permissions | `guard.py` as a package |
| Identity | Act as the asker | Confused deputy | Pass verified groups in code |
| Traces and audit | Explain what happened | No debugging, no accountability | Structured logs with a run id |
| Eval service | Block regressions | Changes ship on a hunch | A CI job |
| Approval | Human control of writes | Silent side effects | A button in the channel |

**Agents are not the default.** Order of preference: a form or script; one model call; a fixed workflow; a single agent; several agents.

### When to say no
- Steps are known and stable: write a workflow or plain code.
- A wrong answer is costly and cannot be checked or undone.
- Nobody will own the evals and review.
- Volume is too low to repay upkeep (see lab 3).

### Mapping to clouds
Read your employer's column; confirm names, as services are renamed often.

| Source | What it gives you |
|---|---|
| [Google Cloud: agentic AI guides](https://docs.cloud.google.com/architecture/agentic-ai-overview), [design patterns](https://docs.cloud.google.com/architecture/choose-design-pattern-agentic-ai-system) | Pattern choice from single agent to coordinator and swarm |
| [AWS: Agentic AI Lens](https://docs.aws.amazon.com/wellarchitected/latest/agentic-ai-lens/agentic-ai-lens.html) | Well-Architected review questions across six pillars |
| [Azure: agent orchestration patterns](https://learn.microsoft.com/en-us/azure/architecture/ai-ml/guide/ai-agent-design-patterns) | Direct call, single agent, then sequential, concurrent, group chat, handoff, magentic |

Fill in:
| Capability | Our cloud service | Already approved? | Gap | Owner |
|---|---|---|---|---|

## Hour-by-hour walkthrough
**Session 1:** 20 min lessons 1-2; 30 min one cloud's pattern guide, noting for each pattern when it is chosen and what it costs; 10 min pick the pattern for your help desk and write one sentence against the next more complex one.
**Session 2:** search your employer's documentation for model hosting, agent runtime, identity, logging and approved services. Mark each Approved, Restricted or Unknown. "Unknown" is a question for an owner, not a yes.
**Session 3:** 25 min diagram, 20 min capability table, 15 min trace one request.
**Session 4:** 10 min knock-outs, 10 min weights, 25 min scoring, 15 min flip test.
**Session 5:** 10 min run the model, 25 min replace inputs, 25 min write the verdict.
**Session 6:** 30 min guardrails, 30 min proposal.
**Session 7:** 30 min ADR, 30 min pitch aloud twice.

## Lesson 3: Choosing a pattern, with counter-examples
| Task | Choose | Not this, because |
|---|---|---|
| "Route a question to 4 queues" | Fixed workflow | An agent adds variance to steps you already know |
| "Why is checkout failing?" | Single agent, read tools | A workflow cannot foresee which check comes next |
| "Draft a fix and have it checked" | Generator and reviewer | One call gives no independent check, but test that the reviewer finds anything |
| "Investigate 5 services at once" | Parallel workers | A sequence wastes time; skip if latency does not matter |
| "Handle any engineering request" | Narrow the scope | No pattern rescues an undefined task |

**Counter-example.** A team builds a coordinator with four specialists, one per queue. Each routed question now costs two or more model calls, the specialists answer from the same runbooks, and a wrong hand-off is hard to trace. A single classification step did the job. The queues are **data**, not agents. Split only for different permissions, different context, or parallel work that measurably pays.

## Lesson 4: Non-functional requirements and failure behaviour
State numbers before drawing. SAMPLE for the help desk:

| Requirement | Target | Design consequence |
|---|---|---|
| Routing time | 95% under 60 s | Synchronous is fine |
| Incident left unnoticed | never over 15 min | Timer outside the model |
| Availability | 99% in work hours | Manual fallback is acceptable |
| Data | redacted before model calls | Redaction in the gateway |
| Audit | 90 days, confirm with privacy | Retention policy on the log |

| If this fails | Then | Who notices |
|---|---|---|
| Model provider | keyword rules, send to on-call | error-rate alert |
| Identity service | answer nothing restricted; refuse, do not guess | auth errors |
| Ticket system | tell the user, give the manual route, do not retry blindly | write errors |
| Retrieval index stale | show document date | freshness check |
| Audit log | stop writes: no audit, no action | log health check |
| Approver absent | expire the proposal, escalate at 15 min | timer |

## Lesson 5: Capacity, worked
Today: 60 questions a day, a few per hour. No scaling design is needed; saying so is good architecture.

Company-wide case (invented): 5,000 engineers x 0.4 questions a day = 2,000. If 15% arrive in the peak hour: 300 an hour, **5 a minute**. At 4 model calls of 6,000 input tokens each: 24,000 input tokens a question, **120,000 a minute at peak**. Allow double for bursts: 240,000. Compare with your provider's limits for requests and tokens a minute. Then ask what an outage does: 2,000 questions cannot fall back to one on-call person, so degraded mode needs a form with direct queue choice.

## Filled sample: capability table
| Capability | Choice | Owner | Fails how | Identity used |
|---|---|---|---|---|
| Channel | reuse chat tool | collaboration team | users email on-call | engineer's login |
| Orchestrator | build | help desk team | manual triage | service identity |
| Model gateway | build thin library | platform | fallback to rules | project key, budget |
| Retrieval | build over wiki export | help desk team | answer without it and say so | asker's groups |
| Ticketing | reuse | IT | manual ticket | service account, create only |
| Traces and audit | reuse logging platform | platform | writes stop | writer only |
| Evals | build CI job | help desk team | no release | CI identity |

One request traced: engineer (SSO) posts; bot verifies identity and resolves groups; redaction; retrieval with those groups; model call with project key; proposal to on-call; on-call approves as themselves; ticket created by the service account, recording requester and approver.

## Lesson 6: Data, residency and lock-in
For each data type write: where it is processed, where stored, how long, who can read it, and how it is deleted. Questions, runbooks, traces and eval cases are four different answers. Traces are the one most often forgotten, and they contain the other three.

Lock-in is highest in the things you cannot export: agent definitions in a proprietary builder, evaluation history, fine-tuned behaviour. Keep prompts, test cases and tool contracts in your own repository. Test portability once by running the eval set against a second model.

## Lab 1: Your reference architecture (1 h)
Redraw the diagram with your (made-up or approved) systems. For each box write owner, build/buy/reuse, failure behaviour ("if it is down, then..."). Trace one question from channel to ticket and name the identity used at every hop.

## Lab 2: Build vs. buy (1 h)
Options are rarely two: **buy** a support product with AI triage; **assemble** on a cloud agent platform; **build** on the model API (what you did); **do nothing** (a form).

Template, weights set before scoring (1 poor to 5 good). Scores below are SAMPLE:

| Criterion | Weight | Form | Buy | Assemble | Build |
|---|---|---|---|---|---|
| Meets routing and missed-incident target | 25 | 2 | 4 | 4 | 4 |
| Data handling and residency | 20 | 5 | 2 | 4 | 4 |
| Cost over 3 years | 20 | 5 | 2 | 3 | 3 |
| Time to first value | 15 | 5 | 4 | 3 | 2 |
| Control and testability | 10 | 4 | 2 | 3 | 5 |
| Exit and portability | 10 | 5 | 2 | 3 | 4 |
| **Weighted total (out of 500)** | 100 | **415** | **280** | **345** | **360** |

Sample reading: the form wins, so trial it first, as ADR 001 already suggested. It only counts if it can meet the incident requirement. Set **knock-out criteria** (for example, no unnoticed incident over 15 minutes) before the weighted score.

Then test the result: change each weight by 10 points. If the winner flips, say the choice is close.

Questions for any vendor: Where is data processed and kept? Is it used for training? Can we export prompts, tickets, traces and test cases? Can we run our own evals? What happens when the model changes? What does leaving cost?

## Lab 2 continued: the flip test, worked
Form 415 against build 360: the form leads by 55. Moving 10 weight points from one criterion to another changes the gap by 10 x (difference in score gap). The largest swing is from "time to first value" (form ahead by 3) to "meets target" (form behind by 2): 10 x (-2 - 3) = -50. New totals: form 385, build 380. The form still leads, but by 5 points out of 500. **Verdict: close.** A scoring table did not settle this; the knock-out test and a trial will.

Counter-example: a table where the author's favourite wins by 3 points and the weights were written afterwards. That is decoration.

## Lab 3: Value and cost (1 h)

    uv run roi.py

Base case output from the invented inputs in [roi.py](roi.py):

| Measure | Value |
|---|---|
| Hours saved a year | 525 |
| Value of hours | USD 47,250 |
| Build | USD 28,800 |
| Run per year (incl. upkeep) | USD 17,170 |
| Year 1 net | USD 1,280 |
| Payback | 11.5 months |

| Input | Low to high | Year 1 net |
|---|---|---|
| Questions a day | 30 to 90 | -22,240 to 24,800 |
| Manual triage minutes | 2 to 6 | -30,220 to 32,780 |
| Review minutes | 0.5 to 2.5 | 9,155 to -22,345 |
| Adoption | 30% to 90% | -25,600 to 14,720 |
| Model cost a question | 0.005 to 0.20 | 1,438 to -610 |
| Build days | 30 to 80 | 8,480 to -27,520 |
| Upkeep days a year | 10 to 40 | 7,040 to -14,560 |

Pessimistic combined case: **-67,900**.

**What this says:** the year 1 case is marginal. It depends on how long triage really takes, how long review takes and whether people use it. Model price hardly matters. So measure those three before asking for money: time 30 real triages (with permission), and trial suggestion-only mode.

Honest value rules:
- Saved minutes are not saved money unless the time is used for something.
- Count faster incident detection separately, as a range, with the reasoning shown.
- Count upkeep. It is the cost most often left out.
- Include the cost of errors: (wrong routes a year) x (delay cost).

Replace the inputs with yours and rewrite this verdict.

## Lab 3 continued: the numbers by hand
- Questions through the agent: 60 x 250 x 0.70 = 10,500
- Hours saved: 10,500 x (4 - 1) / 60 = 525
- Value: 525 x 90 = 47,250
- Build: 40 x 720 = 28,800
- Run: 10,500 x 0.02 + 4,000 + 18 x 720 = 17,170
- Year 1: 47,250 - 28,800 - 17,170 = **1,280**

**Break-even points (year 1, one input moved at a time):**
- Adoption about **68%** (base assumes 70%, so there is almost no margin)
- Manual triage about **3.9 minutes** (base assumes 4)

**Look further than one year.** From year 2 there is no build cost: 47,250 - 17,170 = 30,080 a year. Three years, undiscounted: 61,440. So "marginal in year 1" and "worthwhile over three years" are both true, *if* the inputs hold and the system still matches the need. Show both.

**Cost of errors (invented):** at 90% correct, 1,050 of 10,500 are misrouted. If each costs 10 minutes of engineer time (USD 15), that is 15,750 a year. Only the difference from today's manual error rate belongs in the case, and you do not know that rate yet. Measure it.

## Lab 4: Guardrails and adoption (1 h)

### Team guardrails (one page)
```markdown
# Guardrails for agent projects
## Before building
- Named owner, user, success measure, and a non-AI alternative considered
- Data classification approved; legal/privacy questions listed
## Always
- Model output is untrusted; actions are checked in code
- Agent uses the asker's permissions
- Human approval for writes that are hard to undo
- Redacted traces, spend limit, kill switch
- Users are told it is AI
## Before release
- Eval set with hostile cases passes the agreed gate
- Threat model and risk register reviewed
- Rollback rehearsed
## In operation
- Weekly review of failures in month 1, then monthly
- Re-run evals on every model or prompt change
## Not allowed without an exception
- Decisions about individuals (hiring, performance, access to services)
- Unsandboxed code execution
## Exceptions: who approves, for how long
```

### Adoption proposal
```markdown
# Proposal: help desk routing assistant
Decision wanted: approve an 8 week trial, up to <days> and <budget>
Problem: <measured, not assumed>
Options considered: form, buy, assemble, build
Recommendation and why:
| Phase | Weeks | What | Exit criterion |
|---|---|---|---|
| 0 Baseline | 1-2 | Time triage; add the form | Baseline recorded |
| 1 Shadow | 3-4 | Agent predicts, nobody sees | >= 90% on 200 labelled; 0 missed in incident set |
| 2 Suggest | 5-6 | On-call accepts or corrects | >= 85% accepted; review <= 1 min |
| 3 Limited auto | 7-8 | Route low-risk queues only | Escalation within 15 min works |
## Stop criteria
- Any incident unnoticed > 15 minutes
- Accepted rate below 75% for a week
- Spend over budget by 25%
- Measured saving below the break-even point
## Risks, owners, what we need from you
```

People matter: tell on-call staff what changes for them, ask them to label cases, give a one-click "this was wrong", and publish the weekly numbers including bad ones.

## Five-minute explanation (practise aloud)
1. (30 s) "Sixty questions a day are sorted by hand. Some urgent ones may wait."
2. (60 s) "A form might solve much of it. We try that first."
3. (60 s) "For the rest, software suggests where each goes. A person approves anything that creates a ticket."
4. (60 s) "It can be wrong. Doubtful cases go to a person, and we can switch it off."
5. (60 s) "The money case is close, so we measure for two weeks before spending more."
6. (30 s) "We ask for eight weeks and these limits. We stop if these numbers are not met."

No "LLM", "RAG" or "orchestrator". Test on someone outside engineering and ask them to repeat it back.

## Filled sample: adoption proposal (SAMPLE, invented)
**Decision wanted:** 8 weeks, at most 20 engineer days and USD 500 of model and hosting spend, then a go or stop review.
**Problem:** about 60 questions a day are triaged by hand. Time per triage is assumed to be 4 minutes and will be measured in weeks 1-2.
**Options:** form only; buy; assemble; build.
**Recommendation:** add the form now. In parallel, shadow-test the workflow. Fund further only if the form leaves enough hand triage to clear break-even.
**Why not buy yet:** data handling is unresolved and volume is small.
**Risks:** missed incident (keyword rule, 15 minute escalation); restricted text (filter and test); low adoption (measure weekly).
**What we need:** an on-call volunteer for 30 minutes a week, a privacy answer on logs, approval for the model provider.
**Success:** at the exit criteria in the phase table. **Stop:** at any stop criterion, and we keep the form.

## Filled sample: guardrail exception
| Field | Example |
|---|---|
| Rule | Human approval for every write |
| Request | Auto-create low priority platform tickets |
| Evidence | 600 proposals approved unchanged, 40 audited, 0 wrong |
| Extra control | 20 a day cap, one-click undo, weekly sample |
| Approver | Engineering manager and security |
| Expires | 90 days, then renew or lapse |

## Rollout: the human side
| Audience | Their worry | What to say and do |
|---|---|---|
| On-call engineers | more interruptions, blame | show the false alarm cap; approver is not blamed for agent errors found in review |
| Engineers asking | slower, ignored | state the response time; keep a direct human route |
| Security | new data path | give them the threat model before asking for approval |
| Finance | open-ended spend | hard cap and monthly report |
| Leadership | hype or risk | five-minute version, with the losing case |

## Stakeholder questions with model answers
1. **"Why not just buy one?"** We may. It must pass the same test set and data checks. Buying makes sense if it does, and costs less over three years including exit.
2. **"Why is the saving so small?"** Volume is small. At ten times the volume the sum changes, but so do the risks and build cost.
3. **"What if the model improves?"** Our test set tells us within a day whether to switch. The controls and evals stay.
4. **"Who is accountable when it is wrong?"** A named service owner, as for any system. The model is not an accountable party.
5. **"Can it do access requests automatically?"** Not on this evidence. Access is a security decision; it can prepare the request.
6. **"What do we lose if we stop?"** Up to the trial budget. We keep the form, baseline data and test set.

## Worked ADR 011 (SAMPLE: invented numbers)
```markdown
# ADR 011: Shared platform or per-team solutions?
Status: proposed
## Context
One agent exists; two more teams have asked. Each rebuilt-from-scratch effort is estimated
at 40 days, of which 15 are gateway, logging, approval and policy.
## Options
| Option | Cost for 3 teams | Speed now | Consistency | Risk |
|---|---|---|---|---|
| Per team | 120 days | fast | low | uneven controls |
| Central platform first | 60 days platform + 75 = 135 | slow | high | builds the wrong thing |
| Thin shared library, then grow | 15 extra + 90 = 105 | medium | medium-high | needs an owner |
## Decision
Thin shared library: model client with limits, `guard`-style policy, tracing, eval harness.
Teams own prompts, tools and tests.
## Trade-offs
A part-time owner; teams may drift if the library lags.
## Would change my mind
Five or more agents, or an audit finding on inconsistent controls: fund a platform team.
```
(Arithmetic: per team 3 x 40 = 120. Library: first team's 40 plus 15 to generalise, then 2 x 25 = 105. Platform: 60 + 3 x 25 = 135.)

## Exercises
1. In the sample scores, what knock-out test might eliminate the form?
2. With base inputs, why does raising review time from 1 to 2.5 minutes turn year 1 negative?
3. A leader asks for "an agent for every team". What do you ask first?
4. Name two capabilities you would centralise even with one agent.

**Answers**
1. If askers choose "not urgent" for real incidents, or skip it, so an incident goes unnoticed beyond 15 minutes.
2. Saving per question falls from 3 to 1.5 minutes, halving value to about 23,600, less than build plus run.
3. Which tasks, what volume, what a wrong result costs, who owns it, and what the non-agent option is.
4. Credentials and spend limits; audit logging. Both are cheap early and painful to retrofit.

## More exercises
5. Volume doubles to 120 a day. What is year 1 net with other inputs unchanged?
6. A team wants its own model key "to move fast". Response?
7. Which reading of "99% available" is wrong for this system?
8. Your design logs full prompts for debugging. Which two guardrails does it touch?
9. Give a knock-out criterion for the buy option.
10. When would you **not** extract a shared platform?

**Answers**
5. 21,000 asked; value 94,500; run 420 + 4,000 + 12,960 = 17,380; minus build 28,800 gives **48,320**. Volume matters far more than model price.
6. Offer a key in the shared project with their own budget within a day. A gateway that takes weeks to use will be bypassed.
7. Aiming for it at all hours with automated failover, when a person on call is an acceptable fallback.
8. Redaction and data classification (and retention).
9. The vendor cannot let you run your own test set before signing, or cannot meet your data location requirement.
10. With one agent and no second use in sight.

## Deep dive A: model gateway contract (2 h)
Write it as an interface: `complete(team, purpose, messages, tools) -> response, usage`. Decide: per-team budgets; what happens at the cap; which models are allowed; where redaction runs; what is logged; how a model version is retired. Then list what you refuse to put in the gateway (business prompts, domain tools) so it stays thin.

## Deep dive B: three-scenario model (1 h)
Call `model()` from `roi.py` with pessimistic, base and optimistic dictionaries and put three columns in the proposal. Add a row for the date you will replace each assumption with a measurement.

## Common failures
| Symptom | Fix |
|---|---|
| Diagram of products, not responsibilities | Name the job of each box first |
| Weights chosen after scoring | Fix weights and knock-outs first |
| Single-point ROI | Show ranges and the input that flips it |
| Guardrails nobody can check | Each rule needs a test or a sign-off |
| Trial with no end | Dates and stop criteria in the proposal |

## Self-check (0-2 each; pass at 8 of 10)
| Criterion | 2 means |
|---|---|
| Architecture | Every box has a job, owner and failure behaviour |
| Build vs. buy | Includes do-nothing, knock-outs and exit cost |
| Value | Sensitivity shown; verdict follows the numbers |
| Adoption | Phases, exit and stop criteria |
| Communication | Non-technical listener can repeat it |

## Optional deep dives
- Run an AWS Agentic AI Lens or equivalent review on your design (2 h).
- Extract `guard.py` and tracing into a small package a second team could install (3 h).
- Add 3-year cost with a model price and volume scenario (1 h).

## Reading focus
In each cloud guide, look for: the recommended starting point, what raises cost and latency (multi-agent patterns multiply model calls), and what is assumed about identity and observability.

## Bridge to week 12
The diagram, the ADRs and the ROI table are your portfolio and interview material.
