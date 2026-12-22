---
title: Billing duplicate charge runbook
allowed_groups: [platform-oncall]
---
Duplicate payments: pause the billing retry worker, export the affected payment identifiers, and page the billing owner. Do not refund from the database by hand.
