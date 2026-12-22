# ADR 001: Workflow or agent for question routing

Status: proposed
**Sample scenario. All volumes, targets and ratings are invented assumptions, not measurements.**

## Context
An engineering organisation of about 150 people asks questions in one shared help channel.
Each question must reach one of four queues: platform, CI/CD, access requests, or incidents.

- Volume: about 60 questions a day.
- Today: an on-call engineer triages by hand.
- Target: routed within 1 minute; at least 90% correct overall.
- Cost of a wrong route: usually a delay of hours. A missed incident is serious.

## Data handling
- Questions may contain secrets or personal details: redact them before any model call.
- Open: where may the model run, and how long are questions and logs kept?

## Options

| | Single prompt | Fixed workflow | Agent |
|---|---|---|---|
| How it works | One call returns the queue | Incident check, classify, then route in code | Model picks tools and next steps |
| Quality (guess) | Fair | Good | Good, less consistent |
| Latency (guess) | Lowest | Low | Highest and variable |
| Cost per question (guess) | Lowest | Low | Highest |
| Failure mode | Confident wrong queue | Question fits no category | Loops, wrong tool, unexpected action |
| Testing | Labelled examples | Each step and end to end | Scenarios plus trace review |

**Also considered: a form or dropdown** where the asker picks the queue. It needs no model and is the cheapest, but askers may skip it or choose wrongly. Trial it for routine questions before automating them.

## Decision
Provisionally use the fixed workflow, pending a side-by-side test.

1. Check for incident signals first, using keyword rules and a model call. Either one can flag it, and doubtful cases are flagged as incidents.
2. Classify the rest into the three other queues, or "unsure" (for doubt between non-incident queues).
3. Route in code. "Unsure" goes to the on-call engineer.

An agent is not justified: the steps are known in advance, and routing needs no exploration.
A single prompt is simpler and could also carry incident rules and be tested on incidents. The workflow is preferred for keeping incident detection separate, but that advantage is unproven.

## Failure handling
If the model is slow (over 10 seconds, assumed) or unavailable, send the question to the on-call engineer. Keyword incident rules keep running.

## How we will test it
- Run the single prompt and the workflow on the same examples.
- Label 200 past questions, with sensitive details removed. Keep some aside for the final check.
- Pass: at least 90% overall accuracy, false alarms no more than 20% of non-incidents (assumed cap), and no missed incidents in an incident test set of 30 or more.
- Limit: 0 misses in 30 still allows a true miss rate of about 10% (95% confidence). About 300 with no misses would be needed to support under 1%.
- Passing that set does not guarantee zero misses, so people can still escalate by hand.
- Run in suggestion-only mode for two weeks before routing automatically.

## Consequences
- Predictable and easy to audit, but new queues need code and test changes.
- Someone must own the "unsure" queue and review wrong routes weekly.

- Requirement: no incident stays unnoticed for more than 15 minutes. This replaces "0 missed incidents" as the measurable form of that aim.
- Over-flagging means more false alarms and on-call interruptions.

## Incident safeguards
- Anything doubtful is flagged as an incident and pages on-call.
- Askers can flag "incident" themselves, which skips the model.
- A routed question that no person has acknowledged within 15 minutes escalates to on-call, at all hours.
- Monitoring alerts reach on-call without going through the help channel.
- Every missed or late incident is reviewed and added to the test set.
- Remaining risk: someone may acknowledge an incident without recognising it.

## Revisit if
- A single prompt matches the workflow on the same test set (choose the simpler one).
- "Unsure" exceeds 15% of questions.
- False alarms exceed the cap, or on-call starts ignoring pages.
- Any incident goes unnoticed for more than 15 minutes.
- Routing comes to need investigation, such as checking logs or asking follow-ups (reconsider an agent).
