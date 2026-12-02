# Storage and Retrieval

## An append-only log with a hash index

The simplest durable key-value store appends each write as a record to the end of a file, and reads by scanning for the last record with that key. Appends are fast because they are sequential I/O, but reads are O(n). An index fixes reads: keep an in-memory hash map from each key to the byte offset of its latest record, and a read becomes one seek. This is essentially Bitcask, the default storage engine of the Riak database.

Every index speeds up reads and slows down writes, because each write must also update the index. That is why databases do not index everything by default and leave the choice to you. The log-plus-hash design has clear limits: all keys must fit in RAM, range queries ("all keys between `user:100` and `user:200`") need a full scan, and the log grows forever unless you break it into segments and compact them by keeping only the latest value per key. Deletes are written as a special tombstone record. In an interview, this is a good warm-up answer because it introduces logs, indexes, segments, compaction and tombstones, which the following cards build on.

```python
import io
log, index = io.BytesIO(), {}
def put(k, v):
    index[k] = log.seek(0, 2)                      # offset of the new record = end of file
    log.write(f"{k},{v}\n".encode())
def get(k):
    log.seek(index[k]); return log.readline().decode().strip().split(",", 1)[1]
put("cart:7", "2 items"); put("cart:9", "empty"); put("cart:7", "3 items")
print(get("cart:7"), index)
# Output:
# 3 items {'cart:7': 28, 'cart:9': 15}
```

An append-only log with an in-memory hash index gives fast writes and point reads, but needs RAM for every key, compaction, and gives no range queries.

![An append-only log with a hash index](/content/14_Designing_Data_Intensive_Applications/04_Storage_and_Retrieval/diagrams/storage-and-retrieval-1-an-append-only-log-with-a-hash-index.png)

*Source: [`diagrams/storage-and-retrieval.drawio`](/content/14_Designing_Data_Intensive_Applications/04_Storage_and_Retrieval/diagrams/storage-and-retrieval.drawio), page 1.*

## SSTables: sorted files from a memtable

A Sorted String Table (SSTable) is an immutable file of key-value pairs sorted by key. Because it is sorted, you do not need every key in memory: a sparse index holding, say, one key per 4 KB block tells you which block to read, and a range scan reads consecutive blocks. Blocks are usually compressed, and each file carries an index and a Bloom filter in its footer. LevelDB, RocksDB, Cassandra, ScyllaDB and HBase all use them.

Writes cannot be sorted on disk directly, so they first go to a memtable, an in-memory sorted structure such as a skip list or red-black tree, and to a write-ahead log for crash recovery. When the memtable reaches a threshold (64 MB by default in RocksDB), it is written out as a new SSTable in one sequential pass and the log can be discarded. Reads check the memtable, then SSTables from newest to oldest. Over time, files are merged with a mergesort-style pass that keeps only the newest value for each key and drops tombstones once safe. Because inputs are sorted, merging streams through files much larger than memory. This whole design is the log-structured merge-tree (LSM-tree).

```python
import heapq
older = [("a", 1), ("c", 3), ("d", 4)]               # each SSTable is sorted by key
newer = [("b", 20), ("c", 30), ("d", None)]          # None = tombstone
merged = {}
for key, age, val in heapq.merge(*[[(k, -i, v) for k, v in t] for i, t in enumerate([older, newer])]):
    merged.setdefault(key, val)                      # first seen = newest (age sorts newest first)
print([(k, v) for k, v in merged.items() if v is not None])
# Output:
# [('a', 1), ('b', 20), ('c', 30)]
```

LSM-trees buffer writes in a sorted memtable, flush them as immutable sorted SSTables, and merge files in the background, keeping the newest value per key.

![SSTables: sorted files from a memtable](/content/14_Designing_Data_Intensive_Applications/04_Storage_and_Retrieval/diagrams/storage-and-retrieval-2-sstables-sorted-files-from-a-memtable.png)

*Source: [`diagrams/storage-and-retrieval.drawio`](/content/14_Designing_Data_Intensive_Applications/04_Storage_and_Retrieval/diagrams/storage-and-retrieval.drawio), page 2.*

## Bloom filters

An LSM-tree must check every SSTable that might contain a key, so a lookup for a key that does not exist would read every file. A Bloom filter avoids that. It is a compact bit array plus k hash functions: adding a key sets k bits, and a lookup checks those k bits. If any bit is 0, the key is definitely absent and the file is skipped. If all are 1, the key is probably present, with a small false-positive rate.

The false-positive rate depends on bits per key. About 10 bits per key with 7 hash functions gives roughly 1% false positives, which is RocksDB's classic setting. Filters never give false negatives, so correctness is unaffected; a false positive only costs one wasted block read. Bloom filters cannot delete keys (counting Bloom filters and cuckoo filters can) and do not help range queries, although RocksDB offers prefix Bloom filters for prefix scans. Beyond storage engines they appear in Cassandra's read path, in Chrome's old Safe Browsing check, in CDNs avoiding caching one-hit wonders, and in join optimizations. In interviews, state the guarantee precisely: "no false negatives, tunable false positives".

```python
import hashlib
M, K = 1000, 7
bits = [0] * M
def hashes(key):
    return [int(hashlib.sha256(f"{i}:{key}".encode()).hexdigest(), 16) % M for i in range(K)]
def add(key):
    for h in hashes(key): bits[h] = 1
def maybe_contains(key):
    return all(bits[h] for h in hashes(key))
for i in range(100): add(f"user:{i}")
false_pos = sum(maybe_contains(f"other:{i}") for i in range(10_000))
print(maybe_contains("user:42"), f"false positives {false_pos / 10_000:.1%}")
# Output:
# True false positives 1.0%
```

A Bloom filter answers "definitely not here" or "probably here" in a few bits per key, letting LSM reads skip files that cannot contain the key.

![Bloom filters](/content/14_Designing_Data_Intensive_Applications/04_Storage_and_Retrieval/diagrams/storage-and-retrieval-3-bloom-filters.png)

*Source: [`diagrams/storage-and-retrieval.drawio`](/content/14_Designing_Data_Intensive_Applications/04_Storage_and_Retrieval/diagrams/storage-and-retrieval.drawio), page 3.*

## Compaction strategies

Compaction merges SSTables to drop overwritten values and tombstones and to bound how many files a read must check. The two main strategies trade write cost against read cost and space. Size-tiered compaction (the Cassandra default, STCS) waits until there are several SSTables of similar size and merges them into one bigger file. It writes each byte relatively few times, but a key may exist in many tiers, so reads check more files, and a large merge temporarily needs free space roughly equal to the data being merged.

Leveled compaction (the RocksDB and LevelDB default, and Cassandra's LCS) organizes files into levels, each about 10 times larger than the previous, with non-overlapping key ranges within each level. A key lives in at most one file per level, so reads are cheaper and space overhead is low (about 10% extra), but data is rewritten each time it moves down a level, which raises write amplification. Cassandra 5 adds unified compaction (UCS), which can be tuned between the two. Time-window compaction suits time series data that expires by TTL, because whole files can be dropped. In interviews, link the strategy to the workload: write-heavy and rarely read favors size-tiered, while read-heavy with updates favors leveled.

```text
                 write amplification   read amplification   space amplification
size-tiered      low                   higher               high (temporary 2x)
leveled          higher (~10x/level)   low                  low (~1.1x)
time-window      low                   low for recent data  low; whole files expire
```

Compaction strategy is a trade-off: size-tiered favors writes, leveled favors reads and space, and time-window suits expiring time series.

![Compaction strategies](/content/14_Designing_Data_Intensive_Applications/04_Storage_and_Retrieval/diagrams/storage-and-retrieval-4-compaction-strategies.png)

*Source: [`diagrams/storage-and-retrieval.drawio`](/content/14_Designing_Data_Intensive_Applications/04_Storage_and_Retrieval/diagrams/storage-and-retrieval.drawio), page 4.*

## B-trees

The B-tree is the standard index structure in relational databases: Postgres, MySQL InnoDB, SQL Server, Oracle and SQLite all use it. It splits data into fixed-size pages, typically 4–16 KB (8 KB in Postgres, 16 KB in InnoDB). Each page holds sorted keys and, in internal pages, pointers to child pages covering the ranges between those keys. A lookup starts at the root and follows one pointer per level down to a leaf page that holds the value or a reference to it.

Because each page has hundreds of children (the branching factor), the tree is shallow: four levels of 8 KB pages with a branching factor of 500 address about 62 billion keys, and the top levels stay cached in memory. Updates overwrite a page in place. An insert into a full page splits it into two half-full pages and adds a key to the parent, which keeps the tree balanced so depth grows as O(log n). Range scans walk adjacent leaf pages in order. In an interview, explain the depth calculation and the in-place page update; both contrast directly with the LSM-tree's append-only design.

```python
import math
branching, page_kb = 500, 8
for keys in (10**6, 10**9, 10**11):
    print(f"{keys:.0e} keys -> depth {math.ceil(math.log(keys, branching))}")
# Output:
# 1e+06 keys -> depth 3
# 1e+09 keys -> depth 4
# 1e+11 keys -> depth 5
```

A B-tree stores sorted keys in fixed-size pages with a high branching factor, so any key is a few page reads away and pages are updated in place.

![B-trees](/content/14_Designing_Data_Intensive_Applications/04_Storage_and_Retrieval/diagrams/storage-and-retrieval-5-b-trees.png)

*Source: [`diagrams/storage-and-retrieval.drawio`](/content/14_Designing_Data_Intensive_Applications/04_Storage_and_Retrieval/diagrams/storage-and-retrieval.drawio), page 5.*

## Making B-trees reliable and B-tree variants

Overwriting pages in place is dangerous: a crash in the middle of a page split could leave a parent pointing at a half-written child. B-tree databases therefore write every change first to a write-ahead log (WAL, called the redo log in InnoDB), an append-only file that is flushed with `fsync` before the change is considered committed. After a crash, the database replays the WAL to restore consistent pages. Torn pages, where only part of an 8 KB page reached disk, are handled by Postgres's full-page writes and InnoDB's doublewrite buffer. Concurrent threads are kept out of each other's way with lightweight latches on pages.

Variants trade differently. B+ trees, which most engines actually use, keep values only in the leaves and link leaves together for fast range scans. Copy-on-write B-trees, as in LMDB and Btrfs, never modify pages: they write a new copy of the changed path up to a new root, which gives crash safety and consistent snapshots without a WAL. Internal pages can store abbreviated key prefixes to raise the branching factor. Some engines also try to lay leaves out sequentially on disk to speed up scans. In an interview, the key point is that WAL plus `fsync` is what makes "committed" mean durable.

```python
import sqlite3, os, tempfile
path = os.path.join(tempfile.mkdtemp(), "wal.db")
db = sqlite3.connect(path)
print(db.execute("pragma journal_mode=wal").fetchone())          # SQLite's B-tree + write-ahead log
db.execute("create table t(x)"); db.execute("insert into t values (1)"); db.commit()
print(sorted(f.split(".")[-1] for f in os.listdir(os.path.dirname(path))))
# Output:
# ('wal',)
# ['db', 'db-shm', 'db-wal']
```

B-trees achieve crash safety with a write-ahead log plus torn-page protection, while variants such as B+ trees and copy-on-write trees trade layout and snapshot behavior.

![Making B-trees reliable and B-tree variants](/content/14_Designing_Data_Intensive_Applications/04_Storage_and_Retrieval/diagrams/storage-and-retrieval-6-making-b-trees-reliable-and-b-tree-variants.png)

*Source: [`diagrams/storage-and-retrieval.drawio`](/content/14_Designing_Data_Intensive_Applications/04_Storage_and_Retrieval/diagrams/storage-and-retrieval.drawio), page 6.*

## Comparing B-trees and LSM-trees

LSM-trees usually win on write throughput. Writes become sequential appends and sorted flushes, which suits both disks and SSDs, and compression works well on immutable sorted files, so they use less space. B-trees overwrite random pages, and each change writes at least the WAL record plus a whole page, often 8–16 KB to change a few bytes. B-trees usually win on read predictability. A key lives in exactly one place, so a read costs a fixed number of page reads, while an LSM read may check the memtable and several levels, relying on Bloom filters.

Write amplification, the bytes written to disk per byte of logical data, matters because it consumes disk bandwidth and wears SSDs. Leveled LSM compaction may rewrite data 10–30 times over its life; a B-tree writes a full page per change. Disk space differs as well: B-trees fragment and leave pages partly empty, while LSM-trees keep obsolete versions until compaction. The biggest operational risk for LSM-trees is compaction falling behind under sustained writes, which makes reads slow and the disk fill up; RocksDB then throttles writes ("write stalls"). In interviews, say "it depends on the workload, so benchmark it", then name these specific factors.

```text
                        B-tree (InnoDB, Postgres)    LSM-tree (RocksDB, Cassandra)
write pattern           random page overwrites       sequential appends + compaction
point read              fixed ~depth page reads      memtable + levels, Bloom filters
range scan              walk linked leaves           merge iterators over levels
write amplification     page per change + WAL        rewrites per compaction level
space                   fragmentation, empty space   obsolete versions until compacted
risk                    random I/O under load        compaction debt → write stalls
```

LSM-trees favor write throughput and compression, B-trees favor predictable reads, and both pay write amplification in different forms.

![Comparing B-trees and LSM-trees](/content/14_Designing_Data_Intensive_Applications/04_Storage_and_Retrieval/diagrams/storage-and-retrieval-7-comparing-b-trees-and-lsm-trees.png)

*Source: [`diagrams/storage-and-retrieval.drawio`](/content/14_Designing_Data_Intensive_Applications/04_Storage_and_Retrieval/diagrams/storage-and-retrieval.drawio), page 7.*

## Secondary and multicolumn indexes

A primary key index identifies each row uniquely. A secondary index is an additional index on another column, such as `orders(customer_id)`, and its keys are not unique, so each index entry points to many rows. Engines handle that by making the index key unique (appending the row ID) or by storing a list of row IDs per key. B-trees and LSM-trees can both act as secondary indexes; in RocksDB-based databases such as MyRocks and CockroachDB, a secondary index is simply another set of key-value pairs.

A multicolumn (concatenated, composite) index sorts by the first column, then by the second within it, and so on, the same ordering as `ORDER BY a, b`. It serves queries that constrain a leading prefix of its columns: an index on `(customer_id, created_at)` answers "orders by customer 7 in March" with one range scan, but cannot help "all orders in March" across customers. Column order is the key design decision: put equality columns first and the range column last. Every extra index costs write time and space. In interviews, read the query's `WHERE` and `ORDER BY` clauses and derive the index from them, then confirm with `EXPLAIN`.

```python
import sqlite3
db = sqlite3.connect(":memory:")
db.execute("create table orders(id integer primary key, customer_id int, created_at text, total int)")
db.execute("create index by_cust_time on orders(customer_id, created_at)")
for q in ("select * from orders where customer_id = 7 and created_at >= '2024-03-01'",
          "select * from orders where created_at >= '2024-03-01'"):
    print(db.execute("explain query plan " + q).fetchall()[0][3])
# Output:
# SEARCH orders USING INDEX by_cust_time (customer_id=? AND created_at>?)
# SCAN orders
```

Secondary indexes add lookup paths at a write cost, and multicolumn indexes serve only queries that constrain a leading prefix of their columns.

![Secondary and multicolumn indexes](/content/14_Designing_Data_Intensive_Applications/04_Storage_and_Retrieval/diagrams/storage-and-retrieval-8-secondary-and-multicolumn-indexes.png)

*Source: [`diagrams/storage-and-retrieval.drawio`](/content/14_Designing_Data_Intensive_Applications/04_Storage_and_Retrieval/diagrams/storage-and-retrieval.drawio), page 8.*

## Clustered, heap and covering indexes

An index entry either holds the row itself or a reference to it. In a heap file design (Postgres), rows live in an unordered heap and every index, including the primary key, stores a pointer to the row's location (a tuple ID). In a clustered index (MySQL InnoDB, SQL Server's clustered index), the table is the primary key B-tree, and rows are stored inside its leaf pages. Secondary indexes then store the primary key, so a lookup by a secondary index costs two tree traversals.

A covering index stores extra columns inside the index so a query can be answered from the index alone, with no visit to the table. Postgres has `CREATE INDEX ... INCLUDE (...)` and index-only scans, although it must check the visibility map to know whether rows are visible. In SQL Server and InnoDB any secondary index implicitly covers the primary key columns. Covering indexes speed up hot reads but duplicate data, enlarge the index and add write cost. In interviews, a covering index is the standard answer to "this query is hot and reads only three columns": show `EXPLAIN` turning a lookup into an index-only scan.

```python
import sqlite3
db = sqlite3.connect(":memory:")
db.execute("create table orders(id integer primary key, customer_id int, status text, total int, notes text)")
q = "select status, total from orders where customer_id = 7"
db.execute("create index by_cust on orders(customer_id)")
print(db.execute("explain query plan " + q).fetchall()[0][3])
db.execute("create index by_cust_cov on orders(customer_id, status, total)")
print(db.execute("explain query plan " + q).fetchall()[0][3])
# Output:
# SEARCH orders USING INDEX by_cust (customer_id=?)
# SEARCH orders USING COVERING INDEX by_cust_cov (customer_id=?)
```

Heap tables point from every index to the row, clustered tables store rows in the primary key tree, and covering indexes answer queries without touching the table.

![Clustered, heap and covering indexes](/content/14_Designing_Data_Intensive_Applications/04_Storage_and_Retrieval/diagrams/storage-and-retrieval-9-clustered-heap-and-covering-indexes.png)

*Source: [`diagrams/storage-and-retrieval.drawio`](/content/14_Designing_Data_Intensive_Applications/04_Storage_and_Retrieval/diagrams/storage-and-retrieval.drawio), page 9.*

## Keeping everything in memory

As RAM became cheap, many datasets fit entirely in memory, possibly spread across machines. In-memory stores include Redis and Memcached (caches and data structures), VoltDB and SAP HANA (relational), and Aerospike in its in-memory mode. Durability is still possible: Redis offers append-only file (AOF) logging and RDB snapshots, VoltDB replicates and snapshots, and some systems rely on battery-backed RAM or replication across machines.

A disk-based database whose working set fits in RAM already serves most reads from its buffer pool, so in-memory engines gain less from skipping disk reads than people expect. Their larger win comes from dropping machinery a disk engine needs: buffer-pool management, page-oriented record layouts, and fine-grained locking and latching, which studies of OLTP engines (such as the 2008 paper "OLTP Through the Looking Glass") found consumed most CPU time. Some in-memory engines also run each partition single-threaded, avoiding locks entirely. In-memory stores can also offer data structures that are hard on disk, such as Redis sorted sets, HyperLogLog and streams. The costs are RAM price per GB, longer restarts while reloading or replaying the log, and a working set that must fit. In interviews, be precise about durability. Redis with `appendfsync everysec` can lose about a second of writes on a crash, which is fine for a cache or leaderboard but not for payments.

```python
import heapq
scores = {"ana": 310, "bo": 450, "cy": 120, "dee": 450}      # what a sorted set gives you
top = heapq.nlargest(3, scores.items(), key=lambda kv: (kv[1], kv[0]))
print(top)
# Output:
# [('dee', 450), ('bo', 450), ('ana', 310)]
```

In-memory databases are fast mainly because they skip disk-format encoding, and they need logging, snapshots or replication to be durable.

![Keeping everything in memory](/content/14_Designing_Data_Intensive_Applications/04_Storage_and_Retrieval/diagrams/storage-and-retrieval-10-keeping-everything-in-memory.png)

*Source: [`diagrams/storage-and-retrieval.drawio`](/content/14_Designing_Data_Intensive_Applications/04_Storage_and_Retrieval/diagrams/storage-and-retrieval.drawio), page 10.*

## Analytics storage and cloud data warehouses

Analytical queries scan large parts of a table, so storage for analytics is optimized for scan throughput, not single-row latency. Classic warehouses such as Teradata and Vertica were shared-nothing appliances. Today's cloud data warehouses (Snowflake, BigQuery, Amazon Redshift, Databricks SQL, ClickHouse Cloud) separate storage from compute: table data lives as compressed columnar files in object storage, and query engines scale up or down independently and are billed by usage.

That architecture also opens the data to other tools. Open table formats (Apache Iceberg, Delta Lake, Apache Hudi) describe which Parquet files make up a table snapshot, so Spark, Trino, Flink and the warehouse can read and write the same tables. The query engine, the storage format, the metadata catalog and the compute cluster are increasingly separate components you can combine. Costs to remember: object storage has high per-request latency, so engines cache hot data on local SSD; small files hurt performance and need compaction; and pay-per-query pricing makes careless full scans expensive (BigQuery charges by bytes scanned on demand). In interviews, mention partitioning and clustering to limit bytes scanned.

```text
query engine (Snowflake / Trino / Spark) ─► catalog (table → snapshot → files)
                                          └► object storage: s3://lake/orders/date=2024-05-01/part-0001.parquet
compute: scale to zero, pay per second or per byte scanned; storage: cheap, durable, shared
```

Cloud warehouses store columnar files in object storage with independent compute, and open table formats let many engines share the same tables.

![Analytics storage and cloud data warehouses](/content/14_Designing_Data_Intensive_Applications/04_Storage_and_Retrieval/diagrams/storage-and-retrieval-11-analytics-storage-and-cloud-data-warehouses.png)

*Source: [`diagrams/storage-and-retrieval.drawio`](/content/14_Designing_Data_Intensive_Applications/04_Storage_and_Retrieval/diagrams/storage-and-retrieval.drawio), page 11.*

## Column-oriented storage and compression

Row-oriented storage keeps all of a row's values together, which suits OLTP. A query that reads 3 of 200 columns over a billion rows would still read all 200 from disk. Column-oriented storage keeps each column's values together in their own file or segment, with rows in the same order in every column, so the query reads only the 3 columns it needs. Parquet and ORC files, Snowflake, BigQuery's Capacitor format, ClickHouse, DuckDB and Redshift all store columns.

Columns compress extremely well because values in one column are similar and often repetitive. Techniques include dictionary encoding (replace strings with small integer codes), run-length encoding (store "value × count"), bitmap encoding (one bit per row per distinct value, good for low-cardinality columns such as country), delta encoding for sorted timestamps, and general-purpose codecs such as Zstandard or Snappy on top. Compressed columns also make better use of memory bandwidth and CPU caches, and bitmaps let filters run as fast bitwise ANDs and ORs. In interviews, explain that this is why `SELECT *` is costly in a column store and why low-cardinality columns are cheap to filter.

```python
country = ["DE", "DE", "DE", "FR", "FR", "DE", "US", "US", "US", "US"]
dictionary = {v: i for i, v in enumerate(sorted(set(country)))}
codes = [dictionary[v] for v in country]
rle, prev = [], None
for c in codes:                                   # run-length encode the dictionary codes
    if c == prev: rle[-1][1] += 1
    else: rle.append([c, 1]); prev = c
bitmap_fr = "".join("1" if v == "FR" else "0" for v in country)
print(dictionary, rle, bitmap_fr)
# Output:
# {'DE': 0, 'FR': 1, 'US': 2} [[0, 3], [1, 2], [0, 1], [2, 4]] 0001100000
```

Column stores read only the columns a query needs and compress them heavily with dictionaries, run-length and bitmap encodings.

![Column-oriented storage and compression](/content/14_Designing_Data_Intensive_Applications/04_Storage_and_Retrieval/diagrams/storage-and-retrieval-12-column-oriented-storage-and-compression.png)

*Source: [`diagrams/storage-and-retrieval.drawio`](/content/14_Designing_Data_Intensive_Applications/04_Storage_and_Retrieval/diagrams/storage-and-retrieval.drawio), page 12.*

## Sort order and writes in column stores

A column store can sort all its columns by one or more chosen keys, as long as every column uses the same row order. Sorting by the most common filter, usually date, lets the engine skip whole blocks using per-block min/max statistics (zone maps) and makes run-length encoding of the first sort key extremely effective. Secondary sort keys help less, because their runs are shorter. ClickHouse calls this the table's `ORDER BY`; Redshift calls it the sort key; Snowflake and BigQuery achieve similar pruning with clustering.

Writes are the hard part, because inserting one row into the middle of sorted, compressed columns would mean rewriting every column file. Column stores therefore borrow the LSM idea: new rows land in a row-oriented, in-memory or small-file buffer, and they are periodically merged into large sorted column files in the background. ClickHouse writes each insert as a new "part" and merges parts later, which is why it recommends batching inserts (thousands of rows each) instead of single-row inserts. Queries combine the buffer and the column files transparently. In interviews, say that column stores prefer bulk loads and that you would batch or stream into them rather than issue row-by-row inserts.

```python
blocks = [("2024-01-01", "2024-01-31"), ("2024-02-01", "2024-02-29"), ("2024-03-01", "2024-03-31")]
lo, hi = "2024-02-10", "2024-02-20"                       # WHERE day BETWEEN lo AND hi
scan = [i for i, (bmin, bmax) in enumerate(blocks) if bmax >= lo and bmin <= hi]
print(f"read blocks {scan}, skipped {len(blocks) - len(scan)}")
# Output:
# read blocks [1], skipped 2
```

Sorting a column store by the main filter enables block skipping and better compression, and writes go through an LSM-style buffer merged into sorted files.

![Sort order and writes in column stores](/content/14_Designing_Data_Intensive_Applications/04_Storage_and_Retrieval/diagrams/storage-and-retrieval-13-sort-order-and-writes-in-column-stores.png)

*Source: [`diagrams/storage-and-retrieval.drawio`](/content/14_Designing_Data_Intensive_Applications/04_Storage_and_Retrieval/diagrams/storage-and-retrieval.drawio), page 13.*

## Query execution: compilation and vectorization

Once data is read efficiently, CPU becomes the bottleneck. The classic Volcano model, where each operator calls `next()` on its child once per row, spends most of its time on function calls and branch mispredictions. There are two main fixes. Query compilation generates specialized machine code for each query, often through LLVM, fusing operators into tight loops; HyPer/Umbra, Spark's whole-stage code generation and Postgres's optional JIT for expressions do this.

Vectorized execution keeps an interpreter but processes a batch of values, typically 1,000–2,000 from one column, per operator call. The inner loops are simple, cache-friendly and can use SIMD instructions; DuckDB, ClickHouse, Velox and Snowflake use this approach, and it fits naturally with columnar compressed data. Both approaches end up far faster than row-at-a-time interpretation, and research shows they perform comparably overall, with different strengths. In an interview this is a depth topic. The practical point is that analytical engines are fast because of columnar layout, compression, block skipping and batch-at-a-time CPU-friendly execution together.

```python
import time
values = list(range(2_000_000))
t = time.perf_counter()
total = 0
for v in values:                       # row-at-a-time: interpreter overhead per value
    if v % 3 == 0: total += v
row_time = time.perf_counter() - t
t = time.perf_counter()
total2 = sum(v for v in values[::3])   # batch-style: one tight builtin loop
batch_time = time.perf_counter() - t
print(total == total2, "batch faster:", batch_time < row_time)
# Output:
# True batch faster: True
```

Analytical engines beat row-at-a-time interpretation either by compiling queries to tight machine code or by vectorizing over column batches.

![Query execution: compilation and vectorization](/content/14_Designing_Data_Intensive_Applications/04_Storage_and_Retrieval/diagrams/storage-and-retrieval-14-query-execution-compilation-and-vectorization.png)

*Source: [`diagrams/storage-and-retrieval.drawio`](/content/14_Designing_Data_Intensive_Applications/04_Storage_and_Retrieval/diagrams/storage-and-retrieval.drawio), page 14.*

## Materialized views and data cubes

A virtual view is a saved query that runs each time you read it. A materialized view stores the query's result, so reads are instant, but the stored copy must be refreshed when base data changes. Postgres's `REFRESH MATERIALIZED VIEW` recomputes the whole view, optionally `CONCURRENTLY` so readers are not blocked. Incremental maintenance, where only the change is applied, exists in Oracle, Snowflake's dynamic tables, ClickHouse's insert-triggered materialized views, BigQuery, and streaming systems such as Materialize.

A data cube, or OLAP cube, is a special materialized aggregate: it precomputes a measure such as `SUM(revenue)` grouped by every combination of several dimensions, so "revenue by store by month" is a lookup. SQL's `GROUP BY CUBE` and `ROLLUP` compute such combinations in one query. Cubes make known questions extremely fast but cannot answer questions about dimensions they did not include, and the number of combinations grows exponentially with dimensions. Modern columnar engines are fast enough that many teams query raw facts and keep only a few targeted rollups. In interviews, tie this back to [derived data](#14_Designing_Data_Intensive_Applications/01_Trade_Offs_in_Data_Systems_Architecture/concepts/systems-of-record-and-derived-data): a materialized view is a cache with a refresh policy.

```sql
-- postgres
CREATE TABLE sales(store text, month text, cents int);
INSERT INTO sales VALUES ('north','2024-01',100),('north','2024-02',150),('south','2024-01',70);
SELECT coalesce(store,'ALL'), coalesce(month,'ALL'), sum(cents)
FROM sales GROUP BY CUBE (store, month) ORDER BY 1, 2;
-- Output:
-- ALL|2024-01|170
-- ALL|2024-02|150
-- ALL|ALL|320
-- north|2024-01|100
-- north|2024-02|150
-- north|ALL|250
-- south|2024-01|70
-- south|ALL|70
```

Materialized views and cubes precompute query results for instant reads, at the cost of refresh work and of answering only the questions they anticipated.

![Materialized views and data cubes](/content/14_Designing_Data_Intensive_Applications/04_Storage_and_Retrieval/diagrams/storage-and-retrieval-15-materialized-views-and-data-cubes.png)

*Source: [`diagrams/storage-and-retrieval.drawio`](/content/14_Designing_Data_Intensive_Applications/04_Storage_and_Retrieval/diagrams/storage-and-retrieval.drawio), page 15.*

## Multidimensional indexes

A concatenated B-tree index on `(lat, lon)` cannot efficiently answer "everything inside this map rectangle", because it can range-scan latitude but must then check every longitude in that band. Multidimensional queries need different structures. R-trees group nearby objects into nested bounding rectangles; PostGIS uses GiST indexes that implement R-tree-like behavior. Space-filling curves (Z-order, Hilbert) map 2D points to a 1D key that preserves locality, so an ordinary B-tree or LSM can index them. Geohash, Uber's H3 hexagons and Google's S2 cells are practical versions used by Redis GEO, Elasticsearch and DynamoDB designs.

The same idea applies to any multi-attribute range query, not only geography: "products with price 20–40 and rating above 4", "weather readings by date and temperature", or a color search over RGB values. Tree structures (k-d trees, R-trees) and grid encodings each have trade-offs in update cost and query precision; cell-based approaches return candidates that must be filtered exactly afterwards. In interviews, recognize when a query is two-dimensional and name the index: "PostGIS GiST" or "geohash prefix plus neighbor cells". The system-design [geohash](#09_System_Design_Interview/20_Geospatial_and_Location_Based_Services/concepts/geohash) card goes further.

```python
def interleave(x, y, bits=8):            # Z-order (Morton) key: nearby points share prefixes
    z = 0
    for i in range(bits):
        z |= ((x >> i) & 1) << (2 * i) | ((y >> i) & 1) << (2 * i + 1)
    return z
pts = {"a": (10, 10), "b": (11, 10), "c": (200, 15)}
print({k: interleave(*v) for k, v in pts.items()})
# Output:
# {'a': 204, 'b': 205, 'c': 20714}
```

Multidimensional range queries need R-trees or space-filling-curve keys such as geohash, because a concatenated index ranges over only one dimension at a time.

![Multidimensional indexes](/content/14_Designing_Data_Intensive_Applications/04_Storage_and_Retrieval/diagrams/storage-and-retrieval-16-multidimensional-indexes.png)

*Source: [`diagrams/storage-and-retrieval.drawio`](/content/14_Designing_Data_Intensive_Applications/04_Storage_and_Retrieval/diagrams/storage-and-retrieval.drawio), page 16.*

## Full-text search

Full-text search finds documents containing words, not exact values. Its core is the inverted index: a map from each term to a postings list of the documents (and often positions) that contain it. Text is first analyzed: split into tokens, lowercased, stripped of punctuation, optionally stemmed ("running" → "run") and expanded with synonyms. A query for several terms intersects postings lists, and the results are ranked by relevance, typically with BM25, which rewards terms that are frequent in the document but rare in the corpus.

Apache Lucene, the library under Elasticsearch, OpenSearch and Solr, stores its inverted index in immutable segments that are merged in the background, the same idea as SSTables and compaction. Postings lists are sorted document IDs, which compress well with delta and bit-packing. Lucene also supports fuzzy search, such as matching "kubernets" within an edit distance of one using finite automata over the term dictionary. Postgres has built-in full-text search (`tsvector`, `tsquery`, GIN indexes), which is often enough before you add a search cluster. In interviews, explain the inverted index and analyzers, then say how the search index is kept in sync with the system of record, usually through [CDC](#14_Designing_Data_Intensive_Applications/12_Stream_Processing/concepts/change-data-capture).

```python
import re
from collections import defaultdict
docs = {1: "Replication keeps copies in sync", 2: "Sharding splits data", 3: "Copies and shards: replication with sharding"}
index = defaultdict(set)
for doc_id, text in docs.items():
    for term in re.findall(r"[a-z]+", text.lower()):
        index[term].add(doc_id)
print(sorted(index["replication"] & index["sharding"]), sorted(index["copies"]))
# Output:
# [3] [1, 3]
```

Full-text search rests on an inverted index of analyzed terms with ranked, compressed postings lists, kept in sync with the source of truth.

![Full-text search](/content/14_Designing_Data_Intensive_Applications/04_Storage_and_Retrieval/diagrams/storage-and-retrieval-17-full-text-search.png)

*Source: [`diagrams/storage-and-retrieval.drawio`](/content/14_Designing_Data_Intensive_Applications/04_Storage_and_Retrieval/diagrams/storage-and-retrieval.drawio), page 17.*

## Vector embeddings and similarity search

An embedding model turns text, images or other items into a vector of a few hundred to a few thousand numbers, placed so that semantically similar items are close together. Semantic search then becomes "find the vectors nearest to the query vector" by cosine similarity or dot product. This powers retrieval-augmented generation (RAG), recommendations and image search, and it finds matches with no words in common ("car" matching "automobile").

Exact nearest-neighbor search compares the query with every vector, which is too slow for millions of items. Approximate nearest neighbor (ANN) indexes trade a little recall for big speed-ups. IVF (inverted file) clusters vectors with k-means and searches only the nearest clusters. HNSW builds a layered proximity graph and walks it greedily from coarse to fine layers, giving high recall with low latency but large memory use. Product quantization compresses vectors to save RAM. Implementations include pgvector in Postgres (IVFFlat and HNSW), FAISS, Elasticsearch/OpenSearch k-NN, and dedicated stores such as Milvus, Qdrant and Pinecone. In interviews, mention recall versus latency tuning (HNSW's `ef_search`), filtering combined with vector search, and hybrid ranking that mixes BM25 with vector scores.

```python
import math
docs = {"replicas": [0.9, 0.1, 0.0], "shards": [0.2, 0.9, 0.1], "backups": [0.8, 0.0, 0.3]}
def cos(a, b):
    return sum(x * y for x, y in zip(a, b)) / (math.dist(a, [0] * 3) * math.dist(b, [0] * 3))
query = [1.0, 0.0, 0.1]                                       # "keep copies of data"
print(sorted(docs, key=lambda d: -cos(query, docs[d]))[:2])
# Output:
# ['replicas', 'backups']
```

Vector search finds semantically similar items by nearest-neighbor distance between embeddings, using approximate indexes such as HNSW or IVF to trade recall for speed.

![Vector embeddings and similarity search](/content/14_Designing_Data_Intensive_Applications/04_Storage_and_Retrieval/diagrams/storage-and-retrieval-18-vector-embeddings-and-similarity-search.png)

*Source: [`diagrams/storage-and-retrieval.drawio`](/content/14_Designing_Data_Intensive_Applications/04_Storage_and_Retrieval/diagrams/storage-and-retrieval.drawio), page 18.*

## Summary: choosing a storage engine

Storage engines fall into two broad families. Engines optimized for OLTP serve many small keyed reads and writes and use either log-structured designs (LSM-trees: memtable, SSTables, Bloom filters, compaction) or update-in-place B-trees with a write-ahead log. LSM-trees favor write throughput and compression; B-trees favor predictable reads. Indexes add lookup paths at a write cost: secondary, multicolumn, covering, multidimensional, full-text and vector indexes each serve a particular query shape.

Engines optimized for analytics scan huge datasets. They store columns separately, compress them heavily, sort them for block skipping, buffer writes LSM-style, and execute queries with vectorization or compilation, often on cloud object storage with elastic compute. Materialized views and cubes precompute frequent answers. In interviews, work from the query: point lookup or range scan, write rate, columns touched, rows scanned. Then choose the engine and index family and state the amplification you are accepting.

```text
query shape                         structure
point lookup / short range, OLTP    B-tree (Postgres, InnoDB) or LSM (RocksDB, Cassandra)
write-heavy, append mostly          LSM-tree with suitable compaction
scan + aggregate few columns        column store (Parquet, ClickHouse, Snowflake)
geo / multi-attribute ranges        R-tree / GiST, geohash, S2
words in text                       inverted index (Lucene, Postgres GIN)
"similar to this"                   ANN vector index (HNSW, IVF)
```

Pick the storage structure from the query shape and write rate, then state which amplification (write, read or space) you accept for it.

![Summary: choosing a storage engine](/content/14_Designing_Data_Intensive_Applications/04_Storage_and_Retrieval/diagrams/storage-and-retrieval-19-summary-choosing-a-storage-engine.png)

*Source: [`diagrams/storage-and-retrieval.drawio`](/content/14_Designing_Data_Intensive_Applications/04_Storage_and_Retrieval/diagrams/storage-and-retrieval.drawio), page 19.*
