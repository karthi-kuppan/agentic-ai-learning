---
title: Missing build artifact in deploy job
allowed_groups: [all-eng]
---
A deploy job that fails with a missing artifact usually means the build stage expired it. Artifacts are kept for 7 days. Re-run the build stage, then the deploy job.
