# Trade-Offs in Data Systems Architecture — Drills

Answer each drill before reading its answer.

## Classify the query

For each query, say whether it is an OLTP or an OLAP workload and where you would run it.

```sql
-- postgres (assumes a shipments table)
-- a
SELECT status FROM shipments WHERE tracking_id = 'ZX81-0042';
-- b
SELECT carrier, date_trunc('week', delivered_at), avg(delivered_at - shipped_at)
FROM shipments WHERE delivered_at > now() - interval '2 years' GROUP BY 1, 2;
-- c
UPDATE shipments SET status = 'delivered', delivered_at = now() WHERE tracking_id = 'ZX81-0042';
```

**Answer**

(a) and (c) are OLTP: one row found by key, run by the application, needs milliseconds. Serve them from the operational database. (b) is OLAP: it scans two years of rows, reads three columns and aggregates. Run it on a warehouse or at least a read replica, not on the primary that is serving (a) and (c). See [operational versus analytical systems](#14_Designing_Data_Intensive_Applications/01_Trade_Offs_in_Data_Systems_Architecture/concepts/operational-versus-analytical-systems).

## Which copy is the source of truth?

A product catalog lives in Postgres. A nightly job copies it to Elasticsearch for search, and the API caches product pages in Redis for 5 minutes. A bug corrupts the Elasticsearch index. What do you do, and what would change if the Redis copy were corrupted instead?

**Answer**

Postgres is the system of record. Elasticsearch and Redis are derived data, so you drop the broken index and rebuild it from Postgres (ideally into a new index, then switch an alias). For Redis you flush the affected keys, or wait up to 5 minutes for them to expire; the next read repopulates them from Postgres. Nothing is lost in either case because neither copy is authoritative. See [systems of record and derived data](#14_Designing_Data_Intensive_Applications/01_Trade_Offs_in_Data_Systems_Architecture/concepts/systems-of-record-and-derived-data).

## Does it need to be distributed?

A B2B invoicing service has 20,000 customer companies. Each creates about 300 invoices a month, each invoice row with line items is about 4 KB, and invoices are kept for 10 years. Peak traffic is 200 requests per second. Estimate storage and decide whether one Postgres primary is enough.

```python
companies, per_month, kb, years = 20_000, 300, 4, 10
total_gb = companies * per_month * 12 * years * kb / 1e6
print(f"{total_gb:.0f} GB after {years} years")
# Output:
# 2880 GB after 10 years
```

**Answer**

About 2.9 TB after ten years and a few hundred requests per second. One well-provisioned Postgres primary with a synchronous or asynchronous standby handles that easily; partition the invoice table by year so old data stays cheap to manage. Distribute later only if the numbers change by an order of magnitude. See [distributed versus single-node systems](#14_Designing_Data_Intensive_Applications/01_Trade_Offs_in_Data_Systems_Architecture/concepts/distributed-versus-single-node-systems).

## Managed or self-hosted?

A five-person startup needs Postgres with point-in-time recovery and a standby. One engineer suggests running it on two VMs with Patroni to save money. Give a recommendation and say what would change your mind.

**Answer**

Use a managed service (RDS, Cloud SQL, Neon or similar). With five people, nobody can afford to be the on-call DBA who rehearses failovers and restores, and the managed price premium is small at this size. Reasons to revisit: a needed extension the provider forbids, steady large load where the bill exceeds an operator's salary, or a compliance or location requirement the provider cannot meet. See [cloud services versus self-hosting](#14_Designing_Data_Intensive_Applications/01_Trade_Offs_in_Data_Systems_Architecture/concepts/cloud-services-versus-self-hosting).

## Spot the hidden problem

A Lambda function triggered by S3 uploads writes one row per file into Postgres. During a backfill, 5,000 files arrive in a minute and the database starts rejecting connections. Why, and what are two fixes?

**Answer**

Each concurrent Lambda instance opens its own connection, and Postgres has a fixed `max_connections` (100 by default), with every connection costing a backend process. A burst of thousands of instances exhausts it. Fixes: put a connection pooler in front (RDS Proxy or PgBouncer), cap the function's reserved concurrency, or push events through a queue (SQS) consumed by a bounded number of workers that batch inserts. See [microservices and serverless](#14_Designing_Data_Intensive_Applications/01_Trade_Offs_in_Data_Systems_Architecture/concepts/microservices-and-serverless).

## Restart or tolerate?

Classify each workload as "restart from checkpoint" or "tolerate failure and keep serving": (a) a 3-day GPU training run, (b) a checkout API, (c) a nightly Spark job that rebuilds a search index, (d) a model-serving endpoint.

**Answer**

(a) and (c) are batch jobs with no live users, so checkpoint and restart is fine; Spark even retries failed tasks automatically. (b) and (d) serve live traffic, so they need replicas, health checks and rerouting so a node failure is invisible to users. See [cloud computing versus supercomputing](#14_Designing_Data_Intensive_Applications/01_Trade_Offs_in_Data_Systems_Architecture/concepts/cloud-computing-versus-supercomputing).

## Design for deletion

Your product writes every user action into a Kafka topic retained forever, and three services build views from it. A user invokes their GDPR right to erasure. Propose a design that makes erasure possible.

**Answer**

Do not put directly identifying data in immutable events in the clear. Either store personal fields in a separate table keyed by user ID and reference only the ID from events, or encrypt personal fields with a per-user key held in a key store and delete that key on erasure (crypto-shredding). Also publish an erasure event so every derived view deletes its copy, and track which stores hold derived data so none is missed. Kafka log compaction with a tombstone for the user's key helps only if the topic is keyed by user. See [data systems, law and society](#14_Designing_Data_Intensive_Applications/01_Trade_Offs_in_Data_Systems_Architecture/concepts/data-systems-law-and-society).

## Lake or warehouse?

Analysts want curated daily revenue tables, and the ML team wants raw clickstream JSON exactly as emitted. Suggest one platform layout that serves both.

**Answer**

Land raw events in object storage unchanged (the lake), then run transformations that write curated, typed tables, for example dbt models into a warehouse, or Iceberg tables queried by Trino or Spark. Analysts query the curated layer with SQL; the ML team reads the raw layer. Enforce data quality checks in the transformation step and document which tables are authoritative. See [data warehouses, data lakes and lakehouses](#14_Designing_Data_Intensive_Applications/01_Trade_Offs_in_Data_Systems_Architecture/concepts/data-warehouses-data-lakes-and-lakehouses).
