# Week 7: Production architecture (6-8 hours)

## Read (about 2 h)
- Temporal docs: https://docs.temporal.io
- OpenTelemetry docs, GenAI conventions: https://opentelemetry.io/docs/
- GenAI conventions have moved to: https://github.com/open-telemetry/semantic-conventions-genai

## Build (4-5 h)
1. Deploy the capstone slice in a container to a cloud you are allowed to use
2. Persist state so a run survives a restart
3. Make retries safe, with no repeated side effects
4. Add traces, alerts and a rollback; rehearse the rollback
5. Set a budget alert, and remove unused resources afterwards

## Architecture decision (1 h): save as week-07/adr-007.md
How is long-running state held and recovered?
Record context, options, trade-offs, decision and what would change your mind.

## Check yourself
- [ ] I can kill a run midway and resume it
- [ ] I can roll back a bad prompt or model change

Detailed material: [guide.md](guide.md)
