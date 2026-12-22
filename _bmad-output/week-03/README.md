# Week 3: Knowledge architecture (6-8 hours)

## Read (about 2 h)
- Effective context engineering: https://anthropic.com/engineering/effective-context-engineering-for-ai-agents
- AI Engineering (paid), RAG and agents chapters: https://www.oreilly.com/library/view/ai-engineering/9781098166298/

## Build (4-5 h)
1. Add retrieval over a small set of non-confidential documents
2. Write 20 questions with known source passages and measure how often retrieval finds them
3. Add short-term memory, then one long-term fact store
4. Enforce access control at retrieval, and test that a restricted document never appears

## Architecture decision (1 h): save as week-03/adr-003.md
Retrieval, long context or tool lookup for this knowledge?
Record context, options, trade-offs, decision and what would change your mind.

## Check yourself
- [ ] I can separate retrieval failures from generation failures
- [ ] I can explain who may see what, and where that is enforced

Detailed material: [guide.md](guide.md)
