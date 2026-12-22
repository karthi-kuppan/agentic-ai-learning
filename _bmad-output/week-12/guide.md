# Week 12 guide: portfolio and interviews

Companion to [README.md](README.md). Examples and numbers are made up; use only what you actually measured.

## Outcomes
By Sunday you have:
1. A design document and your three strongest decision records.
2. A five-minute demo video.
3. Two mock system design interviews, scored.
4. Evidence mapped to your job postings, an updated résumé and applications sent.
5. A publication check showing no employer code or data.

## Schedule
| Session | Hours | Do | Done when |
|---|---|---|---|
| 1 | 1.5 | Lab 1: design doc and three ADRs | A stranger can follow it |
| 2 | 1.0 | Lab 2: record demo | 5:00 or less, includes a failure |
| 3 | 1.5 | Lab 3: two mock interviews | Both scored |
| 4 | 1.0 | Lab 4: evidence map and résumé | Every claim has a link |
| 5 | 0.5 | Lab 5: publication check | Clean, and history reviewed |
| 6 | 0.5 | Apply | 3 applications |
| 7 | 1.0 | ADR 012 and retrospective | `adr-012.md` saved |

Core total: 7 h. The job postings tracker needs filling first; if it is empty, do that today.

## Lesson: what an architect portfolio shows
Reviewers look for judgement: a problem, options rejected and why, how you measured, what failed, what it costs, what you would change. A small honest system beats a large demo.

```mermaid
flowchart LR
  P[Posting requirement] --> C[Your claim] --> E[Evidence: file, table, demo time]
  E --> Q[Question you can answer about it]
```

Suggested repository:
```
README.md          one screen: problem, diagram, results, limits, how to run
DESIGN.md
decisions/         three ADRs
evals/             cases and latest results
security/          threat model, red-team results
demo.mp4 or link
```

## Hour-by-hour walkthrough
**Session 1 (90 min):** 45 min fill the design template from your ADRs, 20 min pick three ADRs, 25 min cut: delete anything a reviewer would not ask about.
**Session 2 (60 min):** 15 min set up fake data, 15 min rehearse once with a timer, 20 min record, 10 min watch for leaks.
**Session 3 (90 min):** two 45 minute mocks. Record audio. Score immediately, before feelings fade.
**Session 4 (60 min):** 30 min evidence map, 30 min résumé and intro.
**Sessions 5-7 (2 h):** publication check, applications, ADR, retrospective.

## Filled sample: design document (SAMPLE, invented results)
> Use it for shape and tone. Put only your own measurements in yours.

**Help desk routing assistant**

**Summary.** Engineers ask about 60 questions a day in one channel. This prototype routes them to one of four queues and proposes tickets that a person approves. On 200 synthetic questions it routed 184 correctly and missed no incident among 30. It is not yet tested on real questions.

**Problem and success.** Triage is manual. Success: 95% routed within 60 s, at least 90% correct, no incident unnoticed beyond 15 minutes. Non-goals: fixing problems, granting access.

**Options.** A form (cheapest, may be skipped); single prompt; fixed workflow (chosen for routing); agent (kept only for investigation).

**Architecture.** Channel, identity check, redaction, incident rules and model check, classification, proposal, approval, ticket, audit.

**Behaviour.** Three tools. At most 8 model calls, a 180 s run deadline, one ticket per run when the gate is on, approval before any write.

**Access.** Runbooks are filtered by the asker's groups before ranking. A canary test checks this.

**Evaluation.** 200 synthetic cases plus hostile cases. Limits: written by the author, so likely easier than real; 0 misses in 30 still allows about a 10% miss rate; 184 of 200 is 92%, with a 95% interval of roughly 87% to 95%.

**Operations.** State saved per step; writes are idempotent; traces with run ids; rollback by redeploying the previous version; kill switch rehearsed.

**Security.** Main threat: injected text in logs or runbooks. Controls hold in code for actions; wrong text answers remain possible.

**Cost.** Year 1 marginal on assumed inputs (USD 1,280 net); break-even needs about 68% adoption.

**What failed.** (Write your real one: symptom, cause, fix, test.)

**Next.** Shadow mode on redacted real questions; alerting on blocked calls.

## Demo script, word for word (SAMPLE)
"Engineers ask around sixty questions a day in one channel, and someone sorts them by hand. This prototype suggests the route. All data you will see is made up.
The one choice I want to point out: routing is a fixed workflow, not an agent, because the steps never change.
Here checkout is reported failing. It checks service status, finds the runbook, and proposes an incident. Nothing is created until I approve.
Now a hostile case. I assume the model obeys the attacker completely, and run eight attacks. Each is stopped or contained in code. The first ticket can still be wrong, which is why a person sees it.
Here I stop a run halfway and resume it.
On 200 synthetic questions it got 184 right. That shows the pipeline works, not how it behaves on real questions.
Next I would run it silently beside the on-call engineer for two weeks."

Only say "resume" or give scores if you built and measured them.

## Mock A, worked: help desk for 5,000 engineers
**Clarify (say these).** Who asks and in which channel? Answer only, or act? How many a day? What is the cost of a wrong route and of a missed incident? What data is in questions? What exists now?

**Numbers.** 2,000 questions a day, 300 in the peak hour, 5 a minute; about 120,000 input tokens a minute at peak with 4 calls each.

**High level.** Channels, identity, redaction, router, then three paths: answer from runbooks (read only), ticket proposal (approval), incident (page, keyword rules as backstop). Shared gateway, audit, evals.

**Deep dive: retrieval with permissions.** Index with access lists copied from the source; filter before ranking; re-check at read time because lists go stale; measure hit rate on known questions; show source and date.

**Interviewer: "A team's runbooks are wrong."** Show sources, let users flag an answer, route flags to the document owner, expire stale pages. The assistant cannot be better than its sources.

**Interviewer: "Model is down at peak."** Keyword incident rules still page; a form picks the queue; do not queue silently. 2,000 a day cannot fall to one person.

**Failure, security, cost.** Injection via logs; approval fatigue; per-user limits; cost per completed question, caching the stable prompt, a smaller model for classification after evals.

**Summary (2 min).** "Read paths are automatic, write paths are approved, incidents have a non-model backstop. The biggest risks are stale runbooks and permission drift. I would prove it in shadow mode on one department first."

**Weak answer, for contrast:** starts by drawing five agents and a vector database, asks no volume question, mentions security only when prompted, and has no way to tell if it works.

## Mock B, worked: alert investigation
**Clarify:** which alerts, what may it change, how fast is useful, who reads the output?
**Design:** alert arrives; fetch recent deploys, status, logs (bounded and redacted); agent forms hypotheses with a step limit; report shows each hypothesis with its evidence and what would disprove it; proposed action comes from a fixed reversible list; on-call approves.
**Deep dive: stopping.** Step, time and cost limits; stop when evidence does not change the ranking; "I do not know" is a valid output.
**Evals:** replay past incidents using only data available at the time; score whether the true cause is in the top three; count confident wrong answers separately.
**Risks:** anchoring the human, injection in log lines, adding load to a struggling system, leaking log data.
**Interviewer: "Let it roll back automatically."** Only after measured precision on rollback proposals, for one service, with health checks and a limit of one, and a person told at once.

## Lab 1: Design document (1.5 h)
```markdown
# <System>: design
1. Summary (5 lines, including the result)
2. Problem, users, success measure, non-goals
3. Options considered (include no AI)
4. Architecture: diagram, one request traced end to end
5. Agent behaviour: tools, limits, approval, stop conditions
6. Knowledge and access control
7. Evaluation: set, size, scores, what they cannot tell you
8. Operations: deploy, state, retries, traces, rollback, kill switch
9. Security: top threats, controls, residual risk
10. Cost and value, with assumptions
11. What failed and what you changed
12. What I would do differently
```
Aim for 4-6 pages. Lead each section with the conclusion.

**Choose three ADRs** that show different skills: one about restraint (001, workflow over agent), one about safety (010), one about operations or money (007 or 008). Each needs real options and a "would change my mind".

## Lab 2: Five-minute demo (1 h)
| Time | Show | Say |
|---|---|---|
| 0:00-0:30 | Problem slide | Who has it and why it matters |
| 0:30-1:00 | Diagram | The one design choice you are proudest of |
| 1:00-2:00 | Normal request | Trace: retrieval, tool call, approval |
| 2:00-3:00 | Attack or bad input | Model may be fooled; code still blocks |
| 3:00-3:45 | Kill the run and resume, or show rollback | How it recovers |
| 3:45-4:30 | Eval and cost tables | Sample size and limits |
| 4:30-5:00 | What is next | One weakness, honestly |

Before recording: fresh terminal, large font, notifications off, fake data only, no keys or account names on screen. Have a recorded fallback for any live model call. Watch it once at full screen looking only for leaks.

## Lab 3: Mock system design interviews (1.5 h)
45 minutes each, out loud, on a whiteboard. Use a friend, or ask an assistant to play interviewer and interrupt.

Timing: clarify (5), requirements and numbers (5), high-level design (10), deep dive (15), failure, security, cost (8), summary (2).

**Mock A:** "Design an agent that answers engineering help questions and files tickets for 5,000 engineers."
**Mock B:** "Design an agent that investigates production alerts and proposes a fix."

For B, a strong outline: read-only by default; retrieval of runbooks and recent deploys; bounded loop with step, time and cost limits; evidence attached to each hypothesis; no changes without approval, only from a fixed list of reversible actions; degraded mode when the model is down; evals replayed from past incidents; watch for injection through log lines.

### Questions with model answers
Answer aloud first, then compare.

1. **Workflow or agent?** Workflow when steps are known. Agent when the path depends on what is found. I start simpler and need evidence to add autonomy.
2. **How do you stop prompt injection?** I cannot reliably prevent it. I limit what a fooled model can do: scoped identity, argument checks, approval for writes, call budgets, and I test assuming full compromise.
3. **How do you know it works?** A labelled set with hostile cases, scores on answers and steps, a release gate, and production sampling. I state the sample size: 0 failures in 30 still allows about 10%.
4. **RAG, long context or tools?** Tools for live data, retrieval for large or access-controlled text, long context for small stable material. Measure retrieval hit rate separately from answer quality.
5. **The model provider is down.** Timeouts, limited retries with backoff, a tested fallback or degraded mode. For routing: keyword rules and hand off to on-call.
6. **Costs tripled.** Look at cost per completed task by step: loops, context size, cache hit rate, model choice. Fix, then re-run evals before shipping.
7. **A retried run created two tickets.** Make the write idempotent with a key from the request and step; record the result before continuing.
8. **One agent or several?** One until something measurable fails: context too large, different permissions, or parallel work that pays for its cost and debugging.
9. **How is permission enforced?** By the asker's verified identity, filtering before retrieval, never by asking the model to behave.
10. **How do you change models safely?** Pin versions, run evals on both, shadow or canary, keep rollback, watch cost and latency as well as quality.
11. **How do you handle long-running work?** Persist state after each step, resume from it, make side effects idempotent, put a time limit on approvals.
12. **When would you not use AI?** When a form, rule or search solves it, errors are costly and uncheckable, or nobody will own it.
13. **Convince a sceptical leader.** Baseline first, small trial, stop criteria, and a range for value, including the case where it loses money.
14. **What went wrong in your project?** (Use a real story: symptom, how you found it, fix, the test that now prevents it. Do not invent one.)

### Scoring (1-5 each; 24 of 30 is ready)
| Area | 5 looks like |
|---|---|
| Clarifying | Asks about users, volume, risk before designing |
| Simplicity | Justifies each component and offers a smaller option |
| Failure thinking | Raises failure modes unprompted |
| Security | Identity and actions enforced in code |
| Evaluation and cost | Numbers with stated assumptions |
| Communication | Clear structure, takes hints, summarises |

### More questions with model answers
15. **How do you version prompts?** In the repository, reviewed, released with the code, recorded in every trace with the model id.
16. **Judge models: would you trust one?** Only after comparing with my own labels and reporting agreement. Deterministic checks first.
17. **How do you handle memory?** Separate conversation state from long-term facts; reviewed writes, provenance, expiry, per-permission partitions, and deletion.
18. **What do you log?** Inputs and outputs redacted, tool calls, decisions, versions, latency, tokens. With access control and retention.
19. **MCP or direct API?** Direct for one app and a few tools. MCP when several hosts need the same tools. It is an interface, not a security boundary by itself.
20. **What makes a tool good?** A clear name and purpose, narrow typed inputs, short relevant outputs, actionable errors, safe retries.
21. **Latency is too high.** Trace it first. Then fewer calls, parallel reads, caching, smaller models for easy steps, streaming. Re-run evals.
22. **Where is state for a two day approval?** In durable storage, not process memory; resume on the event; expire it; re-check permissions on resume.
23. **How do you stop an agent loop?** Step, time, token and spend limits, plus detection of repeated identical calls.
24. **A regulator asks why a decision was made.** I can show inputs, retrieved documents, versions, actions and approver. I cannot claim the model's explanation is its true reasoning.
25. **Tell me about a disagreement.** Use a real one: positions, the evidence that would settle it, what happened.
26. **What is your biggest gap?** Name a real one and the plan, for example no production traffic yet.

## Behavioural stories: prepare four
| Story | Shows |
|---|---|
| A time you chose the simpler design | judgement |
| A failure you found by testing | rigour |
| Saying no, or not yet, to a stakeholder | influence |
| Learning something unfamiliar fast | adaptability |

Shape: situation (2 lines), your decision, what you rejected, result with a number if real, what you changed. Under 2 minutes.

## Filled sample: evidence map (SAMPLE counts)
| Requirement | Seen in | Claim | Evidence | Honest gap |
|---|---|---|---|---|
| Agent design | 10/10 | chose workflow over agent | ADR 001 | one domain |
| RAG and access control | 8/10 | filtered retrieval | week 3 tests | small corpus |
| Evaluation | 7/10 | release gate | ADR 006 | synthetic data |
| Security | 6/10 | code gate, red team | ADR 010 | no external test |
| Production operations | 6/10 | durable state, rollback | ADR 007 | no live users |
| Cost | 4/10 | sensitivity model | week 11 | assumed inputs |
| Leadership | 9/10 | adoption proposal | week 11 | use your lead experience |

## Interview intro, 60 seconds (SAMPLE shape)
"I am a technical lead moving into agentic AI architecture. Over twelve weeks I built a help desk assistant prototype with made-up data. The decision I learned most from was not making it an agent for routing. I can show how it is evaluated, what it cannot be tricked into doing, and why its business case is marginal. I want a role where those calls matter."

## Counter-examples
| Weak | Why | Better |
|---|---|---|
| "Built an enterprise-grade AI platform" | unverifiable, inflated | "Prototyped a routing assistant with code-enforced limits" |
| "99% accuracy" | no set, no size | "184/200 on synthetic cases" |
| "Completely secure against injection" | false | "Actions are limited in code; text answers can still be wrong" |
| Twelve ADRs attached | nobody reads them | Three, linked from the README |

## Negotiating and choosing
Ask each employer: what has shipped, who is accountable, how is quality measured, what was stopped and why. No answer to the last two tells you what the job will be.

## More exercises
4. Rewrite "0 missed incidents" so it survives scrutiny.
5. An interviewer asks for a number you never measured. What do you say?
6. Your demo's live call fails. What now?

**Answers**
4. "No misses in 30 synthetic incident cases, which still allows a true miss rate near 10%."
5. "I have not measured it. Here is how I would, and what I would expect to decide from it."
6. Say so, switch to the recording, and explain the designed failure path. It is a chance to show judgement.

## Thirty days after
| Week | Do |
|---|---|
| 1 | 3 more applications; fix the weakest mock area |
| 2 | Replace one assumption with a measurement |
| 3 | One public write-up, after the publication check |
| 4 | Review responses; adjust the résumé and the map |

## Lab 4: Evidence map and résumé (1 h)
Tally [the tracker](../job-postings-tracker.md) first.

| Requirement (count of 10) | My claim | Evidence | Gap and plan |
|---|---|---|---|
| Evaluation (7, sample) | Built a release gate | evals/, ADR 006 | none |
| Multi-agent (5, sample) | Compared with single agent | ADR 009 | no production use; say so |

Résumé bullet pattern: **did X, for Y, measured by Z**. SAMPLE (replace every number):
- Designed and built a help desk routing agent with approval-gated writes; 184/200 correct on a labelled set, 0 missed in 30 incident cases.
- Added code-enforced limits and a red-team suite of 8 attacks that pass even with a simulated compromised model.
- Modelled value and cost, found the year 1 case marginal, and recommended a two week baseline before funding.

Say "prototype" if it was one. Interviewers will ask.

Short intro (60 s): who you are as a technical lead, what you built, one judgement call, what you want next.

## Lab 5: Publication check (0.5 h)
    uv run publish_check.py /path/to/portfolio --deny YourEmployerName --deny internal-project-name

It prints file and line, not the matched text. It misses a lot, so also:
- [ ] Read every file that will be public
- [ ] Check git history (safest: copy files into a new repository)
- [ ] Check screenshots and the video frame by frame where terminals show
- [ ] No employer names, diagrams, ticket text, hostnames or volumes
- [ ] Read your employment contract or policy on side projects and publishing; ask if unsure (legal advice if it matters)
- [ ] Licence chosen; third-party text not copied

## Worked ADR 012 (SAMPLE: invented)
```markdown
# ADR 012: What I would design differently
Status: accepted
## Context
12 weeks, one prototype, invented data.
## Options
A. Keep the design and polish. B. Rebuild the control layer first. C. Replace the agent parts with a workflow.
## Decision
B, plus C for routing. Build policy, identity and traces before the first tool, and keep the
agent only for questions needing investigation.
## Why
Controls added in week 10 meant rewiring tool execution. Routing steps were always known.
## Would change my mind
Evals showing the agent beats the workflow on routing by a clear margin at acceptable cost.
```

## Retrospective (30 min)
What can you now do that you could not in week 1? Which "Check yourself" boxes are still empty? Which week should the postings have weighted more? Set one goal for the next 4 weeks.

## Exercises
1. Turn "Used LLMs to improve support" into a strong bullet.
2. An interviewer says "your eval set is only 200 made-up questions." Reply.
3. Which ADR would you show a security-focused employer first?

**Answers**
1. State the action, scope, measure and honesty: "Prototyped ticket routing with a two-step workflow; scored N of 200 on synthetic questions."
2. "Agreed. It shows regressions, not real accuracy. Next I would label real, redacted questions, hold some out and run in shadow."
3. ADR 010, then show the offline red-team run.

## Mock scoring, filled sample (SAMPLE)
| Area | Score | What happened | Practise |
|---|---|---|---|
| Clarifying | 3 | asked volume, forgot cost of errors | open every mock with users, volume, harm, data, constraints |
| Simplicity | 4 | offered a form and a workflow first | say what would justify the next step |
| Failure thinking | 3 | covered outage only when asked | walk each arrow of the diagram aloud |
| Security | 4 | identity and approval in code | add supply chain |
| Evaluation and cost | 2 | "we would evaluate it" with no set or pass mark | name set size, metrics, gate, cost per task |
| Communication | 3 | ran out of time before summary | stop designing at minute 40 |
| **Total** | **19/30** | not ready yet | redo evaluation and cost, then repeat the same prompt |

**The weak answer and the strong one, on evaluation.** Weak: "We would test it thoroughly and monitor in production." Strong: "I would label 200 redacted past questions and hold 50 back. Gate: at least 90% correct, no missed incident in the incident subset, false alarms under 20% of the rest. Zero misses in 30 still allows about 10%, so I would grow that subset, keep people able to escalate, and run in shadow first."

## Follow-up drills
For each ADR, answer these aloud in 30 seconds apiece:
1. What problem forced a decision?
2. What was the best option you rejected, and its strongest point?
3. Which number mattered, and how was it obtained?
4. What breaks first at ten times the load?
5. Who could misuse this?
6. What would make you reverse it?

If you cannot answer 3, label the claim as an assumption in the ADR.

## When an application gets no reply
Do not redesign the project after one silence. After ten applications, compare: did the posting's top three requirements appear in the first third of your résumé, with a link? If not, reorder. If yes and there are still no interviews, ask two practitioners to read it. If interviews stall at design rounds, repeat mocks; at experience rounds, look for a way to run something with real users at your current job, with permission.

## Common failures
| Symptom | Fix |
|---|---|
| Portfolio is a code dump | README with problem, result, limits |
| Demo is all happy path | Show a blocked attack or recovery |
| Unmeasured claims | Cite a file or remove the claim |
| Waiting until it is perfect | Apply to 3 this week, improve from feedback |

## Self-check
- [ ] I can defend architecture, risks and cost under questioning
- [ ] Every résumé claim has evidence
- [ ] Demo under 5 minutes with a failure shown
- [ ] Two mocks scored, weakest area has a plan
- [ ] Publication check and history review done

## Optional deep dives
- Write one public article on a single decision (3 h).
- Third mock: redesign for a regulated industry (1 h).
- Ask a practising architect to review the design document (1 h).

## Reading focus
Reread your own ADRs and the postings. In postings, note repeated verbs (design, govern, evaluate, operate) and match your evidence to them.

## After week 12
Refresh the fast-moving facts before interviews: model names and prices, protocol versions, OWASP and NIST updates, EU AI Act dates.
