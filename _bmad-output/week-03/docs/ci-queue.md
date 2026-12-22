---
title: CI build queue runbook
allowed_groups: [all-eng]
---
Builds waiting more than 30 minutes mean the ci-runner pool is saturated. Check ci-runner status. If queue depth is over 20, open a cicd ticket. Cancel superseded pipeline runs to free runners.
