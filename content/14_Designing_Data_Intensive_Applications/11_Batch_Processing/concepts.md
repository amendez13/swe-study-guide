# Batch Processing

## Batch processing and the Unix philosophy

Systems handle work in three styles. Online services answer each request as it arrives and are judged by response time. Batch jobs take a large, bounded input, run for minutes to hours, write an output, and are judged by throughput; nobody waits on them interactively, so they usually run on a schedule. Stream processors, covered in [topic 12](#14_Designing_Data_Intensive_Applications/12_Stream_Processing), sit in between, processing unbounded input shortly after it arrives.

A key property of batch jobs is that inputs are treated as immutable and outputs are written fresh. If a job has a bug, you fix the code and rerun it, and the old output is replaced: human fault tolerance comes almost for free. Unix tools embody the design principles that distributed batch systems later copied. Each program does one thing well; programs communicate through a uniform interface, a stream of lines of text; output of one becomes input of another through pipes; and programs do not care where their input comes from or where output goes, which keeps them composable. In interviews, "immutable input, deterministic job, rerunnable output" is the core idea to state about any batch design.

```sh
# Five single-purpose tools composed with pipes: which error codes are most frequent?
printf 'ok\nE42\nok\nE17\nE42\nE42\n' | grep '^E' | sort | uniq -c | sort -rn | head -2
# prints (count padding differs between GNU and BSD uniq):
#   3 E42
#   1 E17
```

Batch jobs read immutable input and write fresh output, so they can be rerun after a bug, following the Unix idea of small composable programs.

![Batch processing and the Unix philosophy](/content/14_Designing_Data_Intensive_Applications/11_Batch_Processing/diagrams/batch-1-batch-processing-and-the-unix-philosophy.png)

*Source: [`diagrams/batch.drawio`](/content/14_Designing_Data_Intensive_Applications/11_Batch_Processing/diagrams/batch.drawio), page 1.*

## Log analysis: a pipeline versus a custom program

Suppose a payment gateway writes one JSON line per request with fields such as `ts`, `merchant` and `status`, and you want the five merchants with the most failed requests yesterday. A Unix pipeline can do it in one line: extract the fields with `jq`, keep failures with `grep`, count with `sort | uniq -c`, rank with `sort -rn | head`. It runs over gigabytes in seconds to minutes, and you can build it up interactively, one stage at a time, inspecting the intermediate output.

The same job as a short Python program reads the file line by line and keeps a dictionary of counts. That is easy to read and extend: parse timestamps properly, filter by date, handle malformed lines, add a second metric. The difference is in how they work internally: the Python version keeps a hash table in memory, while the pipeline sorts. For small and medium data both are fine. Pipelines are excellent for exploration; a program is better once the logic grows or must be tested and scheduled. In interviews, the point is that a single machine with good tools handles surprisingly large inputs, and that you should start there before reaching for a cluster.

```python
import collections, io, json
log = io.StringIO('\n'.join(json.dumps(r) for r in [
    {"merchant": "m7", "status": "failed"}, {"merchant": "m2", "status": "ok"},
    {"merchant": "m7", "status": "failed"}, {"merchant": "m9", "status": "failed"},
    {"merchant": "m2", "status": "failed"}, {"merchant": "m7", "status": "ok"}]))
failures = collections.Counter()
for line in log:
    rec = json.loads(line)
    if rec["status"] == "failed": failures[rec["merchant"]] += 1
print(failures.most_common(2))
# Output:
# [('m7', 2), ('m9', 1)]
```

A Unix pipeline and a short program can both analyze large logs on one machine; pipelines suit exploration, programs suit logic that grows and must be maintained.

![Log analysis: a pipeline versus a custom program](/content/14_Designing_Data_Intensive_Applications/11_Batch_Processing/diagrams/batch-2-log-analysis-a-pipeline-versus-a-custom-program.png)

*Source: [`diagrams/batch.drawio`](/content/14_Designing_Data_Intensive_Applications/11_Batch_Processing/diagrams/batch.drawio), page 2.*

## Sorting versus in-memory aggregation

When you aggregate by key (count failures per merchant, sum bytes per customer), there are two strategies. In-memory aggregation keeps a hash table from key to running total. It is fast when the number of distinct keys fits in RAM: a million merchants at about 100 bytes per entry is 100 MB, easily fine. If the distinct keys do not fit, say billions of distinct session IDs, the hash table spills or crashes.

Sorting works for any size. GNU `sort` automatically spills sorted runs to disk and merges them (an external merge sort), uses several CPU cores (`--parallel`), and reads and writes disk sequentially, which is efficient. Once records are sorted by key, all records for one key are adjacent, and a single streaming pass can aggregate them in constant memory. This is the same idea as SSTables and LSM compaction in [storage engines](#14_Designing_Data_Intensive_Applications/04_Storage_and_Retrieval/concepts/sstables-sorted-files-from-a-memtable), and it is the core of MapReduce's shuffle. Modern engines such as Spark and DuckDB choose between hash aggregation and sort-based aggregation automatically and spill to disk when memory runs out. In interviews, mention the working-set question: "how many distinct keys?" decides the strategy.

```python
import heapq, itertools
runs = [sorted(["m7", "m2", "m7"]), sorted(["m9", "m7", "m2"])]   # sorted runs spilled to "disk"
merged = heapq.merge(*runs)                                        # streaming k-way merge
print([(k, sum(1 for _ in g)) for k, g in itertools.groupby(merged)])   # constant memory per key
# Output:
# [('m2', 2), ('m7', 3), ('m9', 1)]
```

Hash aggregation is fastest when distinct keys fit in memory, while sorting with spills to disk scales to any size and makes each key's records adjacent.

![Sorting versus in-memory aggregation](/content/14_Designing_Data_Intensive_Applications/11_Batch_Processing/diagrams/batch-3-sorting-versus-in-memory-aggregation.png)

*Source: [`diagrams/batch.drawio`](/content/14_Designing_Data_Intensive_Applications/11_Batch_Processing/diagrams/batch.drawio), page 3.*

## Distributed filesystems

When input outgrows one machine, batch processing moves to a cluster, and the cluster needs storage that every machine can read. A distributed filesystem presents one namespace of files spread across many machines. HDFS, the Hadoop Distributed File System, modeled on Google's GFS, is the classic example. A NameNode keeps the metadata, which files exist and which blocks they consist of, while DataNodes on each machine store the blocks, typically 128 MB each, replicated three times across racks (or erasure coded since Hadoop 3).

The design suits batch jobs: files are written once and read many times in large sequential scans, with no in-place updates. A key optimization is data locality, which means running the computation on the machine that already holds the block, so the data does not cross the network. That mattered greatly in 2006, when networks were slow relative to disks. HDFS's weaknesses are the NameNode, which must hold all metadata in memory and became a scaling and availability bottleneck (later mitigated with HA pairs and federation), and the coupling of storage and compute on the same machines. Other distributed filesystems include Ceph, GlusterFS and Lustre in HPC. In interviews, HDFS is the historical context; most new systems use [object stores](#14_Designing_Data_Intensive_Applications/11_Batch_Processing/concepts/object-stores).

```python
import math
file_gb, block_mb, replication = 10, 128, 3
blocks = math.ceil(file_gb * 1024 / block_mb)
print(f"{blocks} blocks, {blocks * replication} block replicas, "
      f"{file_gb * replication} GB raw storage")
# Output:
# 80 blocks, 240 block replicas, 30 GB raw storage
```

A distributed filesystem such as HDFS stores large write-once files as replicated blocks across machines, with a metadata server and computation moved to the data.

![Distributed filesystems](/content/14_Designing_Data_Intensive_Applications/11_Batch_Processing/diagrams/batch-4-distributed-filesystems.png)

*Source: [`diagrams/batch.drawio`](/content/14_Designing_Data_Intensive_Applications/11_Batch_Processing/diagrams/batch.drawio), page 4.*

## Object stores

Object stores such as Amazon S3, Google Cloud Storage, Azure Blob Storage, and self-hosted MinIO or Ceph RGW have largely replaced HDFS for batch data. They store immutable objects (blobs up to 5 TB in S3) under keys in a flat namespace, accessed over HTTP. There are no in-place partial updates and no real directories: a "folder" is a key prefix, and renaming a prefix means copying every object. Since December 2020, S3 provides strong read-after-write consistency for PUTs and LISTs.

The big change is that storage is separate from compute: batch jobs on any cluster, or on serverless engines, read from the same durable, cheap storage, and you scale or shut down compute freely. Data locality no longer applies, so engines rely on fast networks and read large chunks in parallel. Object store characteristics shape job design: each request has tens of milliseconds of latency, so prefer files of hundreds of megabytes over millions of tiny ones; listing large prefixes is slow, which is one reason table formats such as Iceberg and Delta Lake keep their own metadata of which files belong to a table; and the lack of atomic rename means job output is committed by writing new files and atomically swapping metadata. In interviews, mention the small-files problem and table formats.

```python
small, large = 1_000_000, 1_000               # same 1 TB as 1 MB files or 1 GB files
req_ms, mb_per_s = 30, 100                    # per-request latency, per-connection throughput
for n, size_mb in ((small, 1), (large, 1024)):
    seconds = n * (req_ms / 1000 + size_mb / mb_per_s)
    print(f"{n:>9} files: {seconds / 3600:.1f} connection-hours to read")
# Output:
#   1000000 files: 11.1 connection-hours to read
#      1000 files: 2.9 connection-hours to read
```

Object stores provide cheap, durable, shared storage separate from compute, but per-request latency and missing renames favor large files and table-format metadata.

![Object stores](/content/14_Designing_Data_Intensive_Applications/11_Batch_Processing/diagrams/batch-5-object-stores.png)

*Source: [`diagrams/batch.drawio`](/content/14_Designing_Data_Intensive_Applications/11_Batch_Processing/diagrams/batch.drawio), page 5.*

## Distributed job orchestration

Running batch jobs on a cluster needs an orchestrator that decides where each task runs and keeps the pipeline going. Resource allocation is the first part: a scheduler such as Hadoop YARN, Kubernetes (with Spark on K8s or batch schedulers like Volcano and Kueue), or a cloud service assigns CPU, memory and GPUs to tasks, enforces queues and quotas between teams, and can preempt low-priority work. Multitenant clusters raise fairness questions, and dominant resource fairness is a common policy.

The second part is scheduling workflows. Real pipelines are graphs of jobs where one job's output is another's input: extract, then clean, then join, then aggregate, then export. Workflow schedulers such as Apache Airflow, Dagster, Prefect, Luigi and Argo Workflows run DAGs on a schedule or trigger, track dependencies, retry failed steps and backfill past dates. The third part is handling faults. Individual tasks fail often at scale because of hardware failures, preemption to make room for higher-priority work, or spot instances being reclaimed. Engines retry failed tasks on other machines, which is only safe because tasks are deterministic and write output that is discarded on failure. In interviews, describe a pipeline as a DAG of idempotent, rerunnable steps, each writing a complete output partition, such as one per date.

```python
from graphlib import TopologicalSorter
dag = {"clean": {"extract"}, "join": {"clean", "load_dim"}, "aggregate": {"join"}, "export": {"aggregate"}}
order = list(TopologicalSorter(dag).static_order())
print(order)
# Output:
# ['extract', 'load_dim', 'clean', 'join', 'aggregate', 'export']
```

Orchestration allocates cluster resources, runs DAGs of dependent jobs on schedules, and handles frequent task failures by retrying deterministic, idempotent tasks.

![Distributed job orchestration](/content/14_Designing_Data_Intensive_Applications/11_Batch_Processing/diagrams/batch-6-distributed-job-orchestration.png)

*Source: [`diagrams/batch.drawio`](/content/14_Designing_Data_Intensive_Applications/11_Batch_Processing/diagrams/batch.drawio), page 6.*

## MapReduce

MapReduce, published by Google in 2004 and popularized by Hadoop, was the first widely used model for distributed batch processing. A job has two user functions. The mapper is called once per input record and emits any number of key-value pairs. The framework then sorts and groups all pairs by key across the cluster, and the reducer is called once per key with an iterator over all its values, producing output records. Mappers run where the input blocks are; reducers each own a partition of the key space. Complex pipelines chain many MapReduce jobs, each writing its full output to HDFS for the next.

The model's strengths were simplicity, tolerance of task failures (rerun just the failed task) and scale to thousands of machines. Its weaknesses led to its replacement. Every job materializes intermediate output to replicated disk, which is slow; every stage must be expressed as map then reduce, which is awkward for multi-step logic; and a job cannot start until the previous job has fully finished. Google moved away from it internally around 2014 in favor of Flume and Dataflow. Today you rarely write raw MapReduce, but the model's ideas of partitioning, sort-based grouping, deterministic tasks and rerunnable output are inside every engine. In interviews, describe map, shuffle and reduce, then say which modern engine you would use instead.

```python
from collections import defaultdict
records = ["eu,ok", "us,failed", "eu,failed", "eu,failed"]
def mapper(line):
    region, status = line.split(",")
    if status == "failed": yield region, 1
def reducer(key, values): return key, sum(values)
groups = defaultdict(list)
for r in records:
    for k, v in mapper(r): groups[k].append(v)          # shuffle: group by key
print(sorted(reducer(k, vs) for k, vs in groups.items()))
# Output:
# [('eu', 2), ('us', 1)]
```

MapReduce runs a mapper per record, groups the emitted pairs by key across the cluster, and runs a reducer per key, which scales well but materializes every stage to disk.

![MapReduce](/content/14_Designing_Data_Intensive_Applications/11_Batch_Processing/diagrams/batch-7-mapreduce.png)

*Source: [`diagrams/batch.drawio`](/content/14_Designing_Data_Intensive_Applications/11_Batch_Processing/diagrams/batch.drawio), page 7.*

## Dataflow engines

Dataflow engines such as Apache Spark, Apache Flink (in batch mode), Apache Tez, Google Cloud Dataflow (Apache Beam) and modern query engines like Trino and DuckDB treat a whole pipeline as one job: a directed acyclic graph of operators such as map, filter, join, group and sort. Operators are not limited to map and reduce, and data flows between them in memory or over the network without being written to replicated storage after every step. Sorting happens only where an operator actually needs it.

This gives large speedups. Intermediate state does not need triple replication; operators start as soon as their input is ready, which is called pipelining; JVM or worker processes are reused instead of restarted per task; and the optimizer can reorder and fuse operators or choose join strategies. Fault tolerance changes accordingly. Spark records the lineage of each dataset partition (the RDD idea) and recomputes lost partitions from their inputs, which requires deterministic operators. It may checkpoint expensive or long chains to durable storage so recomputation stays bounded. Flink in batch mode uses similar recovery by region. In interviews, Spark is the default answer for large batch transformations, with the point that it keeps intermediates in memory and recovers by lineage.

```python
lineage = {"raw": None, "parsed": ("raw", "parse"), "failed": ("parsed", "filter"), "by_region": ("failed", "count")}
def recompute(dataset):                               # rebuild a lost partition from its inputs
    parent = lineage[dataset]
    return [dataset] if parent is None else recompute(parent[0]) + [dataset]
print(" -> ".join(recompute("by_region")))
# Output:
# raw -> parsed -> failed -> by_region
```

Dataflow engines run a whole pipeline as an optimized operator graph that streams intermediate data between stages and recovers lost partitions by recomputing them from lineage.

![Dataflow engines](/content/14_Designing_Data_Intensive_Applications/11_Batch_Processing/diagrams/batch-8-dataflow-engines.png)

*Source: [`diagrams/batch.drawio`](/content/14_Designing_Data_Intensive_Applications/11_Batch_Processing/diagrams/batch.drawio), page 8.*

## Shuffling data

The shuffle is how distributed batch engines bring together all records with the same key. Every upstream task partitions its output by a hash of the key into one bucket per downstream task, sorts or buffers each bucket, and writes it locally or to a shuffle service. Each downstream task then fetches its bucket from every upstream task. In MapReduce and Spark, a task's output is usually written to local disk, so a crashed downstream task can refetch it without rerunning upstream tasks. Spark's external shuffle service and newer remote shuffle services keep this data available even when executors are removed.

Despite the name, a shuffle is not random: it is a deterministic redistribution so that equal keys meet in the same place, often sorted within each partition. It is usually the most expensive part of a job, because every record crosses the network, gets written and read again, and the all-to-all transfer stresses the network. So engines avoid shuffles where they can: partial pre-aggregation on the map side (a combiner), broadcasting small tables instead of shuffling large ones, and reusing an existing partitioning. Skew is the other risk: one hot key sends a huge share of the data to one task, which becomes the straggler that every job waits for. In interviews, look for the shuffle in a plan (`Exchange` in Spark) and explain how you would shrink it.

```python
from collections import Counter
import zlib
keys = ["m7"] * 90 + [f"m{i}" for i in range(10)]          # one hot merchant
reducers = 4
load = Counter(zlib.crc32(k.encode()) % reducers for k in keys)
print(sorted(load.values(), reverse=True), "<- one reducer does most of the work")
# Output:
# [92, 3, 3, 2] <- one reducer does most of the work
```

A shuffle deterministically repartitions records by key across the cluster, and it is usually the costliest step, so combiners, broadcasts and skew handling aim to shrink it.

![Shuffling data](/content/14_Designing_Data_Intensive_Applications/11_Batch_Processing/diagrams/batch-9-shuffling-data.png)

*Source: [`diagrams/batch.drawio`](/content/14_Designing_Data_Intensive_Applications/11_Batch_Processing/diagrams/batch.drawio), page 9.*

## Joins and grouping

Batch joins combine large datasets, for example enriching ten billion click events with user attributes. Unlike OLTP joins that probe an index per row, batch joins scan both inputs fully. A sort-merge join shuffles both datasets by the join key so that matching records arrive at the same task, sorted; the task then merges the two sorted streams. A secondary sort can make, say, the user's profile record arrive before that user's events, so the task needs to hold only one profile in memory at a time. Grouping (`GROUP BY`) works the same way: shuffle by key, then aggregate each group.

When one side is small, such as a few hundred megabytes of dimension data, a broadcast hash join sends a full copy of it to every task, which builds a hash table and streams the large side past it, with no shuffle of the large side at all. When both sides are already partitioned the same way, by the same key and number of partitions, a partitioned (bucketed) join joins partition by partition without any shuffle. Skewed keys need special handling: Spark's adaptive query execution splits oversized partitions, and older systems such as Pig's skewed join replicate the hot key's small side to several tasks. In interviews, pick the join strategy from the sizes and say why.

```python
users = {"u1": "DE", "u2": "FR"}                      # small side: broadcast to every task
clicks = [("u1", "/a"), ("u2", "/b"), ("u1", "/c"), ("u3", "/d")]
enriched = [(u, page, users.get(u, "unknown")) for u, page in clicks]   # hash probe, no shuffle
print(enriched)
# Output:
# [('u1', '/a', 'DE'), ('u2', '/b', 'FR'), ('u1', '/c', 'DE'), ('u3', '/d', 'unknown')]
```

Batch engines join by shuffling both sides by key (sort-merge), broadcasting a small side (hash join) or reusing matching partitioning, with extra handling for skewed keys.

![Joins and grouping](/content/14_Designing_Data_Intensive_Applications/11_Batch_Processing/diagrams/batch-10-joins-and-grouping.png)

*Source: [`diagrams/batch.drawio`](/content/14_Designing_Data_Intensive_Applications/11_Batch_Processing/diagrams/batch.drawio), page 10.*

## Query languages and DataFrames

Few people write raw map and reduce functions anymore. Declarative query languages took over: Hive brought SQL to Hadoop, and today Spark SQL, Trino, Flink SQL, BigQuery and DuckDB run SQL over files in object storage. Because the query states what is wanted rather than how, the optimizer can choose join algorithms, push filters down into the file reader so Parquet row groups are skipped, prune columns, and reorder operations, often beating hand-written code.

DataFrame APIs (Spark DataFrames, pandas, Polars, Dask, Ray Datasets) offer the same power as method chains in Python, Scala or R: `filter`, `groupBy`, `join` and `agg`. In Spark and Polars' lazy mode these calls build a logical plan that goes through the same optimizer as SQL, so a DataFrame pipeline and the equivalent SQL usually run identically. The DataFrame style suits data scientists who want to mix relational operations with arbitrary code such as feature engineering or model scoring. Arbitrary Python user-defined functions are a performance trap: they are opaque to the optimizer and need serialization between the JVM and Python, which Arrow-based vectorized UDFs reduce. In interviews, prefer declarative operations so the engine can optimize, and use UDFs sparingly.

```python
import sqlite3
db = sqlite3.connect(":memory:")
db.execute("create table clicks(user text, country text, ms int)")
db.executemany("insert into clicks values (?, ?, ?)", [("u1", "DE", 120), ("u2", "FR", 300), ("u3", "DE", 80)])
sql = db.execute("select country, avg(ms) from clicks group by country order by country").fetchall()
rows = db.execute("select user, country, ms from clicks").fetchall()       # DataFrame-style in plain Python
by = {}
for _, c, ms in rows: by.setdefault(c, []).append(ms)
print(sql, sorted((c, sum(v) / len(v)) for c, v in by.items()) == sql)
# Output:
# [('DE', 100.0), ('FR', 300.0)] True
```

Declarative SQL and DataFrame APIs replaced hand-written MapReduce, letting an optimizer prune, push down and choose join strategies, while opaque UDFs limit what it can do.

![Query languages and DataFrames](/content/14_Designing_Data_Intensive_Applications/11_Batch_Processing/diagrams/batch-11-query-languages-and-dataframes.png)

*Source: [`diagrams/batch.drawio`](/content/14_Designing_Data_Intensive_Applications/11_Batch_Processing/diagrams/batch.drawio), page 11.*

## ETL and analytics

Extract-transform-load (ETL) is the most common batch workload: pull data from operational databases, SaaS APIs and logs; clean, deduplicate and reshape it; and load it into a warehouse or lakehouse for analysis. In the cloud era this often became ELT, which loads raw data first and transforms it inside the warehouse with SQL, with dbt as the standard tool for managing those SQL transformations as versioned, tested models. Batch ETL usually processes one partition at a time (yesterday's data) and overwrites it atomically, so reruns are safe.

Analytics workloads run on the results: scheduled reports, dashboards, ad hoc analyst queries and data quality checks. They need the data modeled for analysis, such as [star schemas](#14_Designing_Data_Intensive_Applications/03_Data_Models_and_Query_Languages/concepts/star-and-snowflake-schemas-for-analytics), and they benefit from columnar formats and partitioning by date. Good batch pipelines include data quality tests such as row counts, uniqueness, non-null keys and referential integrity (dbt tests, Great Expectations), and lineage, so you know which reports a broken source affects. In interviews, describe ETL as idempotent, partition-at-a-time and tested, and mention late-arriving data, which requires reprocessing past partitions.

```python
import sqlite3
wh = sqlite3.connect(":memory:")
wh.execute("create table daily_revenue(day text, merchant text, cents int, primary key (day, merchant))")
def load_partition(day, rows):                       # idempotent: replace the whole partition
    with wh:
        wh.execute("delete from daily_revenue where day = ?", (day,))
        wh.executemany("insert into daily_revenue values (?, ?, ?)", [(day, m, c) for m, c in rows])
load_partition("2024-05-01", [("m7", 900), ("m2", 300)])
load_partition("2024-05-01", [("m7", 950), ("m2", 300)])       # rerun after a late correction
print(wh.execute("select * from daily_revenue order by merchant").fetchall())
# Output:
# [('2024-05-01', 'm2', 300), ('2024-05-01', 'm7', 950)]
```

ETL pipelines extract, clean and load data partition by partition with idempotent overwrites and quality tests, feeding analytics models in the warehouse.

![ETL and analytics](/content/14_Designing_Data_Intensive_Applications/11_Batch_Processing/diagrams/batch-12-etl-and-analytics.png)

*Source: [`diagrams/batch.drawio`](/content/14_Designing_Data_Intensive_Applications/11_Batch_Processing/diagrams/batch.drawio), page 12.*

## Machine learning pipelines

Machine learning relies heavily on batch processing. Feature engineering turns raw events into model inputs, for example a user's purchase count over 30 days, computed over the whole history with Spark, SQL or DataFrame code. Training data is assembled by joining features with labels as of the right time, called point-in-time correctness, so the model never trains on information from the future. Training itself is a batch job on GPU clusters, and batch inference scores millions of records at once, for example nightly churn scores for every customer.

Specialized tools build on these ideas. Feature stores (Feast, Tecton, Databricks Feature Store) compute features once and serve them both offline for training and online for low-latency inference, to avoid training/serving skew where the two code paths compute a feature differently. Large-scale embedding generation for [vector search](#14_Designing_Data_Intensive_Applications/04_Storage_and_Retrieval/concepts/vector-embeddings-and-similarity-search) and training-data preparation for language models are batch pipelines over terabytes of text, often run with Ray or Spark. In interviews, mention point-in-time joins and training/serving skew, because both are subtle and common bugs.

```python
from bisect import bisect_right
feature_history = {"u1": [("2024-01-01", 2), ("2024-03-01", 7)]}   # (as_of, purchases_30d)
labels = [("u1", "2024-02-15", "churned")]
def as_of(user, day):                         # point-in-time lookup: latest value not after 'day'
    hist = feature_history[user]
    i = bisect_right([d for d, _ in hist], day) - 1
    return hist[i][1] if i >= 0 else None
print([(u, as_of(u, d), y) for u, d, y in labels])
# Output:
# [('u1', 2, 'churned')]
```

ML pipelines use batch jobs for features, point-in-time-correct training sets, training and bulk inference, with feature stores to keep training and serving consistent.

![Machine learning pipelines](/content/14_Designing_Data_Intensive_Applications/11_Batch_Processing/diagrams/batch-13-machine-learning-pipelines.png)

*Source: [`diagrams/batch.drawio`](/content/14_Designing_Data_Intensive_Applications/11_Batch_Processing/diagrams/batch.drawio), page 13.*

## Serving derived data

Batch outputs are derived data, and they usually need to be served somewhere: a search index, a recommendation table keyed by user, a cache, or a key-value store queried by the online application. Writing to the production database one row at a time from inside the batch job is a bad idea. It is slow (a network round trip per record), it can overwhelm the database that serves users, and a failed and retried job may leave partial results behind.

The better pattern is to build the complete output as files, or as a new index, inside the batch system, then load it in bulk and switch over atomically. Examples are building a new Elasticsearch index and flipping an alias, bulk-loading SSTables into Cassandra (`sstableloader`), writing a new version of a key-value file that read-only servers memory-map (as LinkedIn's Voldemort did), or loading a new table and renaming it. Old versions remain until the switch, so you can roll back by switching back. Alternatively, publish the output to Kafka and let the serving system consume it at its own pace. In interviews, "build offline, swap atomically, keep the previous version for rollback" is the expected pattern.

```python
import sqlite3
db = sqlite3.connect(":memory:")
db.execute("create table recs_v1(user text, item text)"); db.execute("insert into recs_v1 values ('u1', 'kettle')")
db.execute("create view recs as select * from recs_v1")
db.execute("create table recs_v2(user text, item text)")                    # built offline by the batch job
db.executemany("insert into recs_v2 values (?, ?)", [("u1", "lamp"), ("u2", "mug")])
with db:                                                                      # atomic switch, v1 kept for rollback
    db.execute("drop view recs"); db.execute("create view recs as select * from recs_v2")
print(db.execute("select * from recs order by user").fetchall())
# Output:
# [('u1', 'lamp'), ('u2', 'mug')]
```

Serve batch output by building a complete new dataset offline and switching readers to it atomically, keeping the previous version for rollback.

![Serving derived data](/content/14_Designing_Data_Intensive_Applications/11_Batch_Processing/diagrams/batch-14-serving-derived-data.png)

*Source: [`diagrams/batch.drawio`](/content/14_Designing_Data_Intensive_Applications/11_Batch_Processing/diagrams/batch.drawio), page 14.*

## Summary: designing batch pipelines

Batch processing reads a bounded, immutable input and writes a new output, which makes jobs easy to rerun and debug. Start on one machine (Unix tools, Python, DuckDB) and move to a cluster when data demands it. Distributed batch rests on shared storage (HDFS, and now object stores with table formats), an orchestrator that allocates resources, runs DAGs and retries failed tasks, and an engine. MapReduce introduced map, shuffle and reduce; dataflow engines such as Spark and Flink run whole operator graphs with in-memory intermediates and recover by lineage.

The shuffle and joins dominate cost, so choose broadcast, sort-merge or bucketed joins by data size and handle skewed keys. Prefer SQL and DataFrame APIs so the optimizer can work. Use cases are ETL, analytics, ML feature and training pipelines, and building derived datasets that are served by an atomic switch. In interviews, describe the pipeline as a DAG of deterministic, idempotent steps over date partitions, name the engine, and say where the shuffle happens. [Stream processing](#14_Designing_Data_Intensive_Applications/12_Stream_Processing) applies the same ideas to unbounded input.

```text
storage       object store + Parquet + Iceberg/Delta
orchestrate   Airflow/Dagster DAG, daily partitions, retries, backfills
compute       Spark / Trino / DuckDB SQL or DataFrames
joins         broadcast small side; sort-merge big+big; watch skew
output        build new version offline, validate, swap atomically
```

Design batch pipelines as DAGs of deterministic, idempotent jobs over immutable partitions, minimize shuffles, and publish results with an atomic switch.

![Summary: designing batch pipelines](/content/14_Designing_Data_Intensive_Applications/11_Batch_Processing/diagrams/batch-15-summary-designing-batch-pipelines.png)

*Source: [`diagrams/batch.drawio`](/content/14_Designing_Data_Intensive_Applications/11_Batch_Processing/diagrams/batch.drawio), page 15.*
