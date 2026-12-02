# The Trouble with Distributed Systems

Everything that can go wrong once work spans machines: lost and delayed messages, unreliable failure detection, drifting and jumping clocks, process pauses, and nodes that cannot trust their own view. The defenses are timeouts tuned from data, quorums, fencing tokens, explicit system models and deliberate fault testing.

## Key points

- **Partial failure** — some parts fail while others work, nondeterministically.
- **Unreliable networks** — loss, delay and lost replies look identical; TCP is reliable bytes, not reliable operations.
- **Network faults** — common in practice; partitions cause split brain if unhandled.
- **Fault detection** — timeouts on silence; adaptive detectors; false positives are costly.
- **Unbounded delays** — queueing everywhere; measure latency and back off with jitter.
- **Synchronous versus asynchronous networks** — circuits bound delay; packets maximize utilization.
- **Clocks** — wall clocks jump; monotonic clocks measure durations; NTP accuracy is milliseconds.
- **Synchronized clocks** — LWW drops later writes under skew; TrueTime waits out uncertainty.
- **Process pauses** — GC, VM migration and swapping stop code anywhere.
- **Majority** — decisions by quorum; odd cluster sizes.
- **Leases and fencing** — increasing tokens checked by the resource stop zombies.
- **Byzantine faults** — need more than 3f nodes; inside one company use checksums.
- **System models** — partial synchrony and crash-recovery are the usual assumptions.
- **Safety and liveness** — "never bad" versus "eventually good".
- **Testing** — TLA+, Jepsen, chaos engineering, deterministic simulation.

## Example

A toy fencing check in four lines shows why leases need tokens:

```python
highest = 0
def write(token):
    global highest
    if token < highest: return "rejected"
    highest = token; return "accepted"
print([write(t) for t in (5, 6, 5, 7)])        # the second 5 is a paused, stale holder
# Output:
# ['accepted', 'accepted', 'rejected', 'accepted']
```

## Prerequisites

- [Topic 6](#14_Designing_Data_Intensive_Applications/06_Replication): failover and quorums.
- [Topic 8](#14_Designing_Data_Intensive_Applications/08_Transactions): 2PC and coordinator failure.
- Helpful: [distributed system failure modes](#09_System_Design_Interview/15_Distributed_System_Failure_Modes) in the system-design course.
