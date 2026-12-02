# Consistency and Consensus

Strong guarantees built from unreliable parts: linearizability, logical clocks, ID generation and consensus, plus what each costs.

## Key points

- **Linearizability** — one-copy semantics with real-time recency on a single object.
- **Versus serializability** — transactions in some serial order versus real-time recency; both together is strict serializability.
- **When needed** — locks, leader election, uniqueness, cross-channel races.
- **Implementations** — leader reads and consensus can be linearizable; multi-leader and plain quorums generally are not.
- **CAP** — consistent or available during a partition; the everyday cost is latency.
- **IDs** — UUIDs and Snowflake IDs are unique but not ordered across nodes.
- **Logical clocks** — Lamport and HLC give causal total order; vector clocks detect concurrency.
- **Linearizable IDs** — a consensus-backed counter, served in batches.
- **Consensus** — agreement, integrity, validity, termination; equivalent to CAS, shared logs, fetch-and-add and atomic commit.
- **Raft and friends** — terms, majority votes, up-to-date check, majority commit.
- **Subtleties** — membership changes, snapshots, leader reads, duplicate commands, election storms.
- **Costs** — majority round trips, minority unavailable, no write scaling.
- **Coordination services** — etcd, ZooKeeper, Consul for small critical metadata.

## Example

Hybrid logical clock update rules:

```python
def hlc_send(local, wall):
    l, c = local
    return (wall, 0) if wall > l else (l, c + 1)
def hlc_recv(local, msg, wall):
    l = max(local[0], msg[0], wall)
    if l == local[0] == msg[0]: c = max(local[1], msg[1]) + 1
    elif l == local[0]: c = local[1] + 1
    elif l == msg[0]: c = msg[1] + 1
    else: c = 0
    return (l, c)
sent = hlc_send((1000, 0), wall=1005)            # sender's clock reads 1005 ms
print(sent, hlc_recv((990, 4), sent, wall=998))  # receiver's clock is behind
# Output:
# (1005, 0) (1005, 1)
```

The receiver jumps ahead to the sender's time and adds a counter, so the receive is ordered after the send even though its physical clock is slower.

## Prerequisites

- [Topic 9](#14_Designing_Data_Intensive_Applications/09_The_Trouble_with_Distributed_Systems): clocks, pauses, fencing, majorities.
- [Topic 6](#14_Designing_Data_Intensive_Applications/06_Replication): leaders, quorums, version vectors.
- Helpful: [linearizability](#09_System_Design_Interview/09_Consistency_and_Replication/concepts/linearizability) and [consensus algorithms](#09_System_Design_Interview/16_Transactions_and_Concurrency_Control/concepts/consensus-algorithms) in the system-design course.
