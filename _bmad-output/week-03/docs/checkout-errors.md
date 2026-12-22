---
title: Checkout 5xx runbook
allowed_groups: [all-eng]
---
When checkout returns 5xx errors, open an incidents ticket with priority high. Then compare the error start time with the last deploy. If they line up, roll back with the deploy job named checkout-rollback. Post an update in the incident channel every 15 minutes.
