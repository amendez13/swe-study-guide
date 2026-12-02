# A Philosophy of Streaming Systems

## Data integration by deriving data

No single tool serves every access pattern. A typical product combines an OLTP database, a cache, a full-text index, a vector index, a warehouse, a feature store and a few specialized services, and the same facts must flow into all of them. The hard problem is not choosing one perfect tool but integrating several, so they agree with each other over time. Each tool is good at its own job, and the integration is where most bugs live.

The robust way to integrate is to decide where each piece of data is first written, its [system of record](#14_Designing_Data_Intensive_Applications/01_Trade_Offs_in_Data_Systems_Architecture/concepts/systems-of-record-and-derived-data), and to derive every other representation from it through an ordered log: CDC from the database, or an event log written first. Reasoning about dataflows then becomes explicit. For every store you can say where its data comes from, in what order changes arrive, and how to rebuild it. A useful exercise is to draw the system as a dataflow graph: inputs, logs, derivation jobs and outputs, with no arrow that writes the same fact to two places independently. In interviews, explaining "the database is the source, Kafka carries its changes, and search and analytics are derived consumers" shows you think about integration, not just components.

```text
             ┌────────────► search index (Elasticsearch)
Postgres ─CDC─► Kafka topic ─┼────────────► cache (Redis)
 (record)    (ordered log)   ├────────────► warehouse (Iceberg)
                             └─► stream job ─► feature store
every arrow is a derivation that can be replayed from the log
```

Integrate specialized tools by writing each fact to one system of record and deriving every other store from its ordered change log.

![Data integration by deriving data](/content/14_Designing_Data_Intensive_Applications/13_A_Philosophy_of_Streaming_Systems/diagrams/streaming-philosophy-1-data-integration-by-deriving-data.png)

*Source: [`diagrams/streaming-philosophy.drawio`](/content/14_Designing_Data_Intensive_Applications/13_A_Philosophy_of_Streaming_Systems/diagrams/streaming-philosophy.drawio), page 1.*

## Derived data versus distributed transactions

There are two ways to keep several stores consistent. Distributed transactions, such as 2PC or XA, make all writes commit atomically; they use locking for ordering and atomic commit to make each change take effect exactly once. Log-based derivation uses a log for ordering and deterministic, idempotent consumers with retries for exactly-once effect. Both achieve similar goals by different means.

The main difference is timing and coupling. Transactions give linearizable, read-your-writes behavior across stores at the moment of commit, at the cost of coupling all participants: a slow or failed participant blocks everyone, and heterogeneous XA support is weak and fragile. Derived data is asynchronous, so a reader of the search index may see a slightly stale view, but participants are decoupled: a consumer can fall behind or crash without affecting writers or other consumers, and it catches up from its offset. For most integration between different kinds of systems, log-based derivation is the better default, with targeted fixes, such as reading your own writes from the source, where staleness matters. In interviews, contrast "atomic and coupled" with "eventually consistent and fault-isolated".

```text
                       distributed transaction (2PC/XA)   log-based derivation (CDC + consumers)
ordering               locks                              log order
exactly-once effect    atomic commit                      idempotent replay from offsets
staleness              none at commit                     consumer lag (ms to s)
failure of one store   blocks writers                     that consumer lags, others unaffected
heterogeneous stores   fragile (XA)                       natural
```

Distributed transactions keep stores in lockstep but couple their failures, while log-based derivation decouples them at the cost of asynchronous staleness.

![Derived data versus distributed transactions](/content/14_Designing_Data_Intensive_Applications/13_A_Philosophy_of_Streaming_Systems/diagrams/streaming-philosophy-2-derived-data-versus-distributed-transactions.png)

*Source: [`diagrams/streaming-philosophy.drawio`](/content/14_Designing_Data_Intensive_Applications/13_A_Philosophy_of_Streaming_Systems/diagrams/streaming-philosophy.drawio), page 2.*

## The limits of total ordering and capturing causality

Derived data relies on a log that puts all events in one total order, and that does not scale indefinitely. A single log is limited by one leader's throughput, so high-volume systems partition it, and ordering then holds only within a partition. Multi-region deployments usually have a leader per region, so events in different regions are not ordered relative to each other. Microservices each keep their own state and logs, and events from different services have no defined order. Offline-capable clients make it worse, because they generate events no server has seen yet. Establishing a total order across all of these means funneling everything through one node or running [consensus](#14_Designing_Data_Intensive_Applications/10_Consistency_and_Consensus/concepts/consensus-and-its-equivalent-problems) across them, which is costly and has no known general solution at global scale.

Often what matters is not a total order but causality: if one event was caused by or depended on another, every consumer must apply them in that order. A common failure: an order is cancelled and then refunded; if the refund event reaches the accounting service before the cancellation, the refund is rejected as invalid, or applied to an order that still looks active. Techniques include partitioning so causally related events share a key and partition (everything about one account in one partition), attaching logical timestamps or the IDs of the events a decision depended on, and recording the state a user saw when making a decision (for example, the version of their block list) so downstream consumers can check it. In interviews, ask which events must be ordered relative to which others, and partition by that key.

```python
events = [("refund", "o17", {"depends_on": "cancel:o17"}), ("cancel", "o17", {"id": "cancel:o17"})]
applied, pending, out = set(), [], []
for kind, order, meta in events:                   # refund arrives before the cancellation it depends on
    if kind == "refund" and meta["depends_on"] not in applied:
        pending.append(order); continue            # hold until the causal dependency is applied
    applied.add(meta["id"]); out.append(f"cancelled {order}")
out += [f"refunded {o}" for o in pending if f"cancel:{o}" in applied]
print(out)
# Output:
# ['cancelled o17', 'refunded o17']
```

A total order of all events does not scale across partitions, regions and services, so capture the causal dependencies that matter and partition related events together.

![The limits of total ordering and capturing causality](/content/14_Designing_Data_Intensive_Applications/13_A_Philosophy_of_Streaming_Systems/diagrams/streaming-philosophy-3-the-limits-of-total-ordering-and-capturing.png)

*Source: [`diagrams/streaming-philosophy.drawio`](/content/14_Designing_Data_Intensive_Applications/13_A_Philosophy_of_Streaming_Systems/diagrams/streaming-philosophy.drawio), page 3.*

## Maintaining derived state with batch and stream

Batch and stream processing are both ways of deriving outputs from inputs. Their outputs are derived datasets: search indexes, materialized views, recommendations, aggregates, ML features. The best way to think of them is as functions, ideally deterministic and side-effect free, applied to an input log. Treating derivation as functional programming has big benefits: outputs depend only on inputs, so they can be rebuilt; failures are handled by rerunning; and dataflows can be reasoned about like pipelines of transformations.

Batch processing derives state from a bounded snapshot, with high throughput and simple semantics; stream processing derives it incrementally, with low latency. Both maintain derived state asynchronously, which is what makes them robust: a failure in one consumer is contained, while a synchronous approach (like a distributed transaction updating every index) would spread failures to the writer. Secondary indexes inside a single database are maintained synchronously within its transactions; between systems, asynchronous derivation is the norm. Most real systems need both: streams for fresh, incremental updates and batch for full rebuilds and corrections. In interviews, describe each derived store by its input, its derivation function and its update mode.

```python
log = [("deposit", 100), ("withdraw", 30), ("deposit", 15)]
def derive(events):                                  # pure function of the input log
    return sum(a if k == "deposit" else -a for k, a in events)
batch_result = derive(log)                           # recompute from scratch
stream_state = 0
for k, a in log: stream_state += a if k == "deposit" else -a   # incremental update per event
print(batch_result, stream_state, batch_result == stream_state)
# Output:
# 85 85 True
```

Treat batch and stream processing as deterministic functions that derive state from an input log, asynchronously, so outputs can be rebuilt and failures stay contained.

![Maintaining derived state with batch and stream](/content/14_Designing_Data_Intensive_Applications/13_A_Philosophy_of_Streaming_Systems/diagrams/streaming-philosophy-4-maintaining-derived-state-with-batch-and-stream.png)

*Source: [`diagrams/streaming-philosophy.drawio`](/content/14_Designing_Data_Intensive_Applications/13_A_Philosophy_of_Streaming_Systems/diagrams/streaming-philosophy.drawio), page 4.*

## Reprocessing data for application evolution

Because derived data is a function of the input log, you can change the function and recompute. This is what makes large schema and model changes safe. Suppose the search team wants a new tokenizer and a new document shape. Rather than migrating the existing index in place, run a new derivation job from the beginning of the log (or a snapshot plus the log) into a new index, alongside the old one. Both stay up to date from the same stream; once the new one has caught up and passes validation, switch reads gradually, say 1%, then 10%, then 100%, and delete the old one later.

This turns a risky migration into a reversible, gradual process: at every step you can switch back. It works for many kinds of changes: a new denormalized read model, a recommendation model retrained on full history, a restructured warehouse table, a fixed bug in a derivation job (recompute and replace the wrong output). It requires keeping the input around (long retention, compacted topics, or an archive in object storage) and enough capacity to reprocess. Teams often call this "dual running" or a shadow index. In interviews, propose "build the new view from the log in parallel, compare, then switch" for any change to a derived store.

```python
log = ["Kettle 2L steel", "Lamp LED", "kettle Glass"]
def index_v1(docs): return {w: i for i, d in enumerate(docs) for w in d.split()}            # case-sensitive
def index_v2(docs): return {w.lower(): i for i, d in enumerate(docs) for w in d.split()}    # new tokenizer
old, new = index_v1(log), index_v2(log)                 # both built from the same log, side by side
print("kettle" in old, "kettle" in new)                 # validate, then shift traffic to v2
# Output:
# True True
```

Keep the input log and rebuild derived views with new code alongside the old ones, then shift reads gradually, so application changes stay reversible.

![Reprocessing data for application evolution](/content/14_Designing_Data_Intensive_Applications/13_A_Philosophy_of_Streaming_Systems/diagrams/streaming-philosophy-5-reprocessing-data-for-application-evolution.png)

*Source: [`diagrams/streaming-philosophy.drawio`](/content/14_Designing_Data_Intensive_Applications/13_A_Philosophy_of_Streaming_Systems/diagrams/streaming-philosophy.drawio), page 5.*

## Unifying batch and stream processing

The lambda architecture (named by Nathan Marz) ran two pipelines over the same immutable events: a batch layer (Hadoop) that periodically recomputed accurate results, and a speed layer (Storm) that produced fast approximate updates, with queries merging both. It was a reasonable answer to early stream processors' weak guarantees, but it means writing and maintaining the same logic twice in two frameworks, and merging the outputs is fiddly.

The trend since then is to unify both in one engine and one codebase, sometimes called the kappa architecture (named by Jay Kreps): a single streaming pipeline, with reprocessing done by replaying the retained log through the same job. Engines made this practical by providing what lambda needed two systems for. They can replay historical input through the same code (Kafka retention, tiered storage, or reading archived files as a bounded stream). They offer exactly-once semantics for state. And they window by event time, so replaying old data produces the same results as processing it live. Apache Flink treats batch as a bounded stream, Apache Beam's model runs one pipeline in batch or streaming mode, and Spark Structured Streaming reuses the DataFrame API. In interviews, propose one engine with replay; mention lambda only to explain why it fell out of favor. See also [lambda or kappa](#09_System_Design_Interview/13_Storage_and_Data_Processing_at_Scale/concepts/lambda-or-kappa).

```python
def pipeline(events):                                # one definition, used for live and replay
    out = {}
    for ts, user in events: out[(ts // 3600, user)] = out.get((ts // 3600, user), 0) + 1
    return out
history = [(10, "u1"), (20, "u1"), (3700, "u2")]
live = [(7300, "u1")]
print(pipeline(history + live) == {**pipeline(history), **pipeline(live)})   # same code, same answer
# Output:
# True
```

Instead of separate batch and speed layers, modern engines run one pipeline over both replayed history and live data, using event time to keep results identical.

![Unifying batch and stream processing](/content/14_Designing_Data_Intensive_Applications/13_A_Philosophy_of_Streaming_Systems/diagrams/streaming-philosophy-6-unifying-batch-and-stream-processing.png)

*Source: [`diagrams/streaming-philosophy.drawio`](/content/14_Designing_Data_Intensive_Applications/13_A_Philosophy_of_Streaming_Systems/diagrams/streaming-philosophy.drawio), page 6.*

## Unbundling the database

A database already contains the features this course has been composing by hand. Secondary indexes are derived data maintained by the storage engine; materialized views are cached query results; replication logs keep followers in sync; triggers and stored procedures run derivation code. When you run `CREATE INDEX`, the database snapshots the table, builds the index from it, then applies all writes that happened in the meantime and keeps the index updated, exactly the CDC pattern of snapshot plus change stream.

Unbundling the database means taking those features apart and running them as separate, specialized systems connected by logs: Kafka as the replication log, Elasticsearch as the full-text index, Redis as the cache, Flink as the materialized-view engine, and object storage as the archive. Viewed this way, the whole organization's dataflow acts like one big "meta-database": the log plays the role of the write-ahead log and the derived stores play the role of indexes. Federated query engines (Trino, Presto) give a unified read interface over many stores, while log-based derivation gives a unified write path. In interviews, describing your architecture as "an unbundled database" helps explain why each store exists and how it stays in sync.

```text
inside one database              unbundled across systems
write-ahead log                  Kafka / CDC topics
secondary index                  Elasticsearch, vector index, Redis
materialized view                Flink / Materialize / ksqlDB job
replication to followers         consumers in other services or regions
CREATE INDEX (snapshot + catch-up) Debezium snapshot + streaming
```

Unbundling turns a database's internal features (log, indexes, views, replication) into separate specialized systems connected by change streams.

![Unbundling the database](/content/14_Designing_Data_Intensive_Applications/13_A_Philosophy_of_Streaming_Systems/diagrams/streaming-philosophy-7-unbundling-the-database.png)

*Source: [`diagrams/streaming-philosophy.drawio`](/content/14_Designing_Data_Intensive_Applications/13_A_Philosophy_of_Streaming_Systems/diagrams/streaming-philosophy.drawio), page 7.*

## Making unbundling work: unbundled versus integrated systems

Unbundling works only if the pieces are connected well. Distributed transactions across heterogeneous stores are the wrong glue, as explained earlier. The right glue is an ordered, durable event log with loose coupling: each consumer reads at its own pace, failures are isolated, and every derived store can be rebuilt by replay. Each component needs a well-defined interface: a log with compatible event schemas, consumers that are idempotent, and monitoring of lag between source and derived store.

Unbundled and integrated systems each have their place. An integrated database (Postgres with `jsonb`, full-text search, pgvector, and materialized views) is simpler to operate, gives transactional consistency between indexes and data, and is often good enough. Its features are designed to work together, and query planners optimize across them. An unbundled architecture wins when you need breadth (a feature no single database has), scale beyond one node for some access pattern, or independent teams owning different views. Its costs are operational complexity, eventual consistency between stores and the effort of building the glue. The goal is not to replace databases but to combine them. In interviews, start with the integrated option and unbundle only the access pattern that outgrows it.

```text
choose integrated (one Postgres)           choose unbundled (log + specialized stores)
data and load fit one database             one access pattern needs its own scale/engine
need transactional consistency across      can accept seconds of staleness between views
  indexes
small team, low ops budget                 several teams owning separate derived views
```

Unbundled systems need an ordered log, idempotent consumers and lag monitoring as glue, and they pay off only when one integrated database cannot serve an access pattern.

![Making unbundling work: unbundled versus integrated systems](/content/14_Designing_Data_Intensive_Applications/13_A_Philosophy_of_Streaming_Systems/diagrams/streaming-philosophy-8-making-unbundling-work-unbundled-versus.png)

*Source: [`diagrams/streaming-philosophy.drawio`](/content/14_Designing_Data_Intensive_Applications/13_A_Philosophy_of_Streaming_Systems/diagrams/streaming-philosophy.drawio), page 8.*

## Application code as a derivation function

When one dataset is derived from another, some code performs the transformation. For a secondary index the function is simple (extract a column and sort). For a full-text index it is language processing; for a recommendation model it is feature extraction and training; for a cache it is whatever logic assembles the page. Databases support the simple cases natively, but custom derivation code has never fit well inside databases: stored procedures and triggers are awkward to deploy, version, test and scale, and they run inside the database's resource budget.

The alternative is to separate application code from state. Most web applications already do this: stateless application servers hold no data, and a database holds the state. Stream processors extend the idea to derivation logic: a Flink or Kafka Streams job is ordinary code, versioned, tested and deployed independently, that consumes input logs and maintains derived state, often in local RocksDB with checkpoints. Running that code is the job of resource managers (Kubernetes, YARN), not the database. The database is reduced to what it does best, durable storage and queries, while derivation code runs elsewhere. In interviews, put business logic that derives data in stream jobs or services, not in triggers.

```python
def derive_search_doc(product_row, reviews):          # application code as a pure derivation function
    avg = round(sum(r["stars"] for r in reviews) / len(reviews), 1) if reviews else None
    return {"id": product_row["id"], "title": product_row["name"].lower(), "rating": avg}
print(derive_search_doc({"id": 7, "name": "Steel Kettle"}, [{"stars": 4}, {"stars": 5}]))
# Output:
# {'id': 7, 'title': 'steel kettle', 'rating': 4.5}
```

Write derivation logic as ordinary, versioned application code running outside the database, which keeps durable state while stream jobs and services transform it.

![Application code as a derivation function](/content/14_Designing_Data_Intensive_Applications/13_A_Philosophy_of_Streaming_Systems/diagrams/streaming-philosophy-9-application-code-as-a-derivation-function.png)

*Source: [`diagrams/streaming-philosophy.drawio`](/content/14_Designing_Data_Intensive_Applications/13_A_Philosophy_of_Streaming_Systems/diagrams/streaming-philosophy.drawio), page 9.*

## Dataflow: stream processors and services

In the usual web model, the database is a passive variable that application code reads and writes when requests arrive, and nothing notifies the application when data changes. Dataflow thinking flips this: state changes are events, and derived state reacts to them, the way a build system rebuilds only the targets whose inputs changed. Stream processors make this concrete, keeping derived state up to date as inputs change, rather than computing it on demand.

This changes how services interact. Suppose a checkout service needs each product's current tax category, owned by a catalog service. The request-response approach calls the catalog on every checkout, adding latency and a runtime dependency. The dataflow approach subscribes the checkout service to the catalog's change stream and keeps a local copy of the tax categories it needs. A checkout is then a local join between the order and the local copy, faster and still working if the catalog is down. The cost is that the local copy can be slightly stale, and you must decide whether that is acceptable (if a category changed one second ago, is the old one fine?). The same applies to feature flags, shipping zones and permission sets. In interviews, offer "subscribe to changes and keep a local view" as an alternative to synchronous calls, along with its staleness trade-off.

```python
local_tax = {}                                       # checkout's local copy, fed by catalog change events
for ev in [{"sku": "kettle", "tax": "standard"}, {"sku": "bread", "tax": "reduced"}]:
    local_tax[ev["sku"]] = ev["tax"]
def checkout(items):                                 # no network call to the catalog on the hot path
    return [(sku, local_tax.get(sku, "unknown")) for sku in items]
print(checkout(["kettle", "bread"]))
# Output:
# [('kettle', 'standard'), ('bread', 'reduced')]
```

In a dataflow design, services subscribe to each other's change streams and keep local views, replacing synchronous calls with local joins at the cost of slight staleness.

![Dataflow: stream processors and services](/content/14_Designing_Data_Intensive_Applications/13_A_Philosophy_of_Streaming_Systems/diagrams/streaming-philosophy-10-dataflow-stream-processors-and-services.png)

*Source: [`diagrams/streaming-philosophy.drawio`](/content/14_Designing_Data_Intensive_Applications/13_A_Philosophy_of_Streaming_Systems/diagrams/streaming-philosophy.drawio), page 10.*

## Observing derived state: views, caches and clients

The write path is the work done when data is written: appending to the log, updating derived indexes and views. The read path is the work done when someone queries. Derived data sits between them, and its position is a trade-off: precomputing more on the write path (a materialized timeline, a cache populated eagerly) makes reads cheap, and computing more on the read path (scanning, joining at query time) makes writes cheap. Caches, indexes and materialized views move that boundary.

The boundary can extend all the way to the user's device. Offline-capable apps (see [local-first software](#14_Designing_Data_Intensive_Applications/06_Replication/concepts/sync-engines-and-local-first-software)) keep state on the client, so the device's local database is a derived view of server state. Instead of the client polling, servers can push state changes to clients over WebSockets, server-sent events or sync protocols (Firebase, Replicache, ElectricSQL, Phoenix LiveView), so the screen is a view that updates itself. Tools such as React with a sync engine make the UI a function of a local store that is a replica of the server's data. In interviews, describe where precomputation happens and how changes reach the client: request-response polling, or a subscription that keeps a local copy fresh.

```text
write path ───────────────► derived state ◄─────────────── read path
log append → index/view update → cache → client replica → render
more work on the left  = cheap reads (precompute, push to clients)
more work on the right = cheap writes (query/join on demand, poll)
```

Derived state marks the boundary between write-path and read-path work, and that boundary can extend to the client, with servers pushing changes to local replicas.

![Observing derived state: views, caches and clients](/content/14_Designing_Data_Intensive_Applications/13_A_Philosophy_of_Streaming_Systems/diagrams/streaming-philosophy-11-observing-derived-state-views-caches-and-clients.png)

*Source: [`diagrams/streaming-philosophy.drawio`](/content/14_Designing_Data_Intensive_Applications/13_A_Philosophy_of_Streaming_Systems/diagrams/streaming-philosophy.drawio), page 11.*

## End-to-end event streams and reads as events

Most systems keep reads and writes asymmetric: writes go through the log, but reads are transient requests that leave no trace. An end-to-end event stream extends the dataflow all the way from the device that makes a change, through logs and stream processors, to the devices that display the result, so a change by one user appears on others' screens in moments without any polling. Chat apps, multiplayer collaboration tools and live dashboards are partly built this way.

Taking the idea further, a read can also be treated as an event, sent through the same stream processor as the writes, which answers it from its state. This is the stream-table join view of a query. Recording read events gives an audit trail of who saw what (useful for tracing what a user saw before deciding something, or for causal ordering) and allows queries to be routed and processed like writes. It also handles requests that span several shards: a query event can be split into sub-requests sent to the relevant partitions, and the partial results joined in a stream processor, which is effectively what distributed query engines do internally. The costs are storage for read events and the latency of routing reads through a log. In interviews this is an advanced idea; mention it when auditability of reads matters, such as in medical or financial systems.

```python
state = {"acct:7": 120}
log = []
def handle(event):
    log.append(event)                                       # reads go through the log too
    if event["type"] == "write": state[event["key"]] = event["value"]
    else: return {"for": event["user"], "value": state.get(event["key"])}
handle({"type": "write", "key": "acct:7", "value": 95})
print(handle({"type": "read", "key": "acct:7", "user": "auditor-3"}), len(log))
# Output:
# {'for': 'auditor-3', 'value': 95} 2
```

End-to-end event streams push changes from writers' devices to readers' screens, and treating reads as logged events adds auditability and lets queries span shards like writes.

![End-to-end event streams and reads as events](/content/14_Designing_Data_Intensive_Applications/13_A_Philosophy_of_Streaming_Systems/diagrams/streaming-philosophy-12-end-to-end-event-streams-and-reads-as-events.png)

*Source: [`diagrams/streaming-philosophy.drawio`](/content/14_Designing_Data_Intensive_Applications/13_A_Philosophy_of_Streaming_Systems/diagrams/streaming-philosophy.drawio), page 12.*

## Exactly-once execution and duplicate suppression

Many failures cause an operation to be attempted twice: a client retries after a timeout, a stream processor replays from a checkpoint, a user double-clicks "pay". Exactly-once execution, more accurately effectively-once, means arranging things so that the final effect is as if the operation happened once. TCP removes duplicate packets within one connection, and databases deduplicate within a transaction, but neither helps across a reconnect or a retry from a different process: if the connection drops after `COMMIT` is sent, the client cannot know whether it committed, and retrying a non-idempotent transaction such as "debit 50" may apply it twice.

The fix is to identify each operation uniquely at its origin and suppress duplicates wherever it is applied. The client generates an operation ID, such as a UUID created when the user opened the checkout form, and sends it with every attempt. The server records the ID in the same transaction as the effect, typically in a table with a unique constraint, so a second attempt fails the constraint and returns the stored result. Payment APIs such as Stripe's `Idempotency-Key` header work this way. The ID can also travel through logs, so every downstream consumer deduplicates on it. In interviews, show the request ID being created at the very start and checked at every hop.

```python
import sqlite3, uuid
db = sqlite3.connect(":memory:")
db.executescript("create table requests(id text primary key, result text); create table wallet(user text primary key, cents int);"
                 "insert into wallet values ('u1', 1000);")
def debit(request_id, cents):
    try:
        with db:
            db.execute("insert into requests values (?, 'ok')", (request_id,))      # dedupe key, same tx
            db.execute("update wallet set cents = cents - ? where user = 'u1'", (cents,))
        return "debited"
    except sqlite3.IntegrityError:
        return "duplicate ignored"
rid = str(uuid.uuid4())                              # created once, when the user started the action
print(debit(rid, 50), debit(rid, 50), db.execute("select cents from wallet").fetchone())
# Output:
# debited duplicate ignored (950,)
```

Effectively-once execution needs a unique operation ID created at the origin and checked, in the same transaction as the effect, at every place the operation is applied.

![Exactly-once execution and duplicate suppression](/content/14_Designing_Data_Intensive_Applications/13_A_Philosophy_of_Streaming_Systems/diagrams/streaming-philosophy-13-exactly-once-execution-and-duplicate-suppression.png)

*Source: [`diagrams/streaming-philosophy.drawio`](/content/14_Designing_Data_Intensive_Applications/13_A_Philosophy_of_Streaming_Systems/diagrams/streaming-philosophy.drawio), page 13.*

## The end-to-end argument

The end-to-end argument, from Saltzer, Reed and Clark's 1984 paper, says that a function such as reliable delivery, deduplication or integrity checking can be implemented completely and correctly only with knowledge held by the endpoints of the communication. Lower layers can help as a performance optimization, but cannot replace the end-to-end check. TCP checksums and retransmits, but a bug in the application or a storage layer can still corrupt data after TCP delivered it, which is why backup tools store a digest of each archive and verify it again after restoring. TCP deduplicates packets, but only an end-to-end request ID deduplicates a retried payment.

Applied to data systems, this means the guarantees of individual components (transactions, exactly-once stream processing, broker acknowledgments) do not add up to an end-to-end guarantee on their own. A database transaction cannot know that the client retried; a stream processor's exactly-once cannot stop a duplicate HTTP request from a browser. So the application must carry identity (request IDs) and integrity checks (checksums, invariants) from the true start to the true end of each operation. The practical consequence is that the right abstractions are not "a more reliable database" but end-to-end mechanisms: idempotency keys from the client, deduplication at every consumer, and verification of the final result. In interviews, quote the principle when someone claims that a component's exactly-once setting solves duplicates.

```python
import hashlib
data = b"invoice batch 2024-05" * 1000
sent_digest = hashlib.sha256(data).hexdigest()          # computed by the sender, end to end
received = bytearray(data); received[5000] ^= 1           # a bug flips a bit after TCP delivered it intact
ok = hashlib.sha256(bytes(received)).hexdigest() == sent_digest
print("end-to-end check passed:", ok)
# Output:
# end-to-end check passed: False
```

Reliability features of individual components do not make an operation correct end to end, so carry request IDs and integrity checks from the origin to the final effect.

![The end-to-end argument](/content/14_Designing_Data_Intensive_Applications/13_A_Philosophy_of_Streaming_Systems/diagrams/streaming-philosophy-14-the-end-to-end-argument.png)

*Source: [`diagrams/streaming-philosophy.drawio`](/content/14_Designing_Data_Intensive_Applications/13_A_Philosophy_of_Streaming_Systems/diagrams/streaming-philosophy.drawio), page 14.*

## Enforcing uniqueness constraints with logs

Some constraints need a single, up-to-date decision: a seat sold once, a coupon code redeemed once, a balance that must not go negative. In a distributed system, enforcing such a constraint synchronously requires [consensus](#14_Designing_Data_Intensive_Applications/10_Consistency_and_Consensus/concepts/consensus-and-its-equivalent-problems), because concurrent requests must agree which one wins. You can scale it by partitioning on the value that must be unique (all claims for the same seat go to the same partition), but each partition still needs one authority.

A log-based design does exactly that with a partitioned log. Every request to claim a value is appended to the partition for that value; a single stream processor per partition reads requests in log order, keeps a local table of which values are taken, and emits "accepted" or "rejected" events; the client waits for its result event. Because the log totally orders the requests within a partition, the first claim wins deterministically, and the decision is fault tolerant: after a crash, the processor replays the log and reaches the same decisions. Operations that span several partitions, such as an order that must reserve stock in one partition and debit store credit in another, can be done without an atomic commit: append the request once with a unique ID, have a processor derive one instruction per affected partition, and let each partition apply its instruction idempotently, keyed by the request ID. In interviews, this shows how a log plus deterministic consumers replaces both a lock service and 2PC.

```python
claims = [("r1", "seat-14C"), ("r2", "seat-14D"), ("r3", "seat-14C")]   # one partition's log, in order
taken, results = {}, []
for request_id, name in claims:                              # single-threaded processor per partition
    if name in taken: results.append((request_id, "rejected"))
    else: taken[name] = request_id; results.append((request_id, "accepted"))
print(results)
# Output:
# [('r1', 'accepted'), ('r2', 'accepted'), ('r3', 'rejected')]
```

Uniqueness needs one authority per value, and a log partitioned by that value with one deterministic processor per partition enforces it, while multi-partition operations become idempotent per-partition instructions.

![Enforcing uniqueness constraints with logs](/content/14_Designing_Data_Intensive_Applications/13_A_Philosophy_of_Streaming_Systems/diagrams/streaming-philosophy-15-enforcing-uniqueness-constraints-with-logs.png)

*Source: [`diagrams/streaming-philosophy.drawio`](/content/14_Designing_Data_Intensive_Applications/13_A_Philosophy_of_Streaming_Systems/diagrams/streaming-philosophy.drawio), page 15.*

## Timeliness and integrity

"Consistency" mixes two separate requirements. Timeliness means users see an up-to-date state; a stale read is a timeliness problem, and it fixes itself once the system catches up. Integrity means there is no corruption: no lost data, no contradictory or false data, and derived data equal to what the derivation function would produce from its input. A violation of integrity does not heal by waiting; it needs explicit repair. In most applications, integrity matters far more than timeliness: a balance that shows yesterday's value for a minute is annoying; a lost payment is a disaster.

ACID transactions provide both together, which hides the distinction. Dataflow systems separate them: stream processing is asynchronous, so timeliness is weaker, but with exactly-once or effectively-once processing, immutable events, deterministic derivation and end-to-end request IDs, integrity can be strong without distributed transactions. Many constraints can also be enforced loosely: a ride-hailing service that assigns one driver to two riders reassigns one rider and gives a credit, a concert site that sells the last seat twice upgrades one buyer, and a cloud provider lets a customer briefly exceed a quota and throttles or bills afterwards. Apologizing is a business process. If you can detect a violation after the fact and fix it, you do not need to coordinate synchronously before every write. Such coordination-avoiding systems keep integrity, remain available across regions, and coordinate only where an apology is unacceptable. In interviews, ask "is this a timeliness or an integrity requirement, and can we apologize instead?"

```python
seats, buyers, fixes = {"14C": None}, ["b1", "b2"], []  # two regions sold seat 14C without coordinating
for b in buyers:
    if seats["14C"] is None: seats["14C"] = b
    else: fixes.append(f"{b}: moved to 2A (upgrade)")     # detected afterwards and compensated
print(seats, fixes)
# Output:
# {'14C': 'b1'} ['b2: moved to 2A (upgrade)']
```

Separate timeliness (fresh reads, self-healing) from integrity (no corruption, needs repair), keep integrity strong through dataflow, and relax constraints that can be fixed by compensation.

![Timeliness and integrity](/content/14_Designing_Data_Intensive_Applications/13_A_Philosophy_of_Streaming_Systems/diagrams/streaming-philosophy-16-timeliness-and-integrity.png)

*Source: [`diagrams/streaming-philosophy.drawio`](/content/14_Designing_Data_Intensive_Applications/13_A_Philosophy_of_Streaming_Systems/diagrams/streaming-philosophy.drawio), page 16.*

## Trust, but verify: auditing data systems

Every system model assumes some things never go wrong, such as data that was fsynced staying intact or CPUs computing correctly, and in practice these assumptions fail occasionally. Software bugs are a bigger risk: databases have shipped bugs in isolation levels, replication and crash recovery (Jepsen has documented many), and application bugs corrupt data far more often. Weak isolation and dual writes make corruption likely. You cannot prevent every bug, so you must detect them.

Self-validating, auditable systems check their own integrity continuously. Storage systems already do some of this: HDFS and Ceph scrub data against checksums, ZFS verifies every block, and Cassandra repair compares replicas with Merkle trees. Applications can do more: periodically recompute derived data from the source and compare with the stored views; reconcile ledgers against bank statements daily; check invariants such as "sum of balances equals sum of journal entries"; test restores from backups. Event-sourced and log-based systems make this easier, because the immutable log records how every state came to be, and deterministic derivations can be rerun for comparison. Cryptographic tools add tamper evidence: hash chains and Merkle trees, as in certificate transparency logs, Git's history and ledger databases like Amazon QLDB (since retired) or immudb, let anyone verify that history was not rewritten. In interviews, add a reconciliation or verification job to designs that handle money or critical records.

```python
import hashlib
def chain(entries):
    h, out = "0" * 64, []
    for e in entries:
        h = hashlib.sha256((h + e).encode()).hexdigest(); out.append(h)
    return out
ledger = ["+100 u1", "-30 u1", "+5 u2"]
published = chain(ledger)[-1]                              # e.g. published daily
tampered = ["+100 u1", "-3 u1", "+5 u2"]
print(chain(ledger)[-1] == published, chain(tampered)[-1] == published)
# Output:
# True False
```

Assume bugs will corrupt data and verify continuously: recompute derived data, reconcile invariants, test restores, and use hash chains for tamper evidence.

![Trust, but verify: auditing data systems](/content/14_Designing_Data_Intensive_Applications/13_A_Philosophy_of_Streaming_Systems/diagrams/streaming-philosophy-17-trust-but-verify-auditing-data-systems.png)

*Source: [`diagrams/streaming-philosophy.drawio`](/content/14_Designing_Data_Intensive_Applications/13_A_Philosophy_of_Streaming_Systems/diagrams/streaming-philosophy.drawio), page 17.*

## Summary: building correct systems from dataflow

No single tool serves every need, so systems combine specialized stores. Integrate them by writing each fact once to a system of record and deriving every other view through an ordered log, using batch and stream processing as deterministic derivation functions. That lets you reprocess for evolution, unify batch and streaming in one engine, and unbundle the database into logs, indexes and view engines connected by change streams. Application code becomes derivation logic outside the database, and services can subscribe to each other's changes instead of calling each other synchronously. Derived state can reach all the way to clients, and even reads can be events.

Correctness comes from end-to-end thinking rather than from any one component: unique request IDs created at the origin and deduplicated everywhere, constraints enforced by partitioned logs with deterministic processors, a clear split between timeliness and integrity with compensation where acceptable, and continuous verification. In interviews, this chapter's ideas let you explain why your design uses a log as the backbone and how you know the data is still right.

```text
integration   one system of record per fact → ordered log → derived stores
evolution     rebuild new views from the log in parallel, then switch
correctness   request IDs end to end, idempotent consumers, log-based constraints
consistency   strong integrity always; timeliness where needed; apologize where allowed
verification  recompute and compare, reconcile invariants, hash-chained history
```

Use an ordered log as the backbone, derive everything else deterministically, and guarantee correctness with end-to-end IDs, log-enforced constraints and continuous verification.

![Summary: building correct systems from dataflow](/content/14_Designing_Data_Intensive_Applications/13_A_Philosophy_of_Streaming_Systems/diagrams/streaming-philosophy-18-summary-building-correct-systems-from-dataflow.png)

*Source: [`diagrams/streaming-philosophy.drawio`](/content/14_Designing_Data_Intensive_Applications/13_A_Philosophy_of_Streaming_Systems/diagrams/streaming-philosophy.drawio), page 18.*
