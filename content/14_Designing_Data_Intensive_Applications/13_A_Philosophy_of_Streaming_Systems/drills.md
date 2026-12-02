# A Philosophy of Streaming Systems — Drills

Answer each drill before reading its answer.

## Draw the dataflow

A marketplace keeps listings in Postgres. It needs full-text search, a "recently viewed" cache per user, a daily revenue report and fraud features. Sketch the dataflow so that no fact is written independently to two stores.

**Answer**

Postgres is the system of record for listings and orders. Debezium streams its changes into Kafka topics keyed by listing or order ID. Consumers derive the Elasticsearch index, the fraud feature store (a Flink job) and lakehouse tables (Iceberg) for the daily revenue report. View events go from the app to their own Kafka topic, the system of record for views, and a consumer maintains the per-user "recently viewed" cache. Every derived store can be rebuilt by replaying its topic. See [data integration by deriving data](#14_Designing_Data_Intensive_Applications/13_A_Philosophy_of_Streaming_Systems/concepts/data-integration-by-deriving-data).

## Transaction or derivation?

For each, choose a distributed transaction or log-based derivation: (a) keeping a search index in step with a product table; (b) moving money between two accounts held in different shards of the same CockroachDB cluster; (c) updating a CRM and a billing system run by different vendors when a customer upgrades.

**Answer**

(a) Derivation via CDC: the index may lag by seconds, and the database must not be blocked by search outages. (b) A database-internal distributed transaction: CockroachDB provides it with replicated coordinators, and the invariant needs atomicity. (c) Derivation with idempotent consumers keyed by an upgrade event ID (or an outbox), because XA across vendors is impractical; reconcile periodically. See [derived data versus distributed transactions](#14_Designing_Data_Intensive_Applications/13_A_Philosophy_of_Streaming_Systems/concepts/derived-data-versus-distributed-transactions).

## Fix the ordering bug

A `price-changed` topic is partitioned by a random key, and the search index sometimes ends up with an older price than the database. Why, and what is the fix?

**Answer**

With random keys, two changes to the same product can land in different partitions and be consumed in either order, so the older change may be applied last. Key the topic by product ID so all of a product's changes share a partition and arrive in order, and also make the consumer reject updates whose version or LSN is older than what the index already holds. See [the limits of total ordering and capturing causality](#14_Designing_Data_Intensive_Applications/13_A_Philosophy_of_Streaming_Systems/concepts/the-limits-of-total-ordering-and-capturing-causality).

## Plan a reindex

The search team must change how product titles are tokenized, which needs a full reindex of 300 million documents, with zero downtime and the ability to roll back. Outline the steps.

**Answer**

(1) Create `products_v2` with the new mapping. (2) Start a second consumer that replays the product topic, compacted or from a snapshot plus changes, into `products_v2` while the v1 consumer keeps running. (3) When v2 has caught up, compare document counts and sample queries. (4) Shift search traffic to v2 gradually through an alias or a feature flag. (5) Keep v1 updated for a rollback window, then delete it. See [reprocessing data for application evolution](#14_Designing_Data_Intensive_Applications/13_A_Philosophy_of_Streaming_Systems/concepts/reprocessing-data-for-application-evolution).

## Integrated or unbundled?

A 6-person team runs a SaaS app on one Postgres instance (400 GB). They want semantic search over 2 million documents and are considering adding Kafka, Debezium, Elasticsearch and a vector database. What do you recommend?

**Answer**

Stay integrated for now: add pgvector with an HNSW index (and Postgres full-text search if needed) inside the same database. 2 million embeddings fit comfortably, queries stay transactional with the rest of the data, and the team avoids running four new systems. Unbundle later if vector search load or size outgrows Postgres, at which point CDC into a dedicated vector store is the clean path. See [making unbundling work](#14_Designing_Data_Intensive_Applications/13_A_Philosophy_of_Streaming_Systems/concepts/making-unbundling-work-unbundled-versus-integrated-systems).

## Stop the double charge

A mobile app retries `POST /orders` when the network drops. The backend uses Postgres transactions and Kafka with exactly-once processing, yet some customers are charged twice. Where should the fix go?

```python
import uuid
op_id = str(uuid.uuid4())                       # generated when the user taps "Place order"
attempts = [op_id, op_id]                       # the app retries with the SAME id
seen, charges = set(), 0
for a in attempts:
    if a not in seen: seen.add(a); charges += 1
print(charges)
# Output:
# 1
```

**Answer**

At the ends. The duplicate comes from the client retrying a request whose first attempt succeeded, which no database transaction or broker setting can detect. Generate an operation ID on the device when the user taps the button, send it with every retry, store it under a unique constraint in the same transaction as the order, and pass it as the idempotency key to the payment provider. See [exactly-once execution and duplicate suppression](#14_Designing_Data_Intensive_Applications/13_A_Philosophy_of_Streaming_Systems/concepts/exactly-once-execution-and-duplicate-suppression) and [the end-to-end argument](#14_Designing_Data_Intensive_Applications/13_A_Philosophy_of_Streaming_Systems/concepts/the-end-to-end-argument).

## Timeliness or integrity?

Classify each problem: (a) a dashboard shows revenue 40 seconds out of date; (b) a refund event was consumed twice and the customer got double money back; (c) a user's profile change appears in search 2 minutes later; (d) an index lost 0.1% of documents after a consumer bug.

**Answer**

(a) and (c) are timeliness: they heal once consumers catch up, and are fixed by reducing lag or reading from the source where freshness matters. (b) and (d) are integrity violations: they will not fix themselves. (b) needs idempotent processing keyed by refund ID plus a compensating entry; (d) needs a rebuild of the index from the log and a reconciliation job to detect such gaps. See [timeliness and integrity](#14_Designing_Data_Intensive_Applications/13_A_Philosophy_of_Streaming_Systems/concepts/timeliness-and-integrity).

## Add verification

A payments platform derives account balances from an event log into a Postgres table. Propose two automated checks that would catch silent corruption.

**Answer**

(1) A nightly job that recomputes every balance from the event log and compares it with the table, alerting on any mismatch. (2) An invariant check that the sum of all balances equals the sum of all journal entries, and that each day's totals match the payment provider's settlement report (reconciliation). Optionally, hash-chain the event log and publish daily digests so tampering is detectable. See [trust, but verify](#14_Designing_Data_Intensive_Applications/13_A_Philosophy_of_Streaming_Systems/concepts/trust-but-verify-auditing-data-systems).
