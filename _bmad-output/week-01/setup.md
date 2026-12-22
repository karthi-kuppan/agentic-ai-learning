# Week 1 setup

## 1. Check permission
Confirm your employer allows the provider you use. Use only made-up or approved data.

## 2. Sign in to the Claude API
You need a Claude Console account, which is separate from claude.ai. API calls are billed to it.

    ant auth login

Alternative: create an API key in the Console and set it in your shell as ANTHROPIC_API_KEY.
Never put a key in the code or in a file you might commit.
If Claude Code warns that its own login is expiring or has ended, run `/login` first;
otherwise it can switch to this sign-in, sending your conversation to the Console organization and billing it.

Check the sign-in (free): `ant models list`

## 3. Limit spending
Set a spending limit in the Console before the first run.
One full run is roughly 250-300 calls (51 questions). I have not measured the cost; expect a few USD at most, and check the current pricing and your Console spending limit first.

## 4. Run
`uv` installs the SDK for you. From this folder:

    uv run compare.py --dry-run   # no API calls
    uv run compare.py             # real, billed

The dry run makes no model calls, so its scores are meaningless.

## 5. Record
Copy the summary into results.md, explain each wrong answer, then update ADR 001.

## Cautions
- The 51 questions (31 incidents) are made up, and the expected queues are judgement calls. Edit any you disagree with.
- Change prompts or keywords on these, then test on new questions you did not tune against.
- Questions are redacted (emails, keys, passwords) before any model call, using labs/redact.py. Question 51 checks that redaction does not hide an incident.
- A failed or slow call (over 10 s) goes to "unsure", meaning on-call.
- Opus calls use server-side fallback, so a refused request may be answered by another model.
