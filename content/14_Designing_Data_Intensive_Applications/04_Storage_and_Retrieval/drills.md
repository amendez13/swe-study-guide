# Storage and Retrieval — Drills

Answer each drill before reading its answer.

## Predict the LSM read

An LSM-tree has a memtable and three SSTables (newest first). Which value does `get("k")` return for each case: (a) memtable has no `k`, SST1 has `k=tombstone`, SST2 has `k=5`; (b) memtable has `k=9`, SST3 has `k=1`; (c) no level has `k`?

**Answer**

(a) Not found. The newest record is the tombstone, which hides the older value until compaction removes both. (b) 9, because the memtable is newest. (c) Not found; with Bloom filters the engine usually skips all three files without reading a data block. See [SSTables](#14_Designing_Data_Intensive_Applications/04_Storage_and_Retrieval/concepts/sstables-sorted-files-from-a-memtable).

## Size the Bloom filter

A store has 500 million keys and you want about a 1% false-positive rate. Using the formula m = −n·ln(p)/(ln 2)², how much memory do the filters need?

```python
import math
n, p = 500_000_000, 0.01
m_bits = -n * math.log(p) / math.log(2) ** 2
print(f"{m_bits / n:.1f} bits/key, {m_bits / 8 / 2**20:.0f} MiB, k={round(m_bits / n * math.log(2))}")
# Output:
# 9.6 bits/key, 571 MiB, k=7
```

**Answer**

About 9.6 bits per key, roughly 571 MiB in total, with 7 hash functions. That fits in RAM on a storage node; cutting the false-positive rate to 0.1% adds about 4.8 bits per key. See [Bloom filters](#14_Designing_Data_Intensive_Applications/04_Storage_and_Retrieval/concepts/bloom-filters).

## Choose the compaction strategy

Pick a Cassandra compaction strategy for each table: (a) IoT readings written once, queried for the last 24 hours, expiring after 30 days; (b) user profiles updated often and read on every request; (c) an append-heavy audit log read rarely.

**Answer**

(a) Time-window compaction: SSTables group by time window, and whole expired windows are dropped without rewriting. (b) Leveled compaction: frequent updates would spread versions over many size tiers, and leveled keeps each key in few files, so reads stay fast. (c) Size-tiered (or unified compaction tuned toward tiering): lowest write amplification, and slow reads do not matter. See [compaction strategies](#14_Designing_Data_Intensive_Applications/04_Storage_and_Retrieval/concepts/compaction-strategies).

## Fix the index

This query is slow on a 50-million-row table. Which index helps, and why does an index on `(created_at, tenant_id)` help less?

```sql
-- postgres (assumes a payments table)
SELECT id, amount FROM payments
WHERE tenant_id = 42 AND created_at >= '2024-06-01'
ORDER BY created_at LIMIT 100;
```

**Answer**

Create `(tenant_id, created_at)`, with the equality column first and the range column last. The query becomes a single range scan within tenant 42, already in `created_at` order, so it stops after 100 rows. With `(created_at, tenant_id)` the scan covers every tenant's rows since June and filters out the other tenants. Adding `INCLUDE (amount)` in Postgres allows an index-only scan. See [secondary and multicolumn indexes](#14_Designing_Data_Intensive_Applications/04_Storage_and_Retrieval/concepts/secondary-and-multicolumn-indexes).

## B-tree or LSM?

A metrics ingestion service writes 300,000 small points per second and reads mostly recent ranges per series. A billing service does 2,000 transactions per second with strict read latency SLOs and many secondary-index lookups. Choose an engine family for each.

**Answer**

Metrics: an LSM-tree (or a time-series engine built on the same idea) with time-window compaction, since sequential writes and compression matter most. Billing: a B-tree relational database such as Postgres or InnoDB, for predictable point reads, mature transactions and secondary indexes. Benchmark both against the real workload before committing. See [comparing B-trees and LSM-trees](#14_Designing_Data_Intensive_Applications/04_Storage_and_Retrieval/concepts/comparing-b-trees-and-lsm-trees).

## How many bytes are scanned?

A table has 1 billion rows and 120 columns of 8 bytes each. A query reads 3 columns, filters on `day`, and the table is sorted by `day` in blocks covering one day each over 1,000 days. Estimate bytes read in a row store, a column store, and a column store with block skipping for a 7-day filter (ignore compression).

```python
rows, cols, width, used, days, wanted = 1_000_000_000, 120, 8, 3, 1000, 7
print(rows * cols * width / 1e9, rows * used * width / 1e9, rows * used * width * wanted / days / 1e9, "GB")
# Output:
# 960.0 24.0 0.168 GB
```

**Answer**

960 GB for the row store, 24 GB for the column store, and 168 MB with zone-map skipping, before compression shrinks it further. That 5,000× gap is why analytics uses sorted column stores. See [sort order and writes in column stores](#14_Designing_Data_Intensive_Applications/04_Storage_and_Retrieval/concepts/sort-order-and-writes-in-column-stores).

## Spot the ingestion problem

An app inserts one row per HTTP request into ClickHouse, about 2,000 inserts per second. After an hour, inserts fail with "too many parts". Why, and how do you fix it?

**Answer**

Each insert creates a new part, a small sorted columnar file, and background merges cannot keep up with thousands of tiny parts per second. Batch inserts (for example, flush every second or every 10,000 rows from a buffer or Kafka consumer), or enable asynchronous inserts so the server batches them. Column stores want bulk writes. See [sort order and writes in column stores](#14_Designing_Data_Intensive_Applications/04_Storage_and_Retrieval/concepts/sort-order-and-writes-in-column-stores).

## Pick the index type

Which index serves each query? (a) restaurants within 2 km of a point; (b) support tickets mentioning "refund" and "late"; (c) help articles similar in meaning to a user's question; (d) orders by `order_id`.

**Answer**

(a) A multidimensional index: PostGIS GiST or a geohash/S2 cell index. (b) An inverted index: Postgres GIN on a `tsvector`, or Elasticsearch. (c) An ANN vector index over embeddings, such as pgvector HNSW. (d) The primary-key B-tree. See [multidimensional indexes](#14_Designing_Data_Intensive_Applications/04_Storage_and_Retrieval/concepts/multidimensional-indexes), [full-text search](#14_Designing_Data_Intensive_Applications/04_Storage_and_Retrieval/concepts/full-text-search) and [vector embeddings](#14_Designing_Data_Intensive_Applications/04_Storage_and_Retrieval/concepts/vector-embeddings-and-similarity-search).

## Durable enough?

A team stores shopping carts in Redis with `appendfsync everysec` and no replica. Another team wants to store ledger entries there too. What do you tell them?

**Answer**

With `everysec`, a crash can lose about one second of acknowledged writes, and with no replica a disk loss loses everything since the last snapshot. That is acceptable for carts, which are recoverable and low value, but not for a ledger, which needs synchronous durability. Keep the ledger in a database that fsyncs its WAL on commit and replicates, such as Postgres with a synchronous standby. See [keeping everything in memory](#14_Designing_Data_Intensive_Applications/04_Storage_and_Retrieval/concepts/keeping-everything-in-memory).
