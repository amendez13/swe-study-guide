# Trade-Offs in Data Systems Architecture

Every data architecture is a set of trade-offs. This topic gives the vocabulary for the first decisions: which workload a query belongs to, which store is authoritative, what to buy as a service, and when one machine stops being enough.

## Key points

- **Data-intensive applications** — the hard part is data volume, change rate and read load, solved by combining specialized stores.
- **OLTP versus OLAP** — small keyed reads and writes from apps versus large scans and aggregates by analysts; they want row versus column storage.
- **Warehouses, lakes, lakehouses** — schema on load, schema on read, and table formats (Iceberg, Delta) on object storage.
- **Systems of record and derived data** — one authoritative copy per fact; caches, indexes and views are rebuildable.
- **Cloud versus self-hosting** — managed by default; self-host when scale, expertise, control or compliance justify it.
- **Cloud-native** — separate storage (object storage) from stateless compute for elasticity and fast recovery.
- **Operations** — managed services move ops to cost, configuration, observability and restore testing.
- **Distributed versus single-node** — distribute for fault tolerance, scale, latency or law, after estimating.
- **Microservices and serverless** — easier deploys, harder data consistency and connection management.
- **HPC versus cloud** — checkpoint and restart versus keep serving through failures.
- **Law and society** — erasure, minimization and purpose limits must shape logs, backups and derived copies.

## Example

Classify and estimate before choosing tools:

```python
qps_reads, qps_writes, gb_per_year = 3_000, 150, 400
one_node_ok = qps_reads < 50_000 and qps_writes < 10_000 and gb_per_year * 3 < 4_000
print("single primary + replicas" if one_node_ok else "consider sharding")
# Output:
# single primary + replicas
```

The thresholds are rough, but writing them down forces the conversation to be about numbers.

## Prerequisites

- Basic SQL (SELECT, GROUP BY, indexes) and what a database server does.
- A rough idea of client/server networking (HTTP calls, timeouts).
- Helpful: the [scalability fundamentals](#09_System_Design_Interview/02_Scalability_Fundamentals) topic of the system-design course.
