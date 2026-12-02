# Storage and Retrieval

How databases lay data out on disk and find it again. OLTP engines are either log-structured (LSM-trees) or update-in-place (B-trees). Analytics engines store columns, compress and sort them, and execute in batches. Specialized indexes serve geographic, text and similarity queries.

## Key points

- **Log plus hash index** — appends and point reads are fast; keys must fit in RAM; no range queries.
- **SSTables and LSM-trees** — memtable, WAL, sorted immutable files, merges that keep the newest value.
- **Bloom filters** — "definitely not" or "probably"; about 10 bits per key for 1% false positives.
- **Compaction** — size-tiered (writes), leveled (reads and space), time-window (expiring time series).
- **B-trees** — fixed pages, high branching factor, shallow depth, in-place updates.
- **Reliability** — WAL plus fsync; torn-page protection; B+ tree and copy-on-write variants.
- **B-tree versus LSM** — predictable reads versus write throughput; amplification and compaction debt.
- **Secondary and multicolumn indexes** — leading-prefix rule; equality columns first, range column last.
- **Clustered, heap, covering** — where the row lives; index-only scans.
- **In-memory** — speed from skipping disk encoding; durability through logs, snapshots and replicas.
- **Cloud warehouses** — columnar files in object storage, elastic compute, open table formats.
- **Column storage** — read only the needed columns; dictionary, RLE and bitmap compression.
- **Sort order and writes** — zone-map skipping; LSM-style buffers; batch inserts.
- **Execution** — vectorization and query compilation.
- **Materialized views and cubes** — precomputed answers with refresh cost.
- **Multidimensional, full-text, vector** — R-trees and geohash, inverted indexes, ANN (HNSW, IVF).

## Example

A tiny LSM: writes go to a memtable, flush to sorted runs, and reads check newest first.

```python
memtable, runs, LIMIT = {}, [], 2
def put(k, v):
    memtable[k] = v
    if len(memtable) >= LIMIT:
        runs.insert(0, sorted(memtable.items())); memtable.clear()
def get(k):
    if k in memtable: return memtable[k]
    for run in runs:
        for key, val in run:
            if key == k: return val
for k, v in [("a", 1), ("b", 2), ("a", 3), ("c", 4), ("d", 5)]:
    put(k, v)
print(get("a"), get("d"), len(runs))
# Output:
# 3 5 2
```

## Prerequisites

- [Topic 3](#14_Designing_Data_Intensive_Applications/03_Data_Models_and_Query_Languages): data models and SQL.
- Big-O notation; hash maps and sorted arrays.
- Helpful: [indexing](#09_System_Design_Interview/06_Databases_Relational/concepts/indexing) and [row or column](#09_System_Design_Interview/14_Encoding_Serialization_and_Schema_Evolution/concepts/row-or-column) in the system-design course.
