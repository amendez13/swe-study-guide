# Stream Processing

Processing unbounded event streams: how events are transported (queues and logs), how databases become streams (CDC and event sourcing), what stream processors compute, how they reason about time and joins, and how they recover from failures.

## Key points

- **Event streams** — immutable events from producers to consumers; decide overload and crash behavior.
- **Direct messaging versus brokers** — fast but lossy versus buffered and decoupled.
- **Brokers versus databases** — transient delivery versus durable, queryable storage; `SKIP LOCKED` queues.
- **Multiple consumers** — load balancing versus fan-out; acks give at-least-once and can reorder.
- **Log-based brokers** — partitions, offsets, per-key order, retention and replay.
- **Dual writes** — races and partial failures; derive from one ordered log instead.
- **CDC** — read the replication log; initial snapshot; replication slot hazards.
- **Compaction and change streams** — latest value per key; native change feeds.
- **CDC versus event sourcing** — row-level changes versus domain events with intent.
- **Immutability** — state is a view of the log; several views; deletion is hard.
- **Uses** — CEP, stream analytics, materialized views, search on streams, service integration.
- **Time** — event versus processing time, watermarks, stragglers, untrusted device clocks.
- **Windows** — tumbling, hopping, sliding, session.
- **Joins** — stream-stream, stream-table, table-table; time dependence.
- **Fault tolerance** — microbatches, checkpoints, transactions, idempotence, state rebuild.

## Example

Count events per tumbling minute by event time, even when they arrive out of order:

```python
from collections import Counter
arrivals = [125, 61, 130, 59, 180, 65]          # event times in seconds, in arrival order
per_minute = Counter(t // 60 for t in arrivals)
print(sorted(per_minute.items()))
# Output:
# [(0, 1), (1, 2), (2, 2), (3, 1)]
```

## Prerequisites

- [Topic 11](#14_Designing_Data_Intensive_Applications/11_Batch_Processing): batch jobs, shuffles, joins.
- [Topic 6](#14_Designing_Data_Intensive_Applications/06_Replication): replication logs.
- Helpful: [log or queue](#09_System_Design_Interview/11_Message_Queues_and_Async_Processing/concepts/log-or-queue) and [change data capture](#09_System_Design_Interview/13_Storage_and_Data_Processing_at_Scale/concepts/change-data-capture) in the system-design course.
