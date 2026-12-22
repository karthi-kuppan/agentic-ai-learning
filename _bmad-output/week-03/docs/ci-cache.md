---
title: Caching pipeline dependencies
allowed_groups: [all-eng]
---
To speed up builds, cache the package directory with a key made from the lock file hash. A changed lock file makes a new cache entry.
