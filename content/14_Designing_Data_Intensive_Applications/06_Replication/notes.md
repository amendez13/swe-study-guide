# Replication

Keeping copies of data on several machines for fault tolerance, read scaling and latency. The three designs are single-leader, multi-leader and leaderless. The hard parts are lag, failover and concurrent writes.

## Key points

- **Single leader** — one ordered write log streamed to followers; no conflicts; leader is the bottleneck.
- **Sync versus async** — no loss but blocking, versus fast but possible loss; semi-sync in between.
- **New followers** — consistent snapshot plus log position, then stream; watch replication slots.
- **Catch-up** — resume from the last applied position, unless the leader discarded that log.
- **Failover** — detect, elect, reconfigure, fence; unreplicated writes and split brain are the risks.
- **Replication logs** — statement-based (nondeterminism), WAL shipping (version-coupled), logical (CDC-friendly).
- **Lag guarantees** — read-your-writes, monotonic reads, consistent prefix reads.
- **Multi-leader** — local writes per region and offline clients; conflicts and topology issues.
- **Conflicts** — avoid by routing; LWW loses data; siblings, CRDTs and OT merge.
- **Leaderless** — write to n, wait for w; read repair, hinted handoff, anti-entropy.
- **Quorums** — w + r > n overlap; not linearizable; staleness is hard to monitor.
- **Concurrency** — happens-before versus concurrent; version vectors detect siblings.

## Example

A toy leaderless store with n = 3, w = 2, r = 2 and version numbers:

```python
replicas = [dict(), dict(), dict()]
def write(key, value, version, up=(0, 1, 2)):
    acks = 0
    for i in up:
        replicas[i][key] = (version, value); acks += 1
    return acks >= 2
def read(key, ask=(0, 1)):
    return max(replicas[i].get(key, (0, None)) for i in ask)[1]
write("k", "v1", 1); write("k", "v2", 2, up=(1, 2))     # replica 0 was down for v2
print(read("k", ask=(0, 1)), read("k", ask=(0, 2)), replicas[0]["k"])
# Output:
# v2 v2 (1, 'v1')
```

Any two of the three replicas include one that has v2, which is the quorum overlap; replica 0 still needs repair.

## Prerequisites

- [Topic 5](#14_Designing_Data_Intensive_Applications/05_Encoding_and_Evolution): logs and encodings.
- [Topic 2](#14_Designing_Data_Intensive_Applications/02_Defining_Nonfunctional_Requirements): faults, RPO and RTO.
- Helpful: [replication topologies](#09_System_Design_Interview/09_Consistency_and_Replication/concepts/replication-topologies) and [quorum reads and writes](#09_System_Design_Interview/09_Consistency_and_Replication/concepts/quorum-reads-and-writes) in the system-design course.
