# Stream Processing

## Transmitting event streams

Batch jobs assume bounded input, but real data arrives continuously: clicks, payments, sensor readings and database changes never stop. Stream processing handles this unbounded input incrementally, processing each event shortly after it happens instead of waiting for a daily batch. An event is a small, immutable record of something that happened at a point in time, usually with a timestamp, encoded as JSON, Avro or Protobuf. A producer (publisher) writes it once, and possibly many consumers (subscribers) process it. Related events are grouped into a topic or stream.

In principle, consumers could poll a database table for new rows, but polling is either slow (infrequent polls add delay) or expensive (frequent polls mostly find nothing), and databases are not designed to notify many subscribers. Dedicated messaging infrastructure pushes events to consumers or lets them fetch efficiently. Two design questions decide what kind of system you need. What happens when producers send faster than consumers can process: drop messages, buffer them in a queue (and how big), or apply backpressure to slow the producer? And what happens if nodes crash: can messages be lost? In interviews, ask both questions before picking Kafka, RabbitMQ or SQS.

```python
from collections import deque
buffer, CAP, dropped = deque(), 3, 0
def produce(ev):                                # producer faster than consumer
    global dropped
    if len(buffer) >= CAP:
        dropped += 1                            # policy choice: drop, block (backpressure) or grow the buffer
    else:
        buffer.append(ev)
for i in range(5): produce({"event": "click", "seq": i})
print(len(buffer), "buffered,", dropped, "dropped")
# Output:
# 3 buffered, 2 dropped
```

Event streams carry immutable records from producers to many consumers, and every messaging design must decide how to handle overload and crashes.

![Transmitting event streams](/content/14_Designing_Data_Intensive_Applications/12_Stream_Processing/diagrams/streams-1-transmitting-event-streams.png)

*Source: [`diagrams/streams.drawio`](/content/14_Designing_Data_Intensive_Applications/12_Stream_Processing/diagrams/streams.drawio), page 1.*

## Direct messaging and message brokers

Some systems send messages directly from producer to consumer without an intermediary. UDP multicast is used in financial market data feeds where low latency matters more than reliability. Brokerless libraries such as ZeroMQ and nanomsg do publish/subscribe over TCP. Metrics agents such as StatsD send UDP packets, and webhooks are HTTP callbacks to a consumer's URL. These are fast and simple, but they require the application to handle loss: if a consumer is offline, it misses messages, and if a producer crashes, its buffered messages are gone.

A message broker (message queue) is a server that producers write to and consumers read from. It is essentially a database optimized for message streams. Centralizing data there means clients can come and go, the broker deals with durability, either in memory or on disk depending on configuration, and consumers are decoupled from producers: the producer only waits for the broker to accept the message, and consumption is asynchronous. RabbitMQ, ActiveMQ/Artemis, Amazon SQS, Google Pub/Sub, NATS JetStream and Azure Service Bus are common brokers. They usually implement standards such as AMQP or JMS. In interviews, say why you need a broker: buffering, decoupling, fan-out and durability.

```text
direct (UDP multicast, ZeroMQ, webhooks)     broker (RabbitMQ, SQS, Pub/Sub)
low latency, no extra hop                    one extra hop, durable buffer
offline consumer misses messages             messages wait for the consumer
producer must retry / handle loss            broker handles redelivery
```

Direct messaging is fast but loses messages when either side is down, while a broker buffers, decouples and redelivers messages at the cost of an extra hop.

![Direct messaging and message brokers](/content/14_Designing_Data_Intensive_Applications/12_Stream_Processing/diagrams/streams-2-direct-messaging-and-message-brokers.png)

*Source: [`diagrams/streams.drawio`](/content/14_Designing_Data_Intensive_Applications/12_Stream_Processing/diagrams/streams.drawio), page 2.*

## Message brokers compared to databases

Traditional brokers look like databases but behave differently. Most delete a message once a consumer acknowledges it, so they are poor for long-term storage. They assume queues are short; if consumers fall far behind and messages pile up, throughput can degrade as the broker spills to disk. They support subscribing to topics matching a pattern, but not arbitrary queries over the data. And they notify clients when new data arrives, while a database query returns a point-in-time snapshot and needs polling to see changes.

These differences reflect the job: a broker moves messages from producers to consumers and forgets them, while a database keeps data until it is explicitly deleted and answers questions about it. That is why "use the database as a queue" (a `jobs` table polled with `SELECT ... FOR UPDATE SKIP LOCKED`) works at modest scale and is a respected pattern in Postgres (Oban, Solid Queue, river), while a broker is better at high throughput, fan-out and push delivery. [Log-based brokers](#14_Designing_Data_Intensive_Applications/12_Stream_Processing/concepts/log-based-message-brokers) blur the line by keeping messages for days or forever. In interviews, if the system already has Postgres and needs a few hundred jobs per second, a table-backed queue is a reasonable answer.

```sql
-- postgres
CREATE TABLE jobs(id serial PRIMARY KEY, payload text, done boolean DEFAULT false);
INSERT INTO jobs(payload) VALUES ('resize:1'), ('resize:2'), ('resize:3');
-- each worker claims one job without blocking on rows other workers hold
SELECT id, payload FROM jobs WHERE NOT done ORDER BY id FOR UPDATE SKIP LOCKED LIMIT 1;
-- Output:
-- 1|resize:1
```

Brokers delete acknowledged messages, assume short queues and push notifications, while databases keep and query data; a table with `SKIP LOCKED` is a fine queue at modest scale.

![Message brokers compared to databases](/content/14_Designing_Data_Intensive_Applications/12_Stream_Processing/diagrams/streams-3-message-brokers-compared-to-databases.png)

*Source: [`diagrams/streams.drawio`](/content/14_Designing_Data_Intensive_Applications/12_Stream_Processing/diagrams/streams.drawio), page 3.*

## Multiple consumers, acknowledgments and redelivery

When several consumers read the same topic, there are two patterns. With load balancing (competing consumers), each message goes to one consumer, which spreads expensive processing over workers; examples are RabbitMQ consumers sharing a queue and SQS workers. With fan-out, each message goes to every subscribing group, so independent systems such as search indexing, analytics and email all see every event; examples are RabbitMQ exchanges bound to several queues, SNS to SQS, and separate consumer groups in Kafka. The two combine: several groups, each load-balanced across its members.

Consumers can crash mid-message, so brokers use acknowledgments. A message is removed only after the consumer explicitly acknowledges it; if the connection closes or a visibility timeout expires without an ack (SQS's default is 30 seconds), the broker redelivers it to another consumer. That gives at-least-once delivery, so processing must tolerate duplicates. Redelivery combined with load balancing also breaks ordering: if consumer 2 crashes while processing message m3, m3 is redelivered after m4 and m5 have already been processed. Use separate queues per key or a [log-based broker](#14_Designing_Data_Intensive_Applications/12_Stream_Processing/concepts/log-based-message-brokers) when per-key order matters. Repeatedly failing messages should go to a [dead-letter queue](#09_System_Design_Interview/11_Message_Queues_and_Async_Processing/concepts/dead-letter-queue) instead of blocking the queue.

```python
from collections import deque
queue, processed = deque(["m1", "m2", "m3", "m4", "m5"]), []
inflight = {}
for consumer, msg in [("c1", queue.popleft()), ("c2", queue.popleft()), ("c2", queue.popleft())]:
    inflight[msg] = consumer
processed += ["m1", "m2"]; del inflight["m1"], inflight["m2"]   # acked
queue.extend(inflight)                                          # c2 crashed holding m3: redelivered
processed += list(queue)                                        # m4, m5, then m3 again
print(processed)
# Output:
# ['m1', 'm2', 'm4', 'm5', 'm3']
```

Brokers either load-balance messages across consumers or fan them out to every group, and ack-based redelivery gives at-least-once delivery that can reorder messages.

![Multiple consumers, acknowledgments and redelivery](/content/14_Designing_Data_Intensive_Applications/12_Stream_Processing/diagrams/streams-4-multiple-consumers-acknowledgments-and.png)

*Source: [`diagrams/streams.drawio`](/content/14_Designing_Data_Intensive_Applications/12_Stream_Processing/diagrams/streams.drawio), page 4.*

## Log-based message brokers

A log-based broker stores messages in an append-only log on disk, like a database's write-ahead log. Producers append to the end; consumers read sequentially and remember their position (offset); reading does not delete anything. To scale, a topic is split into partitions, each an independent log on different brokers, and messages with the same key go to the same partition, so they stay in order. Apache Kafka, Amazon Kinesis Data Streams, Apache Pulsar (with BookKeeper), Redpanda and Azure Event Hubs work this way. Each partition is replicated with a leader and followers.

Logs change the trade-offs compared with traditional messaging. Within a consumer group, each partition is assigned to one consumer, so per-key order is preserved and the broker only tracks one offset per partition per group. But parallelism is capped by the number of partitions, and one slow message blocks its partition (head-of-line blocking). Messages are retained by time or size, often for days, or forever with tiered storage, so a consumer that falls behind can catch up, a new consumer can read from the beginning, and you can replay after a bug by resetting offsets. Throughput is very high, millions of messages per second per cluster, because everything is sequential I/O. In interviews: choose a log for high-throughput, ordered, replayable event streams; choose a queue for per-message work distribution with independent acks.

```python
log = {0: [], 1: []}                                   # topic with 2 partitions
def produce(key, value): log[hash(key) % 2].append((key, value))
for i, k in enumerate(["acct7", "acct9", "acct7", "acct7"]): produce(k, f"op{i}")
offsets = {"billing": {0: 0, 1: 0}}                    # each group tracks its own offset per partition
p = hash("acct7") % 2
print([v for k, v in log[p] if k == "acct7"], "order preserved per key")
offsets["billing"][p] = len(log[p])                    # consume, then commit offset; data stays for replay
# Output:
# ['op0', 'op2', 'op3'] order preserved per key
```

Log-based brokers append messages to partitioned, replicated logs that consumers read by offset, giving per-key ordering, high throughput and replay, with parallelism capped by partition count.

![Log-based message brokers](/content/14_Designing_Data_Intensive_Applications/12_Stream_Processing/diagrams/streams-5-log-based-message-brokers.png)

*Source: [`diagrams/streams.drawio`](/content/14_Designing_Data_Intensive_Applications/12_Stream_Processing/diagrams/streams.drawio), page 5.*

## Keeping systems in sync

Most applications store the same data in several systems: the database of record, a cache, a search index, a warehouse, and a recommendation feature store. When data changes, all of them must be updated. A batch job that periodically dumps and reloads the data is simple but slow. The tempting alternative is dual writes, where application code writes to the database and then to the search index, but it is fragile.

Dual writes go wrong in two ways. With a race condition, two clients update the same item concurrently, and their writes reach the database in one order and the index in the other, so the two systems permanently disagree with no error raised. With partial failure, the database write succeeds but the index write fails, or the process crashes between them, and the systems diverge until someone notices. Making both writes atomic would need distributed transactions across heterogeneous systems, which are fragile ([XA](#14_Designing_Data_Intensive_Applications/08_Transactions/concepts/xa-transactions-across-different-systems)). The robust approach is to make one system the leader for ordering, the database, and derive everything else from its ordered change log. That is [change data capture](#14_Designing_Data_Intensive_Applications/12_Stream_Processing/concepts/change-data-capture). In interviews, call out dual writes explicitly as an anti-pattern.

```python
db, index = {}, {}
# Two concurrent updates to item 5; network delays reorder them on the way to the index.
db_order = [("A", "price=10"), ("B", "price=12")]
index_order = [("B", "price=12"), ("A", "price=10")]
for _, v in db_order: db[5] = v
for _, v in index_order: index[5] = v
print("db:", db[5], "| index:", index[5], "| consistent:", db[5] == index[5])
# Output:
# db: price=12 | index: price=10 | consistent: False
```

Dual writes to several systems diverge through races and partial failures, so derive secondary systems from one ordered change log instead.

![Keeping systems in sync](/content/14_Designing_Data_Intensive_Applications/12_Stream_Processing/diagrams/streams-6-keeping-systems-in-sync.png)

*Source: [`diagrams/streams.drawio`](/content/14_Designing_Data_Intensive_Applications/12_Stream_Processing/diagrams/streams.drawio), page 6.*

## Change data capture

Change data capture (CDC) observes every change written to a database and publishes it as a stream that other systems consume in the same order. The database becomes the leader, and the search index, cache and warehouse become followers, much like log-based replication but feeding heterogeneous systems. Because all changes come from one ordered log, the race and partial-failure problems of dual writes disappear: each consumer applies the same changes in the same order and resumes from its offset after a crash.

The best CDC reads the database's replication log rather than polling or using triggers. Debezium reads the Postgres WAL through logical decoding (a replication slot with `pgoutput`), the MySQL binlog in row format, MongoDB change streams, and SQL Server's CDC tables, and publishes per-table topics to Kafka. Cloud services (AWS DMS, Google Datastream) and tools such as Maxwell and Fivetran do similar work. A log usually does not contain the whole history, so a new consumer starts with an initial snapshot: Debezium takes a consistent snapshot of existing rows, recording the log position, and then streams changes from that position; incremental snapshots (watermark-based) avoid long locks. CDC is asynchronous, so consumers lag a little, and an abandoned replication slot makes Postgres retain WAL until its disk fills. In interviews, CDC plus Kafka is the standard answer for keeping search indexes and caches in sync.

```python
wal = [(101, "insert", 1, {"name": "kettle", "price": 30}),
       (102, "update", 1, {"name": "kettle", "price": 25}),
       (103, "insert", 2, {"name": "lamp", "price": 40}),
       (104, "delete", 2, None)]
search_index, last_lsn = {}, 0
for lsn, op, key, row in wal:                     # consumer applies changes in log order
    if op == "delete": search_index.pop(key, None)
    else: search_index[key] = row
    last_lsn = lsn                                # persist offset to resume after a crash
print(search_index, last_lsn)
# Output:
# {1: {'name': 'kettle', 'price': 25}} 104
```

Change data capture streams a database's committed changes from its replication log, after an initial snapshot, so other systems can follow it in order without dual writes.

![Change data capture](/content/14_Designing_Data_Intensive_Applications/12_Stream_Processing/diagrams/streams-7-change-data-capture.png)

*Source: [`diagrams/streams.drawio`](/content/14_Designing_Data_Intensive_Applications/12_Stream_Processing/diagrams/streams.drawio), page 7.*

## Log compaction and change stream APIs

If a CDC topic keeps every change forever, it grows without bound; if it keeps only a week, a new consumer cannot rebuild full state from it. Log compaction solves this for keyed data. The broker periodically removes older records for each key, keeping only the latest value, and a record with a null value (a tombstone) deletes the key after a retention period. Kafka supports this with `cleanup.policy=compact`. A compacted topic's size is proportional to the current dataset, not the number of writes, so a new consumer can read it from offset 0 to get a full snapshot and then keep consuming, without querying the source database. Kafka Streams and Kafka Connect use compacted topics to store state and offsets.

Databases increasingly expose change streams as a first-class API, instead of making you parse internal logs. MongoDB has change streams; DynamoDB Streams emit item-level changes; Google Spanner and CockroachDB offer changefeeds; Firestore and RethinkDB push query results to clients; Postgres offers logical replication publications and `LISTEN/NOTIFY` for small notifications. Some designs go further and make the log the primary interface: write to Kafka first, and the database becomes a materialized view of the topic. In interviews, mention compaction when a consumer needs to bootstrap full state from a topic.

```python
log = [("sku1", 10), ("sku2", 5), ("sku1", 8), ("sku3", 2), ("sku2", None)]   # None = tombstone
latest = {}
for k, v in log: latest[k] = v                       # compaction keeps the last record per key
compacted = [(k, v) for k, v in latest.items() if v is not None]
print(compacted)
# Output:
# [('sku1', 8), ('sku3', 2)]
```

Log compaction keeps only the latest record per key, so a topic can bootstrap full state, and many databases now expose change streams directly.

![Log compaction and change stream APIs](/content/14_Designing_Data_Intensive_Applications/12_Stream_Processing/diagrams/streams-8-log-compaction-and-change-stream-apis.png)

*Source: [`diagrams/streams.drawio`](/content/14_Designing_Data_Intensive_Applications/12_Stream_Processing/diagrams/streams.drawio), page 8.*

## CDC versus event sourcing

Change data capture and event sourcing both store changes as a log, but at different levels. CDC captures low-level state changes from a mutable database (row 42's `status` changed from `paid` to `shipped`); the application is unaware and keeps using the database normally, and the log is a by-product. Event sourcing makes the application write high-level, immutable domain events (`OrderShipped` with carrier and tracking number) as its primary record; the current state is derived by replaying them, and the events express intent, not just the resulting row.

The difference shows in compaction and evolution. A CDC record for a key contains the full new row, so older records for that key can be discarded by log compaction. An event-sourced log needs the complete history, because later events only make sense relative to earlier ones, so you snapshot derived state rather than compacting events. Event schemas are a public contract that must evolve compatibly forever, while CDC topics mirror table schemas and change when tables change, which can couple consumers to internal schemas; the outbox pattern publishes curated events through CDC to avoid that. In interviews, choose CDC to integrate existing systems with minimal code change, and event sourcing when the domain benefits from an explicit, auditable history of intent. See [event sourcing and CQRS](#14_Designing_Data_Intensive_Applications/03_Data_Models_and_Query_Languages/concepts/event-sourcing-and-cqrs).

```text
                    CDC                                   event sourcing
written by          database (side effect of writes)      application, deliberately
granularity         row-level state change                domain event with intent
needs full history  no (latest per key suffices)          yes (snapshots, not compaction)
coupling            consumers see table schema            consumers see event contract
```

CDC streams low-level row changes from a mutable database, while event sourcing records high-level immutable domain events as the primary source of truth.

![CDC versus event sourcing](/content/14_Designing_Data_Intensive_Applications/12_Stream_Processing/diagrams/streams-9-cdc-versus-event-sourcing.png)

*Source: [`diagrams/streams.drawio`](/content/14_Designing_Data_Intensive_Applications/12_Stream_Processing/diagrams/streams.drawio), page 9.*

## State, streams and immutability

Databases usually store current state: the latest value of each row, overwritten in place. But current state is the result of applying a sequence of changes over time, and the change log is the more fundamental record. A database table is a cache of the latest value per key in the log, and the log can rebuild it at any time. Git works the same way: the commit history is the record, and the files in your working tree are derived from it.

Immutable event logs have practical advantages. They make auditing and debugging possible (you can see how the state came to be). They capture information that overwriting loses, such as a support ticket that bounced between three teams before landing with the right one. Several read-optimized views can be derived from one log, so a new feature can build its own view by replaying history, a pattern related to [CQRS](#14_Designing_Data_Intensive_Applications/03_Data_Models_and_Query_Languages/concepts/event-sourcing-and-cqrs). Concurrency control gets simpler, since appending a single event is atomic and a single-threaded consumer per partition applies events in order. Immutability has limits, though. Workloads with high update or delete rates make the history large and compaction important. And sometimes data really must be deleted for privacy, legal or safety reasons, which needs log rewriting, per-user encryption keys or careful excision from backups.

```python
events = [("assigned", "billing"), ("assigned", "network"), ("assigned", "billing"), ("assigned", "accounts")]
current_team = events[-1][1]                               # view 1: current state, what a table would keep
handoffs = len(events) - 1                                 # view 2: routing quality, lost by overwriting
teams_seen = sorted({team for _, team in events})          # view 3: who touched the ticket
print(current_team, handoffs, teams_seen)
# Output:
# accounts 3 ['accounts', 'billing', 'network']
```

Current state is a derived view of an immutable change log, which enables auditing and multiple views, but large update volumes and legal deletion need compaction or excision.

![State, streams and immutability](/content/14_Designing_Data_Intensive_Applications/12_Stream_Processing/diagrams/streams-10-state-streams-and-immutability.png)

*Source: [`diagrams/streams.drawio`](/content/14_Designing_Data_Intensive_Applications/12_Stream_Processing/diagrams/streams.drawio), page 10.*

## Uses of stream processing: CEP and stream analytics

A stream processor reads one or more streams, transforms, filters, joins and aggregates them, and writes results to other streams, databases or alerting systems. One use is complex event processing (CEP), which searches for patterns of events, for example "three failed logins from different countries within 5 minutes" or "card used at two stores 500 km apart within 10 minutes". The queries are long-lived and the events flow past them, the reverse of a database where data is stored and queries are transient. Flink CEP and Esper implement pattern matching, and SQL standardized it as `MATCH_RECOGNIZE`.

The other common use is stream analytics: aggregations and statistics over windows, such as orders per minute, p99 latency over the last 5 minutes, rolling averages, and comparing current rates with the same hour last week to detect anomalies. Approximate algorithms are often used, such as HyperLogLog for distinct counts, Count-Min Sketch for frequencies and t-digest for percentiles. Apache Flink, Kafka Streams, Spark Structured Streaming, Apache Beam/Google Dataflow, Materialize and RisingWave are common engines, and many offer streaming SQL. In interviews, name the window and the output sink, for example "a one-minute tumbling count per merchant written to a time-series database, with alerts when it drops by 50%".

```python
from collections import deque
WINDOW_S, LIMIT = 300, 3
failed = {}
def on_failed_login(user, ts, country):
    q = failed.setdefault(user, deque())
    q.append((ts, country))
    while q and q[0][0] < ts - WINDOW_S: q.popleft()          # keep only the last 5 minutes
    return len(q) >= LIMIT and len({c for _, c in q}) >= 2
alerts = [on_failed_login("u1", t, c) for t, c in [(0, "DE"), (60, "DE"), (90, "BR"), (500, "DE")]]
print(alerts)
# Output:
# [False, False, True, False]
```

Stream processors run long-lived queries over moving data, either matching event patterns (CEP) or computing windowed aggregates for analytics and alerting.

![Uses of stream processing: CEP and stream analytics](/content/14_Designing_Data_Intensive_Applications/12_Stream_Processing/diagrams/streams-11-uses-of-stream-processing-cep-and-stream.png)

*Source: [`diagrams/streams.drawio`](/content/14_Designing_Data_Intensive_Applications/12_Stream_Processing/diagrams/streams.drawio), page 11.*

## Uses of stream processing: views, search and services

Streams can keep materialized views up to date: a cache, a search index, a per-user feed or an aggregate table that reflects the latest data, as in CDC consumers and Kafka Streams' `KTable`. Unlike most analytics, which only need recent windows, a materialized view may depend on all events since the beginning, so the processor keeps state for every key. Systems such as Materialize, RisingWave, Flink SQL and ksqlDB maintain SQL views incrementally from streams.

Search on streams inverts a search engine: stored queries are matched against each new document as it arrives, as in a job-board alert ("tell me about new senior Go roles in Berlin") or a media-monitoring service. Elasticsearch's percolator indexes the queries instead of the documents to do this efficiently. Streams also connect services in event-driven architectures: instead of a synchronous RPC to the catalog service for the current price on every checkout, the checkout service can subscribe to price-change events and keep a local copy, removing a network call from the critical path and a runtime dependency, at the cost of slightly stale data. Actor frameworks and stream processors overlap here, but stream processors give stronger guarantees about ordering and fault-tolerant state. In interviews, consider "subscribe and keep a local view" as an alternative to "call another service on every request".

```python
saved_searches = {"q1": lambda d: d["level"] == "senior" and "Go" in d["skills"] and d["city"] == "Berlin",
                  "q2": lambda d: d["remote"]}
new_posting = {"id": 77, "level": "senior", "skills": ["Go", "Kafka"], "city": "Berlin", "remote": False}
print([q for q, match in saved_searches.items() if match(new_posting)])   # percolate the document
# Output:
# ['q1']
```

Streams maintain materialized views, match new documents against stored searches, and let services keep local copies of other services' data instead of calling them synchronously.

![Uses of stream processing: views, search and services](/content/14_Designing_Data_Intensive_Applications/12_Stream_Processing/diagrams/streams-12-uses-of-stream-processing-views-search-and.png)

*Source: [`diagrams/streams.drawio`](/content/14_Designing_Data_Intensive_Applications/12_Stream_Processing/diagrams/streams.drawio), page 12.*

## Reasoning about time

Stream processing constantly deals with time ("per minute", "in the last hour"), and there are two clocks to choose from. Event time is when the event actually happened, stamped by the device or service that created it. Processing time is when the stream processor sees it. They can differ by seconds or days: a phone buffers events while offline, a consumer restarts and processes a backlog, or a network delay holds a batch. Windowing by processing time is simple but wrong whenever there is a delay; for example, a consumer restart that processes 20 minutes of backlog in 1 minute shows a fake traffic spike.

Windowing by event time is correct but raises a question: when is a window complete? Events can arrive late (stragglers), so the processor needs a policy. A watermark is the processor's estimate that no events older than time T are still expected; Flink and Beam generate watermarks, for example "maximum event time seen minus 30 seconds". After the watermark passes a window's end, you either ignore late events (counting them in a metric), or emit a correction with an updated result, or keep windows open for allowed lateness. Which clock to trust is another problem: device clocks are often wrong. A common approach records three timestamps (event time from the device clock, send time from the device clock and receive time from the server clock) and corrects for the offset between device and server. In interviews, always ask "event time or processing time?" and say how you handle late data.

```python
events = [("e1", 70), ("e2", 130), ("e3", 55), ("e4", 140)]    # (id, event time in seconds)
watermark_lag, max_seen, windows, late = 30, 0, {}, []
for eid, t in events:
    max_seen = max(max_seen, t)
    watermark = max_seen - watermark_lag                       # "nothing older than this is expected"
    start = t // 60 * 60
    if start + 60 <= watermark:                                # its one-minute window already closed
        late.append(eid); continue
    windows.setdefault(start, []).append(eid)
print(windows, "late:", late)
# Output:
# {60: ['e1'], 120: ['e2', 'e4']} late: ['e3']
```

Use event time for correct windows, watermarks to decide when windows are complete, and an explicit policy for late events and untrustworthy device clocks.

![Reasoning about time](/content/14_Designing_Data_Intensive_Applications/12_Stream_Processing/diagrams/streams-13-reasoning-about-time.png)

*Source: [`diagrams/streams.drawio`](/content/14_Designing_Data_Intensive_Applications/12_Stream_Processing/diagrams/streams.drawio), page 13.*

## Types of windows

Windows group events by time so you can aggregate an unbounded stream. A tumbling window has a fixed length and no overlap: 10:00:00–10:00:59, 10:01:00–10:01:59, and so on, with each event in exactly one window. You compute it by rounding the timestamp down. A hopping window also has a fixed length but advances by a smaller step: a 5-minute window every 1 minute (10:00–10:05, 10:01–10:06), so each event is in several windows. It is useful for smoothed metrics. A sliding window contains all events within some interval of each other ("any two events less than 5 minutes apart"), typically implemented with a buffer sorted by time that expires old events.

A session window has no fixed duration: it groups a user's events that are close together and closes after a gap of inactivity, for example 30 minutes. Session windows are standard in web and product analytics, since one visit becomes one session. Windows interact with lateness and watermarks: a window's result can be emitted when the watermark passes its end and updated if late data arrives within allowed lateness. Flink, Beam, Kafka Streams and Spark Structured Streaming all provide these window types. In interviews, pick the window that matches the question: a per-minute count is tumbling, a moving average is hopping, a visit is a session.

```python
times = [1, 3, 4, 40, 41, 95]                            # one user's events, in minutes
def sessions(ts, gap=30):
    out = [[ts[0]]]
    for t in ts[1:]:
        (out[-1].append(t) if t - out[-1][-1] <= gap else out.append([t]))
    return out
tumbling = {}
for t in times: tumbling.setdefault(t // 60 * 60, []).append(t)
print("tumbling 60m:", tumbling, "| sessions:", sessions(times))
# Output:
# tumbling 60m: {0: [1, 3, 4, 40, 41], 60: [95]} | sessions: [[1, 3, 4], [40, 41], [95]]
```

Tumbling windows partition time, hopping windows overlap, sliding windows bound the gap between events, and session windows close after inactivity.

![Types of windows](/content/14_Designing_Data_Intensive_Applications/12_Stream_Processing/diagrams/streams-14-types-of-windows.png)

*Source: [`diagrams/streams.drawio`](/content/14_Designing_Data_Intensive_Applications/12_Stream_Processing/diagrams/streams.drawio), page 14.*

## Stream joins

A stream-stream (window) join matches events from two streams that relate to each other within a time window. For example, join ad impressions with clicks on the same `impression_id` within one hour to compute click-through rates. The processor keeps state for both sides, indexed by key, for the window's duration; when an event arrives on one side it probes the other side's state, and when the window passes, unmatched impressions are emitted as "no click". A stream-table join (enrichment) adds reference data to each event, such as adding a user's country and plan to each order event. Querying a remote database per event would be slow and overload it, so the processor keeps a local copy of the table, kept current by consuming its CDC stream (a Kafka Streams `KTable` or Flink broadcast state).

A table-table join maintains a materialized view of the join of two changing tables: whenever either side changes, the output updates, like an incrementally maintained SQL view. A timeline cache that combines posts and follow relationships is an example. All three joins are time-dependent: if a user's country changes, should an order be enriched with the country at the time of the order or the current one? Processing events in a different order gives different results, which makes joins nondeterministic unless you version the reference data. Data warehouses call this a slowly changing dimension, and stream processors use temporal or versioned table joins ("as of event time"). In interviews, name the join type and say what state the processor keeps and for how long.

```python
user_table = {}                                          # local copy, kept current from a CDC stream
cdc = [("u1", "DE"), ("u2", "FR")]
for k, v in cdc: user_table[k] = v
orders = [("o1", "u1"), ("o2", "u2"), ("o3", "u9")]
print([(o, u, user_table.get(u, "unknown")) for o, u in orders])   # stream-table enrichment
# Output:
# [('o1', 'u1', 'DE'), ('o2', 'u2', 'FR'), ('o3', 'u9', 'unknown')]
```

Stream joins match events within windows, enrich events from a locally replicated table, or maintain joined views, and their results depend on the timing of each side's changes.

![Stream joins](/content/14_Designing_Data_Intensive_Applications/12_Stream_Processing/diagrams/streams-15-stream-joins.png)

*Source: [`diagrams/streams.drawio`](/content/14_Designing_Data_Intensive_Applications/12_Stream_Processing/diagrams/streams.drawio), page 15.*

## Fault tolerance: checkpoints and atomic commit

Batch jobs tolerate faults by rerunning failed tasks, because input is finite and output is only visible when the job completes. A stream never completes, so stream processors need other techniques to recover without losing or duplicating results. Microbatching, used by Spark Structured Streaming, splits the stream into small batches (around one second) and treats each as a tiny batch job, which implicitly gives tumbling windows by processing time. Checkpointing, used by Flink, periodically takes a consistent snapshot of all operator state and input offsets. Barriers flow through the stream (the asynchronous barrier snapshotting algorithm), and after a crash the job restarts from the latest completed checkpoint and reprocesses events since then.

Both approaches give exactly-once semantics within the stream processor, because state and input position are restored together. Output that leaves the processor is another matter: an email sent or a row written to an external database before the crash will happen again on replay. To make output effectively-once, the processor must commit side effects atomically with its state and offsets. Kafka transactions do this for output that stays in Kafka (Kafka Streams with `processing.guarantee=exactly_once_v2`, Flink's two-phase-commit Kafka sink). Flink's `TwoPhaseCommitSinkFunction` pre-commits output on checkpoint and commits when the checkpoint completes. These are internal transactions within one system, unlike [XA](#14_Designing_Data_Intensive_Applications/08_Transactions/concepts/xa-transactions-across-different-systems) across heterogeneous systems. In interviews, specify what "exactly once" covers: state and Kafka output, not arbitrary external calls.

```python
events = ["e1", "e2", "e3", "e4", "e5"]
state, checkpoint = {"count": 0, "offset": 0}, None
for i, e in enumerate(events):
    state["count"] += 1; state["offset"] = i + 1
    if i == 1: checkpoint = dict(state)                # snapshot state + offset together
    if i == 3: break                                   # crash after e4
state = dict(checkpoint)                               # restore, then replay from the saved offset
for e in events[state["offset"]:]: state["count"] += 1; state["offset"] += 1
print(state)
# Output:
# {'count': 5, 'offset': 5}
```

Stream processors recover by restoring checkpoints or replaying microbatches, which is exactly-once for internal state, and they extend it to outputs only with atomic commits such as Kafka transactions.

![Fault tolerance: checkpoints and atomic commit](/content/14_Designing_Data_Intensive_Applications/12_Stream_Processing/diagrams/streams-16-fault-tolerance-checkpoints-and-atomic-commit.png)

*Source: [`diagrams/streams.drawio`](/content/14_Designing_Data_Intensive_Applications/12_Stream_Processing/diagrams/streams.drawio), page 16.*

## Idempotence and rebuilding state

Where atomic commit is not available, idempotence makes duplicates harmless: an operation that has the same effect whether applied once or several times. Some operations are naturally idempotent, such as setting a key to a fixed value. Others can be made so: store the Kafka offset (or a unique event ID) alongside the write in the external database, and skip any write whose offset is not newer than the one stored. This requires replaying messages in the same order, which a partitioned log guarantees, and a deterministic processor. When a processor fails over, fencing prevents the old instance from writing after the new one takes over.

Stateful processors (counters, windows, join tables) must also rebuild their state after a failure. Options are to keep state in a remote database (slow, a network call per event), to keep it local and replicate it, or to rebuild it from the input. Flink snapshots local RocksDB state to durable storage (S3 or HDFS) at each checkpoint. Kafka Streams writes every state change to a compacted changelog topic and restores local state by replaying it, using standby replicas to make failover fast. Sometimes it is cheaper to rebuild from the input stream, for example a 5-minute window can simply be recomputed from the last 5 minutes of input. In interviews, say where the processor's state lives and how long recovery takes. The [end-to-end argument](#14_Designing_Data_Intensive_Applications/13_A_Philosophy_of_Streaming_Systems/concepts/the-end-to-end-argument) generalizes the point to whole systems.

```python
sink = {"balance": 0, "last_offset": -1}            # external store keeps the offset with the value
def apply(offset, delta):
    if offset <= sink["last_offset"]: return "skip duplicate"
    sink["balance"] += delta; sink["last_offset"] = offset; return "applied"
stream = [(0, 50), (1, -20), (1, -20), (2, 5), (0, 50)]   # redeliveries after a restart
print([apply(o, d) for o, d in stream], sink["balance"])
# Output:
# ['applied', 'applied', 'skip duplicate', 'applied', 'skip duplicate'] 35
```

Idempotent writes keyed by offset or event ID make replays harmless, and stateful processors rebuild local state from checkpoints, changelog topics or the input stream.

![Idempotence and rebuilding state](/content/14_Designing_Data_Intensive_Applications/12_Stream_Processing/diagrams/streams-17-idempotence-and-rebuilding-state.png)

*Source: [`diagrams/streams.drawio`](/content/14_Designing_Data_Intensive_Applications/12_Stream_Processing/diagrams/streams.drawio), page 17.*

## Summary: designing streaming systems

Streams are unbounded sequences of immutable events. Traditional brokers (RabbitMQ, SQS) distribute individual messages to competing consumers with acks and redelivery; log-based brokers (Kafka, Kinesis, Pulsar) keep ordered, partitioned, replayable logs. Databases are streams too: change data capture turns a database's replication log into a change stream that keeps caches, indexes and warehouses in sync without dual writes, while event sourcing records domain events as the source of truth. Log compaction and change-stream APIs make bootstrapping easy.

Stream processors run long-lived computations: pattern detection, windowed analytics, materialized views, search on streams and service integration. Correct results need event time, watermarks and late-data policies, the right window type, and explicit join semantics. Fault tolerance comes from microbatches or checkpoints for internal state, transactions for Kafka output, and idempotent writes for everything else. In interviews, draw the log, name the partition key, say where processor state lives, and explain what happens on a crash and replay.

```text
transport     Kafka topic, partitioned by entity id, replication 3, retention / compaction
sources       CDC (Debezium) from the system of record; outbox for domain events
processing    Flink/Kafka Streams: event time + watermarks, windows, joins
state         local RocksDB + checkpoints or changelog topics
outputs       idempotent upserts keyed by event id / offset; Kafka transactions
```

Use a partitioned log as the backbone, derive views from it with CDC and stream processors, reason in event time, and make every output idempotent or transactional.

![Summary: designing streaming systems](/content/14_Designing_Data_Intensive_Applications/12_Stream_Processing/diagrams/streams-18-summary-designing-streaming-systems.png)

*Source: [`diagrams/streams.drawio`](/content/14_Designing_Data_Intensive_Applications/12_Stream_Processing/diagrams/streams.drawio), page 18.*
