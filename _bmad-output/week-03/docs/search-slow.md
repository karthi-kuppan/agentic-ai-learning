---
title: Search latency runbook
allowed_groups: [all-eng]
---
If search is slow, check the CPU dashboard for the search service first. A slow index rebuild usually finishes within 20 minutes. If p95 latency stays above 2 seconds after that, open an incidents ticket.
