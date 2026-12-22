# Week 1: Foundations (two weeks, about 4 hours of core work each)

Do [week 0](../week-00/README.md) first. It covers setup and Lab 1.
Skip the guide's "Deep dive" the first time through.

| Week | Do |
|---|---|
| 1A | Reading, guide lessons 1-3, Lab 2 |
| 1B | Lab 3, Lab 4, lesson 4, notes, ADR, exercises, self-check |

## Read (2 h)
- Anthropic, "Building effective agents": https://www.anthropic.com/research/building-effective-agents
- Hugging Face AI Agents Course, introduction and first unit: https://huggingface.co/learn/agents-course

## Build (3-4 h)
1. In Python, call an LLM API from a script. Keep the key in an environment variable, never in the code.
2. Run one prompt on a small and a large model. Record quality, latency and token cost.
3. Write a fixed workflow: classify a question, then route it to one of two prompts.
4. Sketch how that workflow would differ if the model chose its own next step.

## Note (1 h): save as week-01/notes.md
- What makes a system agentic, in your own words?
- Name a task where a fixed workflow beats an agent, and why.
- Which model would you pick for your task, based on your measurements?

## Check yourself
- [ ] I can explain tokens, context window and temperature (and which models ignore it).
- [ ] I can explain workflow vs. agent with an example.
- [ ] My script runs and I recorded the comparison.

## Architecture decision
Complete `adr-001-workflow-or-agent.md` using your measurements.

## Job postings
Collect 10 architect postings in `../job-postings-tracker.md`.

## Setup and tools
Start with `setup.md`, then run `compare.py` and record in `results.md`.

Detailed material: [guide.md](guide.md)
