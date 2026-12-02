# Trade-Offs in Data Systems Architecture

## Data-intensive versus compute-intensive

An application is data-intensive when its hard problems are the amount of data, how fast it changes and how many people read it, not raw CPU. Most business software is like this: a web service backed by a database, a cache, a search index, a queue and a nightly analytics job. Each of those is a building block someone else wrote, and the engineering work is choosing blocks and wiring them so the whole stays correct when parts fail or load grows.

There is no universally best block. Postgres, Cassandra, Elasticsearch and Kafka each make different promises about consistency, latency, durability and cost, and those promises conflict. A senior engineer frames every design choice as "what do we give up to get this?" rather than "which tool is best?". Interviewers probe exactly that: when you pick a store, expect the follow-up "what breaks first, and what would make you switch?". The rest of this course gives you the mechanisms behind those answers. Requirements come first; the [next topic](#14_Designing_Data_Intensive_Applications/02_Defining_Nonfunctional_Requirements) shows how to state them precisely.

```text
request ─► app ─► cache (Redis)   hit? return
                └► database (Postgres) ─► CDC ─► search index (Elasticsearch)
                                      └► nightly export ─► warehouse
```

A data system is a set of specialized stores glued by application code and data pipelines, and every choice among them is a trade-off.

![Data-intensive versus compute-intensive](/content/14_Designing_Data_Intensive_Applications/01_Trade_Offs_in_Data_Systems_Architecture/diagrams/trade-offs-1-data-intensive-versus-compute-intensive.png)

*Source: [`diagrams/trade-offs.drawio`](/content/14_Designing_Data_Intensive_Applications/01_Trade_Offs_in_Data_Systems_Architecture/diagrams/trade-offs.drawio), page 1.*

## Operational versus analytical systems

Operational systems (OLTP, online transaction processing) serve the product: look up one user, insert one order, update one balance. Queries touch a few rows found by key, run in milliseconds and come from the application, many thousands per second. Analytical systems (OLAP) serve people asking questions of history: revenue by region per month, churn by signup cohort. Queries scan millions of rows, read only a few columns, aggregate them, and arrive a few at a time from analysts or dashboards.

The two workloads want opposite storage. OLTP wants row-oriented pages and B-tree indexes so one row is one disk read; OLAP wants column-oriented files so a scan reads only the columns it needs (see [column-oriented storage](#14_Designing_Data_Intensive_Applications/04_Storage_and_Retrieval/concepts/column-oriented-storage-and-compression)). Running a heavy report on the primary Postgres database competes with checkout traffic for buffer cache and I/O, which is why most companies copy data out to a separate system. In an interview, say which side a query belongs to before you choose a store; "it's a dashboard over two years of events" already rules out serving it from the order table.

```python
import sqlite3
db = sqlite3.connect(":memory:")
db.execute("create table orders(id integer primary key, region text, cents int)")
db.executemany("insert into orders(region, cents) values (?, ?)",
               [("eu", 1200), ("us", 800), ("eu", 500), ("us", 4000)])
print(db.execute("select cents from orders where id = 3").fetchone())   # OLTP: one row by key
print(db.execute("select region, sum(cents) from orders group by region order by region").fetchall())  # OLAP: scan + aggregate
# Output:
# (500,)
# [('eu', 1700), ('us', 4800)]
```

OLTP is many small keyed reads and writes from an application; OLAP is few large scans and aggregations by analysts, and they need different storage.

![Operational versus analytical systems](/content/14_Designing_Data_Intensive_Applications/01_Trade_Offs_in_Data_Systems_Architecture/diagrams/trade-offs-2-operational-versus-analytical-systems.png)

*Source: [`diagrams/trade-offs.drawio`](/content/14_Designing_Data_Intensive_Applications/01_Trade_Offs_in_Data_Systems_Architecture/diagrams/trade-offs.drawio), page 2.*

## Data warehouses, data lakes and lakehouses

A data warehouse is a separate database built for analytics. Data is extracted from operational systems, cleaned and reshaped into an analysis-friendly schema, then loaded; this pipeline is ETL (or ELT when the transformation runs inside the warehouse with SQL, as with dbt on Snowflake or BigQuery). The warehouse can be read-mostly, columnar and heavily compressed because nobody updates single rows there.

A data lake drops the up-front schema: raw files (JSON, CSV, Parquet) land in object storage such as S3 and each consumer decides how to interpret them later. That suits data scientists who want the raw signal and machine learning pipelines that do not speak SQL. A lakehouse puts a table format such as Apache Iceberg or Delta Lake on top of those Parquet files, adding snapshots, schema evolution and ACID commits so SQL engines (Trino, Spark, Snowflake) can query the lake like a warehouse. The trade-off is governance versus flexibility: a warehouse rejects bad data at load time, a lake accepts everything and pushes the cleanup cost to every reader. A good answer names who owns the transformation and where data quality is enforced.

```text
Postgres ─┐                     ┌─► warehouse tables (curated, typed)
Kafka   ──┼─► extract ─► S3 raw ─┤
SaaS API ─┘   (land as-is)       └─► Iceberg tables over Parquet (lakehouse)
```

Warehouses enforce a schema when data is loaded, lakes when it is read, and lakehouses add table semantics on top of files in object storage.

![Data warehouses, data lakes and lakehouses](/content/14_Designing_Data_Intensive_Applications/01_Trade_Offs_in_Data_Systems_Architecture/diagrams/trade-offs-3-data-warehouses-data-lakes-and-lakehouses.png)

*Source: [`diagrams/trade-offs.drawio`](/content/14_Designing_Data_Intensive_Applications/01_Trade_Offs_in_Data_Systems_Architecture/diagrams/trade-offs.drawio), page 3.*

## Systems of record and derived data

A system of record, or source of truth, holds the authoritative version of a fact. When it disagrees with anything else, it wins. Each fact is written there first and normally stored once, in normalized form. Derived data is anything computed from it: a cache, a search index, a materialized view, a denormalized read model, a machine learning feature table. If you lose derived data you can rebuild it by reprocessing the source.

The distinction is about how a system is used, not which product it is. Redis can be a cache (derived) or the only copy of session data (record). Naming the source of truth for every entity is one of the most useful things you can do in a design: it tells you which store needs backups and strong durability, which copies may lag, and what to replay after a bug. Derived data trades extra storage and a sync pipeline for fast reads in a shape the source cannot serve. The hard part is keeping it in sync, which is the subject of [change data capture](#14_Designing_Data_Intensive_Applications/12_Stream_Processing/concepts/change-data-capture) and [unbundling databases](#14_Designing_Data_Intensive_Applications/13_A_Philosophy_of_Streaming_Systems/concepts/unbundling-the-database).

```python
orders = [{"id": 1, "user": "u1", "cents": 900}, {"id": 2, "user": "u1", "cents": 300}]  # system of record
def rebuild_totals(rows):                       # derived view, safe to throw away
    totals = {}
    for r in rows:
        totals[r["user"]] = totals.get(r["user"], 0) + r["cents"]
    return totals
print(rebuild_totals(orders))
# Output:
# {'u1': 1200}
```

The system of record is authoritative and written first; derived data is a disposable, rebuildable copy shaped for a particular read pattern.

![Systems of record and derived data](/content/14_Designing_Data_Intensive_Applications/01_Trade_Offs_in_Data_Systems_Architecture/diagrams/trade-offs-4-systems-of-record-and-derived-data.png)

*Source: [`diagrams/trade-offs.drawio`](/content/14_Designing_Data_Intensive_Applications/01_Trade_Offs_in_Data_Systems_Architecture/diagrams/trade-offs.drawio), page 4.*

## Cloud services versus self-hosting

Self-hosting means you run the software on machines you operate, on premises or on rented VMs. A managed cloud service (Amazon RDS, Aurora, DynamoDB, BigQuery, Confluent Cloud) means the provider runs it and you buy an API. The decision resembles build versus buy. Managed services remove patching, backups, failover drills and capacity planning, scale quickly and turn capital spending into a monthly bill. Their costs: you cannot inspect or tune internals when something misbehaves, features and versions arrive when the vendor decides, pricing at steady high load can exceed owning hardware, and migrating away is expensive.

Self-hosting pays off when load is large and predictable, when you have operators who know the system deeply, or when regulation or latency forces a location. It also makes sense when the managed product lacks something you need, such as a Postgres extension RDS does not allow. Interviewers want to hear that you weigh team skills and failure ownership, not just price per hour: who gets paged when the database is slow, and can they actually fix it? A common senior answer is "managed by default; self-host the one component where we have both scale and expertise."

```text
                    managed service        self-hosted
ops burden          low                    high (backups, upgrades, failover)
cost at small scale low                    high (fixed people cost)
cost at steady scale often higher          often lower
debuggability       limited (black box)    full
lock-in             high                   low
```

Choose managed services unless scale, control, compliance or a missing feature justifies owning the operations yourself.

![Cloud services versus self-hosting](/content/14_Designing_Data_Intensive_Applications/01_Trade_Offs_in_Data_Systems_Architecture/diagrams/trade-offs-5-cloud-services-versus-self-hosting.png)

*Source: [`diagrams/trade-offs.drawio`](/content/14_Designing_Data_Intensive_Applications/01_Trade_Offs_in_Data_Systems_Architecture/diagrams/trade-offs.drawio), page 5.*

## Cloud-native architecture: separating storage and compute

A cloud-native data system is designed around cloud primitives instead of local disks. The key move is separating storage from compute: durable data lives in object storage (S3, GCS) or a replicated storage service, and stateless compute nodes cache and process it. Snowflake keeps table data as files in object storage and spins up independent "virtual warehouses" to query them. Aurora sends its write-ahead log to a storage layer that keeps six copies across three availability zones, so a compute instance can be replaced without copying data. Kafka's tiered storage moves old log segments to object storage.

Separation lets you scale reads and writes independently, pay for compute only while queries run, and recover from a node failure by starting a new node instead of re-replicating terabytes. The costs are latency and request pricing: an S3 GET takes tens of milliseconds, far slower than a local NVMe read, so these systems rely on aggressive local caching and large sequential objects. Multitenancy also means a noisy neighbor can affect you. When an interviewer asks how a design scales, mention whether state lives on the node or in shared storage, because that decides how fast you can add or replace nodes.

```text
traditional:   [node: compute + local disk] x3   (data copied between nodes)
cloud-native:  [compute] [compute] [compute]  ─► shared object storage (S3)
               stateless, add/remove in seconds    durable, replicated by provider
```

Cloud-native systems keep durable state in shared storage and treat compute as disposable, trading per-request latency for elasticity and fast recovery.

![Cloud-native architecture: separating storage and compute](/content/14_Designing_Data_Intensive_Applications/01_Trade_Offs_in_Data_Systems_Architecture/diagrams/trade-offs-6-cloud-native-architecture-separating-storage.png)

*Source: [`diagrams/trade-offs.drawio`](/content/14_Designing_Data_Intensive_Applications/01_Trade_Offs_in_Data_Systems_Architecture/diagrams/trade-offs.drawio), page 6.*

## Operations in the cloud era

Running data systems used to mean a database administrator managing a few large servers. With the cloud, the work shifts. Capacity planning becomes cost management (FinOps): a forgotten BigQuery scan or an unbounded autoscaling group shows up on the bill, not as a full disk. Hardware failures become the provider's problem, but you still own configuration, schema changes, access control, data quality and choosing between services. Site reliability engineering practices fill that gap: service level objectives, error budgets, infrastructure as code (Terraform), automated deploys and runbooks.

Operations do not disappear with managed services; they move up a level. You no longer replace a failed disk, but you do need to know that an RDS Multi-AZ failover takes roughly a minute or two and that your connection pool must reconnect. You must watch quota limits, understand the provider's maintenance windows and test restores from backups. In interviews, a senior engineer mentions observability (metrics, logs, traces), cost visibility and the blast radius of misconfiguration alongside the architecture diagram. The [observability topic](#09_System_Design_Interview/25_Observability) in the system-design course covers the tooling side.

```sh
# Infrastructure as code: the database's settings live in version control, reviewed like code.
cat > db.tf <<'TF'
resource "aws_db_instance" "orders" {
  engine            = "postgres"
  instance_class    = "db.r6g.large"
  multi_az          = true
  backup_retention_period = 7
}
TF
grep -c "=" db.tf   # 4 settings under review
```

Managed services remove hardware toil but leave you responsible for configuration, cost, observability and recovery testing.

![Operations in the cloud era](/content/14_Designing_Data_Intensive_Applications/01_Trade_Offs_in_Data_Systems_Architecture/diagrams/trade-offs-7-operations-in-the-cloud-era.png)

*Source: [`diagrams/trade-offs.drawio`](/content/14_Designing_Data_Intensive_Applications/01_Trade_Offs_in_Data_Systems_Architecture/diagrams/trade-offs.drawio), page 7.*

## Distributed versus single-node systems

A single-node system runs on one machine; a distributed system spreads work across machines that talk over a network. Reasons to distribute: fault tolerance (keep serving when one machine dies), scalability (more data or traffic than one machine handles), latency (put replicas near users on other continents), elasticity (add capacity for peak hours), and legal requirements to keep data in a region. Some architectures are distributed simply because they combine services: an app, a database and a cache on three hosts already form a distributed system.

The honest default is "stay on one node as long as you can." A single modern server has 100+ cores, terabytes of RAM and NVMe disks doing hundreds of thousands of IOPS, and one Postgres primary with a standby comfortably handles most companies' OLTP load. Distribution adds network failures, clock problems, consistency choices and operational cost (see [the next card](#14_Designing_Data_Intensive_Applications/01_Trade_Offs_in_Data_Systems_Architecture/concepts/problems-with-distributed-systems)). An interviewer who hears "we'll shard from day one" will ask for the numbers. Estimate data size and QPS first, then distribute the part that actually needs it, often only read replicas or a cache.

```python
# Back-of-envelope: does one node fit?
users, orders_per_user_per_day, bytes_per_order = 5_000_000, 0.2, 500
writes_per_sec = users * orders_per_user_per_day / 86_400
storage_per_year_gb = users * orders_per_user_per_day * 365 * bytes_per_order / 1e9
print(f"{writes_per_sec:.0f} writes/s, {storage_per_year_gb:.0f} GB/year")
# Output:
# 12 writes/s, 182 GB/year
```

Distribute for fault tolerance, scale, latency or law, but only after numbers show that a single well-provisioned node is not enough.

![Distributed versus single-node systems](/content/14_Designing_Data_Intensive_Applications/01_Trade_Offs_in_Data_Systems_Architecture/diagrams/trade-offs-8-distributed-versus-single-node-systems.png)

*Source: [`diagrams/trade-offs.drawio`](/content/14_Designing_Data_Intensive_Applications/01_Trade_Offs_in_Data_Systems_Architecture/diagrams/trade-offs.drawio), page 8.*

## Problems with distributed systems

Once a request crosses a network, new failure modes appear. A call can fail, succeed, or time out with no way to tell which, so the caller does not know whether the side effect happened. Retries can then duplicate work unless operations are idempotent. Clocks on different machines disagree, so timestamps do not order events reliably. A node can pause for seconds in garbage collection and resume believing it is still the leader. Partial failure is the norm: one shard slow, one replica stale, one zone unreachable.

Each network hop also adds latency and a new place to break, so a request fanning out to 20 services is only as fast as the slowest one. Debugging gets harder because one user action produces logs on ten machines; distributed tracing (OpenTelemetry) exists for this reason. Consistency becomes a choice: replicas may disagree, and you must decide what a reader is allowed to see. These are the topics of [chapter 9](#14_Designing_Data_Intensive_Applications/09_The_Trouble_with_Distributed_Systems) and [chapter 10](#14_Designing_Data_Intensive_Applications/10_Consistency_and_Consensus). In an interview, when you draw an arrow between two boxes, be ready to say what happens if it times out.

```python
import random
random.seed(7)
def call():  # the remote side may apply the write and still lose the reply
    applied = random.random() < 0.9
    reply_lost = random.random() < 0.3
    return applied, (None if reply_lost else "ok")
for _ in range(3):
    applied, reply = call()
    print(f"applied={applied} reply={reply}")
# Output:
# applied=True reply=None
# applied=True reply=None
# applied=True reply=ok
```

In a distributed system any call may fail partially or ambiguously, so designs need timeouts, idempotent retries and a stated consistency model.

![Problems with distributed systems](/content/14_Designing_Data_Intensive_Applications/01_Trade_Offs_in_Data_Systems_Architecture/diagrams/trade-offs-9-problems-with-distributed-systems.png)

*Source: [`diagrams/trade-offs.drawio`](/content/14_Designing_Data_Intensive_Applications/01_Trade_Offs_in_Data_Systems_Architecture/diagrams/trade-offs.drawio), page 9.*

## Microservices and serverless

Microservices split an application into independently deployable services, each owning its data and exposing an API. The main benefit is organizational: teams ship on their own schedule and choose their own stores. The cost is that a former in-process function call becomes a network call, and a former single-database transaction becomes a cross-service workflow (a [saga](#09_System_Design_Interview/12_Microservices_and_System_Decomposition/concepts/saga-pattern) or event-driven choreography). Each service must handle retries, version its API, and avoid reaching into another service's database.

Serverless (AWS Lambda, Cloud Run, Azure Functions) goes further: you deploy functions, and the platform starts instances on demand and bills per invocation and duration. It suits spiky, event-driven work such as resizing an uploaded image. Limits matter in practice: cold starts add latency, executions are time-capped (Lambda allows up to 15 minutes), local state does not survive between invocations, and thousands of concurrent functions can exhaust a database's connection limit unless you add a proxy such as RDS Proxy. Senior answers keep the number of services proportional to the number of teams and name where state lives, because stateless code is easy to scale and the database usually is not.

```text
monolith:      [checkout() -> reserve() -> charge()]   one DB transaction
microservices: checkout ─HTTP─► inventory ─event─► payments
               each step can fail or time out separately; compensate on failure
```

Microservices and serverless trade simpler deployment and scaling of code for network calls, distributed workflows and harder data consistency.

![Microservices and serverless](/content/14_Designing_Data_Intensive_Applications/01_Trade_Offs_in_Data_Systems_Architecture/diagrams/trade-offs-10-microservices-and-serverless.png)

*Source: [`diagrams/trade-offs.drawio`](/content/14_Designing_Data_Intensive_Applications/01_Trade_Offs_in_Data_Systems_Architecture/diagrams/trade-offs.drawio), page 10.*

## Cloud computing versus supercomputing

High-performance computing (HPC) and cloud data systems both use many machines but make opposite assumptions. A supercomputer runs a few huge, long batch jobs such as weather simulations. Nodes are identical, connected by a fast specialized interconnect (InfiniBand, RDMA), and the job periodically checkpoints its state to a parallel filesystem. If one node fails, the whole job stops and restarts from the last checkpoint. That is acceptable because the job serves no live users.

Cloud services must stay available while individual machines fail, so they tolerate faults instead of stopping: replicate data, reroute requests, replace nodes during rolling upgrades. They run on commodity hardware, over ordinary Ethernet and IP networks that drop and delay packets, often across regions. That is why internet-scale systems use replication and retries where HPC uses checkpoint-and-restart. The line is blurring: machine learning training clusters look like supercomputers (GPUs, NVLink, InfiniBand, checkpoint to restart), while the serving fleet looks like a classic cloud service. In an interview, ask whether the workload is a batch computation that can restart or an online service that must not stop.

```text
                 supercomputer (HPC)            cloud service
workload         long batch simulation          online requests, 24/7
on node failure  stop, restart from checkpoint  keep serving, replace node
network          InfiniBand/RDMA, uniform       Ethernet/IP, multi-tenant
```

HPC handles failure by restarting from checkpoints; online cloud systems must tolerate failure while staying available.

![Cloud computing versus supercomputing](/content/14_Designing_Data_Intensive_Applications/01_Trade_Offs_in_Data_Systems_Architecture/diagrams/trade-offs-11-cloud-computing-versus-supercomputing.png)

*Source: [`diagrams/trade-offs.drawio`](/content/14_Designing_Data_Intensive_Applications/01_Trade_Offs_in_Data_Systems_Architecture/diagrams/trade-offs.drawio), page 11.*

## Data systems, law and society

Data systems store facts about people, so laws shape their design. The EU's GDPR and California's CCPA/CPRA give people the right to access their data and have it deleted. They also require a lawful basis for processing, purpose limitation (use data only for what it was collected for) and data minimization (do not collect what you do not need). Fines under GDPR can reach 4% of global annual turnover. Sector rules such as HIPAA (US health data) and PCI DSS (card data) add encryption and audit requirements, and data residency laws may force data to stay in a country.

These rules collide with common engineering habits. An append-only event log, backups kept for years, and derived copies in caches, search indexes and warehouses all make erasure hard. Practical techniques include crypto-shredding (encrypt each user's data with their own key and delete the key), tracking lineage so you can find every derived copy, and retention limits that expire data automatically. In interviews, raising deletion and retention while designing the event log signals seniority. [Topic 14](#14_Designing_Data_Intensive_Applications/14_Doing_the_Right_Thing) returns to the ethics behind these rules.

```python
import hashlib, os
keys = {"user42": os.urandom(16)}            # one key per user
def seal(user, text):                        # toy cipher: XOR with a key-derived stream
    stream = hashlib.sha256(keys[user]).digest()
    return bytes(b ^ stream[i % 32] for i, b in enumerate(text.encode()))
blob = seal("user42", "email=a@example.com")  # lives in logs and backups forever
del keys["user42"]                           # crypto-shredding: the blob is now unreadable
print("user42" in keys, len(blob))
# Output:
# False 19
```

Privacy law requires deletion, minimization and purpose limits, so designs need lineage, retention policies and techniques like crypto-shredding from the start.

![Data systems, law and society](/content/14_Designing_Data_Intensive_Applications/01_Trade_Offs_in_Data_Systems_Architecture/diagrams/trade-offs-12-data-systems-law-and-society.png)

*Source: [`diagrams/trade-offs.drawio`](/content/14_Designing_Data_Intensive_Applications/01_Trade_Offs_in_Data_Systems_Architecture/diagrams/trade-offs.drawio), page 12.*

## Summary: choosing an architecture

Every topic in this chapter is a trade-off with no universal winner. Before naming any product, classify the workload: operational or analytical, latency-sensitive or throughput-bound, how much data, how fast it grows. Identify the system of record for each entity and list the derived views that serve other read patterns. Decide what to buy as a managed service and what to run yourself, based on team skills and cost at your scale. Stay on a single node until estimates show you cannot, and when you distribute, name the failure modes you are accepting.

This framing is what interviewers look for at senior level: requirements first, then options, then the trade-off that decides between them, with numbers. The rest of the course fills in the mechanisms. [Nonfunctional requirements](#14_Designing_Data_Intensive_Applications/02_Defining_Nonfunctional_Requirements) makes "fast" and "reliable" measurable, and [replication](#14_Designing_Data_Intensive_Applications/06_Replication) and [sharding](#14_Designing_Data_Intensive_Applications/07_Sharding) show what distribution really costs.

```text
1. Workload?        OLTP / OLAP / both
2. Source of truth? one store per entity; everything else derived
3. Buy or run?      managed unless scale + expertise + need
4. One node enough? estimate QPS and GB/year first
5. What can fail?   name timeouts, lag and recovery per arrow
```

Classify the workload, name the source of truth, then choose managed versus self-hosted and single-node versus distributed with numbers and explicit trade-offs.

![Summary: choosing an architecture](/content/14_Designing_Data_Intensive_Applications/01_Trade_Offs_in_Data_Systems_Architecture/diagrams/trade-offs-13-summary-choosing-an-architecture.png)

*Source: [`diagrams/trade-offs.drawio`](/content/14_Designing_Data_Intensive_Applications/01_Trade_Offs_in_Data_Systems_Architecture/diagrams/trade-offs.drawio), page 13.*
