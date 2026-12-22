# Week 2: Agent patterns (6-8 hours)

## Read (about 2 h)
- Google Cloud agentic architecture guides, design patterns: https://cloud.google.com/architecture/agentic-ai-overview
- Re-read the patterns in "Building effective agents"

## Build (4-5 h)
1. Write a tool-using loop with no framework, with two read-only tools
2. Add a step limit, a timeout and error handling for failed tool calls
3. Require human approval before any action that changes something
4. Add a planning or reflection step and compare results on 10 tasks

## Architecture decision (1 h): save as week-02/adr-002.md
Which actions may the agent take alone, and which need approval?
Record context, options, trade-offs, decision and what would change your mind.

## Check yourself
- [ ] I can explain the loop, its stop conditions and how it fails
- [ ] I can say when reflection is not worth its cost

Detailed material: [guide.md](guide.md)
