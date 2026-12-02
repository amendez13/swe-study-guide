# The Trouble with Distributed Systems — Drills

Answer each drill before reading its answer.

## What do you know after a timeout?

A service sends `POST /refunds` to a payment provider and gets no response within 3 seconds. List what might have happened and what the client should do next.

**Answer**

The request may have been lost, the provider may be down or paused, it may have processed the refund and the response was lost, or the response may still be on its way. The client cannot tell which. It should retry with the same idempotency key, so a refund that already happened is not repeated, back off with jitter, and after a deadline mark the refund "unknown" and reconcile later by querying the provider. See [unreliable networks and the limits of TCP](#14_Designing_Data_Intensive_Applications/09_The_Trouble_with_Distributed_Systems/concepts/unreliable-networks-and-the-limits-of-tcp).

## Fix the timer

This code sometimes reports negative or huge request durations. Why, and what is the fix?

```python
import time
start = time.time()
sum(range(100_000))
elapsed_ms = (time.time() - start) * 1000
print(elapsed_ms >= 0)
# Output:
# True
```

**Answer**

`time.time()` is the wall clock, which NTP can step backwards or forwards, so differences can be negative or inflated (it prints `True` here only because no step happened). Use `time.monotonic()` or `time.perf_counter()` for durations. See [time-of-day versus monotonic clocks](#14_Designing_Data_Intensive_Applications/09_The_Trouble_with_Distributed_Systems/concepts/time-of-day-versus-monotonic-clocks).

## Spot the zombie

A cron-like scheduler uses a 30-second lease in etcd so that only one instance runs jobs. Once, a job ran twice and double-charged customers. Logs show instance A had a 40-second GC pause. Explain the sequence and the fix.

**Answer**

A acquired the lease and started a job, then paused for 40 seconds. The lease expired and B acquired it and ran the job. A then woke up, still believing it held the lease, and finished its run. Fix: have the lease grant return a fencing token (etcd's lease revision), pass it with every write to the billing store, and reject writes with a token lower than the highest seen. Also make the charge idempotent per job run ID. See [distributed locks, leases and fencing](#14_Designing_Data_Intensive_Applications/09_The_Trouble_with_Distributed_Systems/concepts/distributed-locks-leases-and-fencing) and [process pauses](#14_Designing_Data_Intensive_Applications/09_The_Trouble_with_Distributed_Systems/concepts/process-pauses).

## Choose the cluster size

You run etcd for a Kubernetes control plane across three availability zones. Choose between 2, 3, 4 and 5 members and explain.

```python
for n in (2, 3, 4, 5):
    print(n, "members tolerate", (n - 1) // 2, "failures; quorum", n // 2 + 1)
# Output:
# 2 members tolerate 0 failures; quorum 2
# 3 members tolerate 1 failures; quorum 2
# 4 members tolerate 1 failures; quorum 3
# 5 members tolerate 2 failures; quorum 3
```

**Answer**

Three members, one per zone, tolerate one zone failure. Five (2+2+1) tolerate two member failures, though not every two-zone failure, at the cost of slower writes. Even sizes add cost without adding tolerance: 4 tolerates the same single failure as 3. See [knowledge, truth and the majority](#14_Designing_Data_Intensive_Applications/09_The_Trouble_with_Distributed_Systems/concepts/knowledge-truth-and-the-majority).

## Which write wins?

Two app servers write a user's preference to a last-write-wins store. Server P (clock 40 ms fast) writes "dark" at real time 12:00:00.000. Server Q (clock accurate) writes "light" at real time 12:00:00.020. Which value survives?

```python
p_ts = 0.000 + 0.040          # P's timestamp includes its +40 ms skew
q_ts = 0.020
print("dark" if p_ts > q_ts else "light")
# Output:
# dark
```

**Answer**

"dark" survives, even though "light" was written 20 ms later, because P's fast clock gave its write a larger timestamp. Any LWW system with clock skew larger than the gap between writes can drop the later one. Use logical clocks or version checks, or bound skew and wait out uncertainty. See [relying on synchronized clocks](#14_Designing_Data_Intensive_Applications/09_The_Trouble_with_Distributed_Systems/concepts/relying-on-synchronized-clocks).

## Tune the failure detector

A database cluster fails over whenever a leader misses heartbeats for 1 second. During nightly compaction, failovers happen several times, each causing a 20-second write outage. What would you change?

**Answer**

The detector is too aggressive for this environment: compaction or GC makes the leader slow but not dead, so the false positives cost far more than they save. Raise the timeout (for example to 5–10 seconds), use an adaptive detector such as phi accrual, require several consecutive misses, throttle compaction I/O, and check that the heartbeat path is not starved by compaction threads. See [fault detection](#14_Designing_Data_Intensive_Applications/09_The_Trouble_with_Distributed_Systems/concepts/fault-detection) and [timeouts and unbounded delays](#14_Designing_Data_Intensive_Applications/09_The_Trouble_with_Distributed_Systems/concepts/timeouts-and-unbounded-delays).

## Safety or liveness?

Classify each property: (a) a committed write is never lost; (b) every request eventually receives a response; (c) two clients never hold the same lock token; (d) after a partition heals, replicas converge.

**Answer**

(a) Safety. (b) Liveness. (c) Safety. (d) Liveness, since convergence happens "eventually". Safety must hold even during faults; liveness may require faults to end. See [correctness: safety and liveness](#14_Designing_Data_Intensive_Applications/09_The_Trouble_with_Distributed_Systems/concepts/correctness-safety-and-liveness).

## Plan the testing

You have written a new leader-election protocol for an internal queue. Propose a testing plan that would catch rare bugs before production.

**Answer**

(1) Write a TLA+ (or P) specification and model-check the invariant "at most one leader per term" with 3 nodes, message loss and crashes. (2) Run the real code under deterministic simulation with seeded network delays, drops, partitions and clock jumps, for millions of runs, saving failing seeds. (3) Run Jepsen-style tests on a real cluster with `tc netem`, process pauses and kills, checking client histories. (4) Keep chaos experiments running in staging. See [model checking and specification languages](#14_Designing_Data_Intensive_Applications/09_The_Trouble_with_Distributed_Systems/concepts/model-checking-and-specification-languages) and [fault injection and deterministic simulation testing](#14_Designing_Data_Intensive_Applications/09_The_Trouble_with_Distributed_Systems/concepts/fault-injection-and-deterministic-simulation-testing).
