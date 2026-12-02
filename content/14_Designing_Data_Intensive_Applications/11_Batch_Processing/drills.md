# Batch Processing — Drills

Answer each drill before reading its answer.

## Hash or sort?

You must count events per `session_id` over 2 TB of logs with about 4 billion distinct sessions, on one machine with 64 GB of RAM. Which aggregation strategy works, and why does the other fail?

```python
distinct, bytes_per_entry = 4_000_000_000, 60
print(f"hash table needs ~{distinct * bytes_per_entry / 1e9:.0f} GB")
# Output:
# hash table needs ~240 GB
```

**Answer**

An in-memory hash table would need about 240 GB, far beyond 64 GB. Use an external sort by `session_id` (GNU `sort` with `-S` and `--parallel`, or an engine that spills), then count adjacent equal keys in one streaming pass. Sorting scales with disk, not RAM. See [sorting versus in-memory aggregation](#14_Designing_Data_Intensive_Applications/11_Batch_Processing/concepts/sorting-versus-in-memory-aggregation).

## Write the pipeline

A CSV file `requests.csv` has columns `ts,region,status,ms`. Write a shell pipeline that prints the three regions with the most HTTP 5xx responses.

```sh
printf 'ts,region,status,ms\n1,eu,503,40\n2,us,200,12\n3,eu,500,33\n4,ap,502,90\n5,us,504,70\n6,eu,200,10\n' > requests.csv
tail -n +2 requests.csv | awk -F, '$3 >= 500 && $3 < 600 {print $2}' | sort | uniq -c | sort -rn | head -3
# prints (padding varies):  2 eu / 1 us / 1 ap
```

**Answer**

Skip the header, filter 5xx rows and print the region with `awk`, then `sort | uniq -c | sort -rn | head -3`. Ties (us and ap here) are ordered by `sort`'s secondary rules, so add `-k2` if a stable order matters. See [log analysis: a pipeline versus a custom program](#14_Designing_Data_Intensive_Applications/11_Batch_Processing/concepts/log-analysis-a-pipeline-versus-a-custom-program).

## Choose the join

Join 8 TB of order lines with (a) a 200 MB product table, (b) a 3 TB customer-events table, both on the joining key, in Spark. Which join strategy does each need?

**Answer**

(a) Broadcast hash join: ship the 200 MB table to every executor and stream the 8 TB past it, with no shuffle of the large side (raise `spark.sql.autoBroadcastJoinThreshold` or add a `broadcast()` hint, since the default threshold is 10 MB). (b) Sort-merge join: shuffle both sides by key. If this join runs daily, bucket both tables by the key into the same number of buckets so future joins skip the shuffle. See [joins and grouping](#14_Designing_Data_Intensive_Applications/11_Batch_Processing/concepts/joins-and-grouping).

## Spot the straggler

A Spark stage has 400 tasks. 399 finish in 2 minutes; one runs for 70 minutes. The job groups payments by `merchant_id`. What is happening, and what are two fixes?

**Answer**

Skew: one merchant (perhaps a marketplace or a null or placeholder ID) has a huge share of the rows, so one shuffle partition is enormous. Fixes: enable adaptive query execution's skew handling (`spark.sql.adaptive.skewJoin.enabled`); pre-aggregate with a salted key (`merchant_id` plus a random 0–31 suffix), then aggregate again without the salt; or filter and handle the hot or null key separately. See [shuffling data](#14_Designing_Data_Intensive_Applications/11_Batch_Processing/concepts/shuffling-data).

## Make the job rerunnable

A nightly job appends yesterday's revenue rows to a warehouse table. After a failure and a manual rerun, revenue for that day is doubled. Fix the design.

**Answer**

Make the output idempotent per partition: the job owns the `day` partition and replaces it completely, with `DELETE` plus `INSERT` in one transaction, `INSERT OVERWRITE PARTITION`, or an Iceberg/Delta overwrite of that partition. Reruns then produce the same result. Add a row-count check against the source before publishing. See [ETL and analytics](#14_Designing_Data_Intensive_Applications/11_Batch_Processing/concepts/etl-and-analytics).

## The small-files problem

A streaming ingester writes one Parquet file per minute per partition into S3, so 1,440 files a day across 300 customer partitions. Queries are getting slower. Why, and what do you do?

```python
print(1440 * 300, "files per day")
# Output:
# 432000 files per day
```

**Answer**

Each file costs a request with tens of milliseconds of latency, metadata listing grows, and tiny Parquet files compress and skip poorly. Run a periodic compaction job that rewrites each partition's small files into a few files of roughly 256 MB–1 GB (Iceberg's `rewrite_data_files`, Delta's `OPTIMIZE`), and partition more coarsely if 300 customers are too fine-grained. See [object stores](#14_Designing_Data_Intensive_Applications/11_Batch_Processing/concepts/object-stores).

## Publish recommendations safely

A batch job computes recommendations for 80 million users every night. The first version wrote rows directly into the production Postgres used by the website, and page latency spiked during the job. Propose a better design.

**Answer**

Build the output offline as a new dataset (files or a new table, or a new Cassandra or Elasticsearch index), validate it with counts and sample checks, bulk-load it outside the serving path, and switch readers atomically with a view swap, a table rename or an index alias. Keep the previous version for instant rollback. Alternatively, publish to a key-value store designed for bulk loads. See [serving derived data](#14_Designing_Data_Intensive_Applications/11_Batch_Processing/concepts/serving-derived-data).

## Find the leak in time

A churn model scores 0.95 AUC offline but performs poorly in production. The training set joins each label with the user's features computed from the full current history. What went wrong?

**Answer**

Leakage: features computed on today's data include information from after the label date, such as activity that only happens because the user had not churned, or cancellation events. Build training rows with point-in-time joins that use only feature values as of each label's timestamp, and compute online and offline features from the same definitions to avoid training/serving skew. See [machine learning pipelines](#14_Designing_Data_Intensive_Applications/11_Batch_Processing/concepts/machine-learning-pipelines).
