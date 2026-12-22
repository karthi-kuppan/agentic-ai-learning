# Week 10: Security and governance (6-8 hours)

## Read (about 2 h)
- OWASP agentic top 10: https://genai.owasp.org/resource/owasp-top-10-for-agentic-applications/
- NIST AI RMF: https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.100-1.pdf (AI RMF 1.0)
- EU AI Act: https://eur-lex.europa.eu/legal-content/EN/AUTO/?uri=CELEX:02024R1689-20260727 (consolidated text)

## Build (4-5 h)
1. Draw a threat model of the capstone: data, tools, identities, trust boundaries
2. Test prompt injection through documents and tool results, only on your own system
3. Give the agent least privilege and sandbox any code execution
4. Write a risk register with owners and a way to switch the agent off

## Architecture decision (1 h): save as week-10/adr-010.md
What can the agent never do, and what enforces it?
Record context, options, trade-offs, decision and what would change your mind.

## Check yourself
- [ ] My controls hold even if the model is fooled
- [ ] I know which questions need legal advice

Detailed material: [guide.md](guide.md)
