"""A local token bucket that returns 429 + retry-after, to compare retry strategies. No network.

  python3 ratelimit_sim.py
"""
import heapq
import random

CAPACITY, REFILL_PER_S, CLIENTS = 10, 5.0, 100


def simulate(strategy, seed=1):
    rng = random.Random(seed)
    tokens, last, attempts, done, t = CAPACITY, 0.0, 0, [], 0.0
    queue = [(0.0, i, 0) for i in range(CLIENTS)]  # (time, client, retries so far)
    gave_up = 0
    heapq.heapify(queue)
    while queue:
        t, client, tries = heapq.heappop(queue)
        tokens = min(CAPACITY, tokens + (t - last) * REFILL_PER_S)
        last = t
        attempts += 1
        if tokens >= 1:
            tokens -= 1
            done.append(t)
            continue
        if tries >= 8:
            gave_up += 1
            continue
        retry_after = (1 - tokens) / REFILL_PER_S
        if strategy == "immediate":
            wait = 0.01
        elif strategy == "retry-after":
            wait = retry_after
        else:  # retry-after plus exponential backoff with full jitter
            wait = retry_after + rng.uniform(0, min(20, 0.5 * 2 ** tries))
        heapq.heappush(queue, (t + wait, client, tries + 1))
    return len(done), gave_up, attempts, max(done)


print(f"{'strategy':22}{'served':>8}{'gave up':>9}{'attempts':>10}{'last served s':>15}")
for s in ("immediate", "retry-after", "retry-after+jitter"):
    served, gave_up, attempts, end = simulate(s)
    print(f"{s:22}{served:8}{gave_up:9}{attempts:10}{end:15.1f}")
