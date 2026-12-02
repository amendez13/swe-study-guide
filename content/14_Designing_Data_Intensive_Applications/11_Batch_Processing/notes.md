# Batch Processing

Processing bounded, immutable input into fresh output, from Unix pipelines on one machine to Spark over object storage. Rerunnable jobs, cheap shuffles and atomic publishing are the themes.

## Key points

- **Unix philosophy** — small tools, uniform interface, composable; immutable input means jobs can be rerun.
- **Pipeline versus program** — pipelines for exploration, programs for growing logic; one machine goes far.
- **Hash versus sort** — hash tables when keys fit in RAM; external sort scales to any size.
- **Distributed filesystems** — HDFS blocks, replication, NameNode metadata, data locality.
- **Object stores** — S3-style storage separate from compute; big files; table formats for metadata.
- **Orchestration** — resource schedulers, DAG workflows, retries of deterministic tasks.
- **MapReduce** — map, shuffle, reduce; replicated intermediate output; mostly historical.
- **Dataflow engines** — whole-pipeline operator graphs, in-memory intermediates, lineage recovery.
- **Shuffle** — deterministic repartition by key; the costliest step; watch skew.
- **Joins** — sort-merge, broadcast hash, bucketed; skew handling.
- **SQL and DataFrames** — declarative operations let the optimizer work; UDFs are opaque.
- **Use cases** — ETL/ELT with idempotent partitions, analytics, ML features and training, serving derived data.
- **Serving** — build offline, validate, swap atomically, keep the old version.

## Example

A miniature MapReduce over three "files":

```python
from collections import defaultdict
files = [["eu 503", "us 200"], ["eu 500", "ap 502"], ["us 504", "eu 200"]]
partitions = defaultdict(list)
for f in files:                                    # map + partition
    for line in f:
        region, status = line.split()
        if status.startswith("5"): partitions[hash(region) % 2].append((region, 1))
result = {}
for p in partitions.values():                      # reduce per partition
    for region, n in p: result[region] = result.get(region, 0) + n
print(sorted(result.items()))
# Output:
# [('ap', 1), ('eu', 2), ('us', 1)]
```

## Prerequisites

- [Topic 4](#14_Designing_Data_Intensive_Applications/04_Storage_and_Retrieval): sorted files, column storage.
- [Topic 3](#14_Designing_Data_Intensive_Applications/03_Data_Models_and_Query_Languages): star schemas, DataFrames.
- Helpful: [batch processing](#09_System_Design_Interview/13_Storage_and_Data_Processing_at_Scale/concepts/batch-processing) and [data lake](#09_System_Design_Interview/13_Storage_and_Data_Processing_at_Scale/concepts/data-lake) in the system-design course.
