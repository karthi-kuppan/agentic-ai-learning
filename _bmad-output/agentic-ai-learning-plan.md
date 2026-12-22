# Agentic AI for architects: a 14-week plan

**Goal:** move from technical lead to a hands-on agentic AI architect, with a portfolio to prove it.
**Assumes:** you know software design and a cloud; AI is new to you and Python may be rusty; 6–8 hours a week.
Week 0 is a warm-up and week 1 runs over two weeks.

## Every week
Read (about 2 h), build (4–5 h), and record one architecture decision (1 h).
## Weeks and resources
0. **Warm-up:** how models behave, a Python refresher, a first API call. See [week-00](week-00/README.md).
1. **Foundations (two weeks):** LLM limits, model selection, workflows vs. agents. Collect 10 architect job postings.
   [Building effective agents](https://www.anthropic.com/research/building-effective-agents); [Hugging Face Agents Course](https://huggingface.co/learn/agents-course), unit 1
2. **Agent patterns:** tool use, planning, reflection, human approval. Build one with no framework.
   [Google Cloud agentic architecture guides](https://cloud.google.com/architecture/agentic-ai-overview), design patterns
3. **Knowledge architecture:** RAG, context engineering, memory, data access control.
   [Effective context engineering](https://anthropic.com/engineering/effective-context-engineering-for-ai-agents); Chip Huyen, [AI Engineering](https://www.oreilly.com/library/view/ai-engineering/9781098166298/) (paid), RAG and agents
4. **Integration:** build an MCP server, place A2A, design tool contracts.
   [MCP docs](https://modelcontextprotocol.io); [MCP and A2A codelab](https://codelabs.developers.google.com/getting-started-mcp-a2a-adk); [Writing tools for agents](https://www.anthropic.com/engineering/writing-tools-for-agents)
5. **Frameworks and capstone:** compare two runtimes, design your capstone, ship a slice.
   [LangGraph docs](https://docs.langchain.com/oss/python/langgraph/overview); Google's Agent Development Kit codelab above
6. **Evaluation:** test sets, traces, release gates, regression checks.
   [Demystifying evals for AI agents](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents); AI Engineering, evaluation chapters
7. **Production architecture:** deployment, durable state, retries, observability, rollback.
   [Temporal docs](https://docs.temporal.io); [OpenTelemetry docs](https://opentelemetry.io/docs/), GenAI conventions
8. **Scale and cost:** latency, caching, model routing, rate limits, cost per task.
   [Prompt caching docs](https://platform.claude.com/docs/en/build-with-claude/prompt-caching); your provider's pricing and rate-limit pages
9. **Multi-agent design:** orchestration, handoffs, shared state, when one agent is enough.
   [How we built our multi-agent research system](https://www.anthropic.com/engineering/multi-agent-research-system)
10. **Security and governance:** threat model, identity, sandboxing, regulation.
    [OWASP agentic top 10](https://genai.owasp.org/resource/owasp-top-10-for-agentic-applications/); [NIST AI RMF](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.100-1.pdf); [EU AI Act](https://eur-lex.europa.eu/legal-content/EN/AUTO/?uri=CELEX:02024R1689-20260727)
11. **Enterprise view:** reference architecture, build vs. buy, ROI, guardrails, adoption.
    Google Cloud guides above, then the equivalent for your employer's cloud
12. **Portfolio and interviews:** demo, design document, decision records, system design practice.
    Your own records and the 10 job postings

## Done when
You can demo a deployed, tested agent and defend its architecture, risks and cost in a design review.

## Caution
- Check your employer's policy before using company code or data.
- Job-market figures so far are secondary and not architect-specific; your 10 postings should re-weight the weeks.
