# Stream Processing — Drills

Answer each drill before reading its answer.

## Queue or log?

Choose RabbitMQ/SQS-style queues or a Kafka-style log for each: (a) resizing uploaded images, each taking 2–20 seconds; (b) feeding every order change to search, analytics and fraud services, each consuming independently; (c) per-account balance updates that must be applied in order and replayed after a bug.

**Answer**

(a) A queue: independent jobs of uneven duration, per-message acks and many competing workers, with no ordering needed. (b) A log: fan-out to several consumer groups, each with its own offset and the ability to replay. (c) A log partitioned by account ID: per-key order within a partition, retention for replay, and a single consumer per partition. See [log-based message brokers](#14_Designing_Data_Intensive_Applications/12_Stream_Processing/concepts/log-based-message-brokers).

## Why did order break?

A RabbitMQ queue holds status updates for one shipment: `picked`, `packed`, `shipped`. Three consumers share the queue. The shipment ends up showing `packed`. Explain.

**Answer**

With competing consumers, consumer 1 took `picked`, consumer 2 took `packed`, and consumer 3 took `shipped`. Consumer 3 finished first, and consumer 2 finished last, or crashed and its message was redelivered late, overwriting the status with `packed`. Route all updates for one shipment to one consumer (consistent-hash exchange, or a log partitioned by shipment ID), or make the update conditional on a sequence number. See [multiple consumers, acknowledgments and redelivery](#14_Designing_Data_Intensive_Applications/12_Stream_Processing/concepts/multiple-consumers-acknowledgments-and-redelivery).

## Replace the dual write

A product service updates Postgres and then calls Elasticsearch's index API. Searches sometimes show old prices for hours. Redesign it.

**Answer**

Stop dual writing. Capture changes from Postgres's WAL with Debezium into a Kafka topic keyed by product ID, and run a consumer that upserts documents into Elasticsearch in log order, using the change's LSN or a version number with external versioning so stale updates are ignored. Bootstrap with Debezium's initial snapshot. Monitor consumer lag and the replication slot's retained WAL. See [keeping systems in sync](#14_Designing_Data_Intensive_Applications/12_Stream_Processing/concepts/keeping-systems-in-sync) and [change data capture](#14_Designing_Data_Intensive_Applications/12_Stream_Processing/concepts/change-data-capture).

## Compact the log

What does a compacted topic contain after compaction, for these records in order?

```python
records = [("u1", "a"), ("u2", "b"), ("u1", "c"), ("u3", "d"), ("u2", None), ("u1", "e")]
latest = {}
for k, v in records: latest[k] = v
print({k: v for k, v in latest.items() if v is not None})
# Output:
# {'u1': 'e', 'u3': 'd'}
```

**Answer**

Only the latest value per key survives: `u1 → e` and `u3 → d`. `u2`'s tombstone deletes it (the tombstone itself is kept for `delete.retention.ms` so consumers see the delete, then removed). A new consumer reading from offset 0 gets the current state. See [log compaction and change stream APIs](#14_Designing_Data_Intensive_Applications/12_Stream_Processing/concepts/log-compaction-and-change-stream-apis).

## Fake spike

A dashboard counts checkouts per minute by processing time. After a 15-minute consumer outage, it shows zero for 15 minutes and then a single minute with 15 times normal traffic. Fix it.

**Answer**

Count by event time (the checkout's own timestamp), not by when the processor saw it. During catch-up, events land in their original minutes. Use a watermark with some allowed lateness to decide when to emit each minute, and update or annotate minutes that receive late events. See [reasoning about time](#14_Designing_Data_Intensive_Applications/12_Stream_Processing/concepts/reasoning-about-time).

## Pick the window

Choose a window type for each: (a) API requests per minute per customer for billing; (b) a 10-minute moving average of CPU, updated every minute; (c) user visits to a website; (d) "alert if two withdrawals from one card happen within 2 minutes of each other".

**Answer**

(a) Tumbling one-minute windows. (b) Hopping windows of 10 minutes advancing by 1 minute. (c) Session windows with an inactivity gap, such as 30 minutes. (d) A sliding window or interval join of 2 minutes per card. See [types of windows](#14_Designing_Data_Intensive_Applications/12_Stream_Processing/concepts/types-of-windows).

## Which join?

You need: (a) each payment event enriched with the merchant's current risk tier; (b) the fraction of search result impressions that were clicked within 30 minutes; (c) a continuously updated table of "customer with their latest address and their open orders count". Name the join type and the state it keeps.

**Answer**

(a) Stream-table join: keep a local copy of merchants fed by its CDC stream, and decide whether you want the tier as of the payment time (versioned table) or now. (b) Stream-stream window join on impression ID with a 30-minute window: keep both sides' unmatched events for 30 minutes. (c) Table-table join: keep both changelog tables (addresses, order counts) as state and emit updated rows whenever either side changes. See [stream joins](#14_Designing_Data_Intensive_Applications/12_Stream_Processing/concepts/stream-joins).

## Exactly once?

A Flink job with checkpointing every 30 seconds reads from Kafka, keeps counts in state and, for each alert, sends an email through an HTTP API. After a crash, some customers receive the same email twice. The team expected exactly-once. Explain and fix.

**Answer**

Flink's exactly-once covers its state and input offsets: after a crash it restores the last checkpoint and reprocesses events since then, re-running side effects such as the HTTP call. Make the side effect idempotent (send an idempotency key derived from the alert's event ID, which the email service or a dedupe table checks), or write alerts to a Kafka topic with a transactional sink and have a separate sender that deduplicates by key. See [fault tolerance: checkpoints and atomic commit](#14_Designing_Data_Intensive_Applications/12_Stream_Processing/concepts/fault-tolerance-checkpoints-and-atomic-commit) and [idempotence and rebuilding state](#14_Designing_Data_Intensive_Applications/12_Stream_Processing/concepts/idempotence-and-rebuilding-state).
