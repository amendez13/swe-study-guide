# Splitting the Monolith

## Have a goal

Microservices are a means, not an end. Before splitting anything, write down what you want to achieve and how you will measure it: "cut lead time for checkout changes from three weeks to two days", "let search scale to 10x traffic without scaling the rest", "let the payments team release without waiting for the monthly train". A goal tells you which part to split first, when to stop, and whether the work paid off.

Without a goal, migrations drift. Teams extract services because the architecture diagram says so, costs rise, and nobody can say whether delivery improved. A clear goal also exposes cheaper alternatives. If the real problem is slow tests, fix the test suite. If it is a single overloaded endpoint, add a read replica or a cache. If it is team contention, a modular monolith with clear ownership may be enough. Interviewers often open with "we want to move to microservices" to see whether you ask "why?" first. Ask, then tie each proposed step to the goal and its metric.

```text
goal                                 metric                     cheaper alternative to try first
-----------------------------------  -------------------------  ---------------------------------
ship checkout changes independently  lead time per change       modular monolith with owners
scale search separately              p95 latency at peak        read replica, cache, bigger box
isolate card data for PCI DSS        systems in audit scope     tokenization by a provider
```

Start a migration with a measurable goal, because it decides what to split, when to stop and whether a simpler fix would do.

![Have a goal](/content/15_Building_Microservices/03_Splitting_the_Monolith/diagrams/splitting-the-monolith-1-have-a-goal.png)

*Source: [`diagrams/splitting-the-monolith.drawio`](/content/15_Building_Microservices/03_Splitting_the_Monolith/diagrams/splitting-the-monolith.drawio), page 1.*

## Incremental migration

Split a monolith one piece at a time, and get each piece into production before starting the next. A big-bang rewrite that replaces the whole system at once tends to run late, freeze feature work, and fail at cutover, because the old system keeps changing while the new one is built. Incremental extraction gives you feedback early: the first service teaches you about deployment, monitoring, data migration and team ownership, and you apply those lessons to the second.

Each step should be small enough to roll back. Route a slice of traffic to the new service, compare results, then move more. Measure against your goal after each extraction, and be willing to stop when the remaining monolith is good enough. The risk of incremental migration is a long period of running both worlds, with duplicated logic and two deployment models. Keep that period bounded by retiring old code paths as soon as each extraction is proven. In interviews, describe the first extraction in detail and explain how you would learn from it before committing to the next.

```text
quarter  extracted         monolith share of changes  lead time (days)
-------  ----------------  -------------------------  ----------------
Q1       (none)            100%                       21
Q2       notifications     91%                        19
Q3       + invoicing       74%                        12
Q4       + search          60%                        9     <- review: goal was 10, pause?
```

Migrate in small, reversible steps that each reach production, and measure after every step whether to continue.

![Incremental migration](/content/15_Building_Microservices/03_Splitting_the_Monolith/diagrams/splitting-the-monolith-2-incremental-migration.png)

*Source: [`diagrams/splitting-the-monolith.drawio`](/content/15_Building_Microservices/03_Splitting_the_Monolith/diagrams/splitting-the-monolith.drawio), page 2.*

## The monolith is rarely the enemy

The monolith is usually the system that pays everyone's salaries. It works, it holds years of business rules, and customers depend on it. The aim is not to destroy it but to change the parts that hurt. In many migrations the monolith stays in production for years, shrinking as pieces move out, and some never disappear entirely. That is a fine outcome if the goal has been met.

Treating the monolith as the enemy leads to poor decisions: freezing all changes to it, rewriting stable code that nobody needs to touch, or extracting services just to reduce its line count. A healthier stance is to keep improving the monolith where it makes sense (modularizing, speeding up its tests, adding ownership boundaries) while extracting the parts with the clearest payoff. In an interview, say that some functionality may stay in the monolith indefinitely and explain the criteria you would use to decide: change frequency, scaling needs, team ownership and risk.

```python
modules = {"invoicing": (40, "high"), "reporting": (2, "low"), "auth": (5, "high"), "search": (30, "low")}
for name, (changes_per_month, risk) in modules.items():
    action = "extract" if changes_per_month >= 20 else "keep in monolith"
    print(f"{name:<10} {changes_per_month:>3}/month risk={risk:<4} -> {action}")
# Output:
# invoicing   40/month risk=high -> extract
# reporting    2/month risk=low  -> keep in monolith
# auth         5/month risk=high -> keep in monolith
# search      30/month risk=low  -> extract
```

Treat the monolith as a working asset to shrink where it hurts, not an enemy to destroy, and accept that parts may stay.

![The monolith is rarely the enemy](/content/15_Building_Microservices/03_Splitting_the_Monolith/diagrams/splitting-the-monolith-3-the-monolith-is-rarely-the-enemy.png)

*Source: [`diagrams/splitting-the-monolith.drawio`](/content/15_Building_Microservices/03_Splitting_the_Monolith/diagrams/splitting-the-monolith.drawio), page 3.*

## The dangers of premature decomposition

Splitting into services before you understand the domain is expensive, because early boundaries are usually wrong, and moving responsibilities between services is far harder than moving them between modules. New products are the riskiest case: the domain is still being discovered, so a feature that seemed to belong to "accounts" turns out to belong to "billing", and two services must change together forever after.

A public example: Segment, a customer-data company, described in a 2018 engineering post how it split its event-delivery pipeline into more than 100 destination services, found the operational overhead crushing (shared libraries drifting, many queues, many deployments), and merged them back into one service. Amazon's Prime Video monitoring team wrote in 2023 that moving one tool from a distributed serverless design to a single process cut its infrastructure cost by about 90%. In interviews, use such cases to show that the cost of distribution is real and that a modular monolith is the safer place to learn a new domain.

```python
weeks = [{"accounts", "billing"}, {"accounts", "billing"}, {"billing"}, {"accounts", "billing"}]
cross = sum(1 for w in weeks if len(w) > 1)
print(f"{cross}/{len(weeks)} changes crossed the accounts/billing boundary")
print("boundary is wrong: merge back" if cross / len(weeks) > 0.5 else "boundary holds")
# Output:
# 3/4 changes crossed the accounts/billing boundary
# boundary is wrong: merge back
```

Splitting before the domain is understood fixes boundaries in the wrong place, and moving them later across services is costly.

![The dangers of premature decomposition](/content/15_Building_Microservices/03_Splitting_the_Monolith/diagrams/splitting-the-monolith-4-the-dangers-of-premature-decomposition.png)

*Source: [`diagrams/splitting-the-monolith.drawio`](/content/15_Building_Microservices/03_Splitting_the_Monolith/diagrams/splitting-the-monolith.drawio), page 4.*

## What to split first

Pick the first extraction by weighing two things: how much it serves the goal, and how hard it is to extract. Good first candidates have few inbound dependencies, their own clear data, and a team that wants to own them. Notifications, search indexing and document generation often qualify because they sit at the edge and consume data rather than coordinating everything. A central, tangled module such as "orders" may be the biggest prize, but extracting it first is risky.

A simple scoring exercise helps. For each candidate, estimate the benefit toward the goal and the difficulty, based on how many tables it shares, how many callers it has and whether its logic is entangled. Start with something valuable and easy to learn the mechanics: pipelines, observability, data migration, on-call. Then go for harder targets once the team has the experience. Static analysis tools (dependency graphs from jdeps, Structure101, or simple import graphs) and version-control history show where coupling is. In interviews, explain the trade-off between first-win learning and maximum value.

```python
candidates = {"notifications": (3, 1), "search": (4, 2), "orders": (5, 5), "reports": (1, 1)}
ranked = sorted(candidates.items(), key=lambda kv: kv[1][0] - kv[1][1], reverse=True)
for name, (benefit, difficulty) in ranked:
    print(f"{name:<14} benefit={benefit} difficulty={difficulty} score={benefit - difficulty}")
# Output:
# notifications  benefit=3 difficulty=1 score=2
# search         benefit=4 difficulty=2 score=2
# orders         benefit=5 difficulty=5 score=0
# reports        benefit=1 difficulty=1 score=0
```

Extract first what gives real benefit at low difficulty, learn the mechanics there, and save the tangled core for later.

![What to split first](/content/15_Building_Microservices/03_Splitting_the_Monolith/diagrams/splitting-the-monolith-5-what-to-split-first.png)

*Source: [`diagrams/splitting-the-monolith.drawio`](/content/15_Building_Microservices/03_Splitting_the_Monolith/diagrams/splitting-the-monolith.drawio), page 5.*

## Decomposition by layer: code first

A service has two layers to extract: its code and its data. Code first means moving the logic into a new service while it still reads and writes the monolith's database. This gives quick results: the new service can be deployed independently, and the team learns the pipeline and runtime. It is also the easier half, because code can be copied, tested and routed incrementally.

The danger is stopping there. A service that still uses the monolith's tables is coupled to the monolith's schema, so it is not yet independently deployable in any meaningful sense. Plan the data move from day one. A useful interim step is to give the new service access only through a view or a narrow set of tables, so its dependency on the shared schema is explicit and small. In interviews, say that code-first is fine as a first step, but always name how and when the data will follow, and what keeps the two from drifting.

```python
import sqlite3

monolith_db = sqlite3.connect(":memory:")
monolith_db.execute("create table invoice(id int, customer int, cents int, internal_notes text)")
monolith_db.execute("insert into invoice values (1, 7, 4200, 'manual fix')")
monolith_db.execute("create view invoice_api as select id, customer, cents from invoice")  # narrow interface

def invoicing_service_get(invoice_id):        # new service, still on the old database
    return monolith_db.execute("select * from invoice_api where id = ?", (invoice_id,)).fetchone()

print(invoicing_service_get(1))
# Output:
# (1, 7, 4200)
```

Extracting code first gives fast, low-risk progress, but the service stays coupled until its data moves too.

![Decomposition by layer: code first](/content/15_Building_Microservices/03_Splitting_the_Monolith/diagrams/splitting-the-monolith-6-decomposition-by-layer-code-first.png)

*Source: [`diagrams/splitting-the-monolith.drawio`](/content/15_Building_Microservices/03_Splitting_the_Monolith/diagrams/splitting-the-monolith.drawio), page 6.*

## Decomposition by layer: data first

Data first means separating the tables for the future service before moving any code. Inside the monolith, you move those tables into their own schema (or database) and change the monolith so that only one module accesses them, through a narrow interface. Joins and foreign keys into the rest of the schema have to be removed. Once that works, extracting the code is comparatively easy because the data is already independent.

This approach front-loads the hard part. It surfaces problems early: performance issues when a join becomes two queries, integrity checks the database used to enforce, and transactions that will no longer cover both sides. If the data cannot be separated cleanly, you learn that before investing in a new service. The cost is that the team sees no deployment benefit for a while. Data first suits cases where the data split is the main risk; code first suits cases where you need early wins. In interviews, mention both and explain which you would choose for the case at hand.

```python
import sqlite3

db = sqlite3.connect(":memory:")
db.execute("attach ':memory:' as billing")                   # separate schema for the future service
db.execute("create table main.customer(id int, name text)")
db.execute("create table billing.invoice(id int, customer_id int, cents int)")  # no FK across schemas
db.execute("insert into main.customer values (7, 'Kite GmbH')")
db.execute("insert into billing.invoice values (1, 7, 4200)")
inv = db.execute("select customer_id, cents from billing.invoice").fetchone()
name = db.execute("select name from main.customer where id = ?", (inv[0],)).fetchone()[0]
print(name, inv[1])                                          # two queries instead of a join
# Output:
# Kite GmbH 4200
```

Separating the data first tackles the hardest risks early and makes the later code extraction straightforward.

![Decomposition by layer: data first](/content/15_Building_Microservices/03_Splitting_the_Monolith/diagrams/splitting-the-monolith-7-decomposition-by-layer-data-first.png)

*Source: [`diagrams/splitting-the-monolith.drawio`](/content/15_Building_Microservices/03_Splitting_the_Monolith/diagrams/splitting-the-monolith.drawio), page 7.*

## Strangler fig pattern

The strangler fig pattern, named by Martin Fowler after a vine that slowly grows around a host tree, replaces a system bit by bit. You put an interception layer in front of the monolith, typically a reverse proxy or API gateway such as NGINX, Envoy or an AWS Application Load Balancer. Initially it forwards everything to the monolith. When a new service is ready, you change the routing so that requests for that functionality, for example `/invoices/*`, go to the new service. Callers do not notice.

The pattern works well because it is reversible: if the new service misbehaves, you change the route back. It also lets the monolith remain unchanged while you extract, which matters if the monolith is hard to modify or owned by another team. It works best when the functionality can be intercepted at the edge, such as HTTP endpoints or messages on a queue. Logic deep inside the monolith, called by other internal code, needs refactoring first. In interviews, describe the proxy, the routing rule, the rollback path and how you would migrate data alongside.

```python
routes = [("/invoices/", "invoicing-svc"), ("/", "monolith")]     # first match wins

def route(path):
    return next(target for prefix, target in routes if path.startswith(prefix))

print(route("/invoices/17"), route("/orders/3"))
routes.insert(0, ("/search", "search-svc"))                      # next extraction
print(route("/search?q=tea"))
# Output:
# invoicing-svc monolith
# search-svc
```

The strangler fig pattern routes traffic for extracted functionality to new services one slice at a time, with an easy route back.

![Strangler fig pattern](/content/15_Building_Microservices/03_Splitting_the_Monolith/diagrams/splitting-the-monolith-8-strangler-fig-pattern.png)

*Source: [`diagrams/splitting-the-monolith.drawio`](/content/15_Building_Microservices/03_Splitting_the_Monolith/diagrams/splitting-the-monolith.drawio), page 8.*

## Parallel run

In a parallel run you call both the old and the new implementation for the same input, use the old result as the answer, and compare the two in the background. Differences are logged and investigated. Once the new implementation matches for long enough, at enough volume, you switch the answer to the new one. GitHub popularized this for code refactoring with its open-source Scientist library, which runs a "control" and a "candidate" and publishes mismatches as metrics.

Parallel runs give high confidence for critical logic such as pricing, tax or payroll calculations, where unit tests cannot cover every real-world input. They cost extra compute and must be safe: the candidate must not have side effects such as sending emails or charging cards, so you either run it in a read-only mode or stub its outputs. Compare results with care, since timestamps, ordering and floating-point rounding produce noise. In interviews, propose a parallel run for high-risk computations and explain how you would avoid double side effects.

```python
def old_tax(cents): return round(cents * 0.19)
def new_tax(cents): return cents * 19 // 100          # integer maths, rounds down

mismatches = []
for amount in (1000, 1001, 1003, 2599):
    control, candidate = old_tax(amount), new_tax(amount)
    if control != candidate:
        mismatches.append((amount, control, candidate))
print(mismatches)                                      # callers still get the control result
# Output:
# [(1003, 191, 190), (2599, 494, 493)]
```

A parallel run calls old and new implementations side by side, serves the old answer, and records differences until the new one is proven.

![Parallel run](/content/15_Building_Microservices/03_Splitting_the_Monolith/diagrams/splitting-the-monolith-9-parallel-run.png)

*Source: [`diagrams/splitting-the-monolith.drawio`](/content/15_Building_Microservices/03_Splitting_the_Monolith/diagrams/splitting-the-monolith.drawio), page 9.*

## Feature toggles during migration

A feature toggle (feature flag) is a runtime switch that selects between code paths without a deployment. During a migration, a toggle in the monolith or proxy decides whether a request uses the old code or calls the new service. You can turn the new path on for internal users first, then 1% of customers, then everyone, and turn it off instantly if something breaks. Tools range from a config value to platforms such as LaunchDarkly, Unleash or Flagsmith, with OpenFeature as a vendor-neutral API.

Toggles pair well with the strangler fig pattern and with parallel runs. Their costs are code complexity and stale flags: every toggle doubles a code path, and forgotten toggles accumulate. Give each migration toggle an owner and a removal date, and delete the old path once the switch is complete. Percentage rollouts should be sticky, meaning the same user always gets the same path, usually by hashing a stable ID. In interviews, mention how you would roll back without a deploy and how you would clean up afterwards.

```python
import hashlib

def use_new_invoicing(user_id, percent):
    bucket = int(hashlib.sha256(user_id.encode()).hexdigest(), 16) % 100   # sticky per user
    return bucket < percent

users = [f"user-{i}" for i in range(1000)]
print(sum(use_new_invoicing(u, 10) for u in users), "of 1000 users on the new path")
print(use_new_invoicing("user-42", 10) == use_new_invoicing("user-42", 10))
# Output:
# 95 of 1000 users on the new path
# True
```

Feature toggles switch traffic between old and new code paths at runtime, enabling gradual rollout and instant rollback during a migration.

![Feature toggles during migration](/content/15_Building_Microservices/03_Splitting_the_Monolith/diagrams/splitting-the-monolith-10-feature-toggles-during-migration.png)

*Source: [`diagrams/splitting-the-monolith.drawio`](/content/15_Building_Microservices/03_Splitting_the_Monolith/diagrams/splitting-the-monolith.drawio), page 10.*

## Data decomposition: performance

When tables move into different services, a SQL join becomes a network call or a local copy. A report page that joined 500 invoices with their customers in one 5 ms query might now need a call to the invoicing service plus a call to the customer service. Done naively, one call per invoice (the N+1 problem), that is 501 calls and seconds of latency.

There are standard fixes. Batch lookups: fetch all needed customers in one request (`GET /customers?ids=...`). Keep a local read-only copy of the few fields you need, updated from the owner's events, which brings the join back at the cost of eventual consistency. Cache stable reference data. Or move the read path to a dedicated reporting or query store fed by events. Measure before and after: some joins really are on a hot path and justify a copy; many are not. In interviews, name the N+1 problem and at least two fixes, and say which trade-off each makes between freshness and speed.

```python
calls = 0
customers = {i: f"cust-{i}" for i in range(500)}
def get_customer(cid):
    global calls; calls += 1; return customers[cid]
def get_customers(ids):
    global calls; calls += 1; return {i: customers[i] for i in ids}

invoices = [(n, n % 500) for n in range(500)]
[get_customer(c) for _, c in invoices]; print("N+1:", calls + 1, "calls")
calls = 0; get_customers({c for _, c in invoices}); print("batched:", calls + 1, "calls")
# Output:
# N+1: 501 calls
# batched: 2 calls
```

Splitting data turns joins into network calls, so batch lookups, local copies, caches or a query store are needed to keep reads fast.

![Data decomposition: performance](/content/15_Building_Microservices/03_Splitting_the_Monolith/diagrams/splitting-the-monolith-11-data-decomposition-performance.png)

*Source: [`diagrams/splitting-the-monolith.drawio`](/content/15_Building_Microservices/03_Splitting_the_Monolith/diagrams/splitting-the-monolith.drawio), page 11.*

## Data decomposition: integrity

Inside one database, a foreign key guarantees that an invoice cannot refer to a customer that does not exist, and cascading deletes keep references clean. Once invoices and customers live in different services, the database cannot enforce that any more. A customer can be deleted while invoices still reference its ID.

You have several options. Do not delete: mark records as inactive (soft delete), which is often required anyway for audits and legal retention. Publish deletion events, and let dependent services decide what to do, such as keeping a tombstone with the minimal data they need. Have dependent services handle a missing reference gracefully, showing "unknown customer" rather than failing. For true business rules ("no deleting a customer with unpaid invoices"), the owning service asks the dependent service before deleting, which adds coupling, or the rule moves into a workflow. In interviews, say that integrity becomes an application concern after the split, and describe how each service behaves when a reference dangles.

```python
import sqlite3

customers = sqlite3.connect(":memory:")                  # customer service
invoices = sqlite3.connect(":memory:")                   # invoicing service: no FK possible
customers.execute("create table customer(id int, name text, deleted int default 0)")
customers.execute("insert into customer(id, name) values (7, 'Kite GmbH')")
invoices.execute("create table invoice(id int, customer_id int)")
invoices.execute("insert into invoice values (1, 7)")
customers.execute("update customer set deleted = 1 where id = 7")   # soft delete, row kept
row = customers.execute("select name, deleted from customer where id = 7").fetchone()
print(row if row else "unknown customer")
# Output:
# ('Kite GmbH', 1)
```

After a data split the database no longer enforces references, so services use soft deletes, deletion events and tolerant handling instead.

![Data decomposition: integrity](/content/15_Building_Microservices/03_Splitting_the_Monolith/diagrams/splitting-the-monolith-12-data-decomposition-integrity.png)

*Source: [`diagrams/splitting-the-monolith.drawio`](/content/15_Building_Microservices/03_Splitting_the_Monolith/diagrams/splitting-the-monolith.drawio), page 12.*

## Data decomposition: transactions

In the monolith, creating an invoice and reserving credit could happen in one database transaction: both commit or neither does. After the split, the two writes are in different databases, owned by different services, and no local transaction covers both. If the second step fails, the first has already committed.

Do not reach for distributed transactions such as two-phase commit across services; they are fragile and couple services tightly (topic 6 covers why). Instead, decide which steps can fail and how to undo them. Sagas break the operation into local transactions with compensating actions. The transactional outbox pattern writes a business change and an event in one local transaction, so a message relay can publish the event reliably. Sometimes the simplest fix is to keep both pieces of data in the same service. In an interview, when you propose splitting data, say which transactions you are breaking and how each will be handled; that is often the deciding factor for the boundary.

```python
import sqlite3

invoicing, credit = sqlite3.connect(":memory:"), sqlite3.connect(":memory:")
invoicing.execute("create table invoice(id int)")
credit.execute("create table reservation(invoice int, cents int check (cents <= 5000))")
with invoicing:
    invoicing.execute("insert into invoice values (1)")
try:
    with credit:
        credit.execute("insert into reservation values (1, 9000)")    # fails the check
except sqlite3.IntegrityError:
    pass
print(invoicing.execute("select count(*) from invoice").fetchone())   # first write remains
# Output:
# (1,)
```

Splitting data breaks transactions that spanned both sides, so each must be redesigned with sagas, outboxes, or by keeping the data together.

![Data decomposition: transactions](/content/15_Building_Microservices/03_Splitting_the_Monolith/diagrams/splitting-the-monolith-13-data-decomposition-transactions.png)

*Source: [`diagrams/splitting-the-monolith.drawio`](/content/15_Building_Microservices/03_Splitting_the_Monolith/diagrams/splitting-the-monolith.drawio), page 13.*

## Data decomposition: tooling

Splitting a database is a series of schema changes, and they must be repeatable and versioned like code. Migration tools such as Flyway and Liquibase (Java), Alembic (Python), Entity Framework Core migrations (.NET) or Rails migrations keep numbered scripts in version control and record which have run in a history table, so every environment converges on the same schema. Running migrations in the deployment pipeline means a schema change ships, and is reviewed, with the code that needs it.

For zero-downtime splits, use expand and contract. First expand: add the new table or column while keeping the old one, and write to both. Then migrate reads, backfill data, and verify. Finally contract: remove the old structure once nothing uses it. Each step is a separate, backward-compatible deployment. Tools such as gh-ost or pt-online-schema-change (MySQL) and careful `CREATE INDEX CONCURRENTLY` use (Postgres) help with large tables. In interviews, describe the expand-and-contract sequence and how you would verify that nobody still reads the old column before dropping it.

```python
import sqlite3

migrations = {1: "create table invoice(id int, customer text)",
              2: "alter table invoice add column customer_id int",          # expand
              3: "update invoice set customer_id = 7 where customer = 'Kite GmbH'"}
db = sqlite3.connect(":memory:")
db.execute("create table schema_history(version int)")
for version in sorted(migrations):
    if not db.execute("select 1 from schema_history where version = ?", (version,)).fetchone():
        db.execute(migrations[version])
        db.execute("insert into schema_history values (?)", (version,))
print(db.execute("select max(version) from schema_history").fetchone())
# Output:
# (3,)
```

Versioned migration tools and expand-and-contract steps make database splits repeatable, reviewable and free of downtime.

![Data decomposition: tooling](/content/15_Building_Microservices/03_Splitting_the_Monolith/diagrams/splitting-the-monolith-14-data-decomposition-tooling.png)

*Source: [`diagrams/splitting-the-monolith.drawio`](/content/15_Building_Microservices/03_Splitting_the_Monolith/diagrams/splitting-the-monolith.drawio), page 14.*

## Reporting databases

Reporting is often the last reason a monolith's database stays shared: analysts and BI tools query its tables directly. When the data spreads across services, give reporting its own store. Each service pushes the data that reports need into a reporting database with a schema designed for reporting, not a copy of its internal tables. The service owns that published schema and can change its internal tables freely.

The push can be done by the service itself (writing to the reporting store, or publishing events that a loader consumes), or by change data capture, where a tool such as Debezium reads the service database's write-ahead log and streams changes into Kafka and then into a warehouse such as BigQuery, Snowflake or a reporting Postgres. CDC is convenient but exposes internal table structure, so transform it into a stable shape before analysts depend on it. In summary, splitting a monolith is mostly about data: have a goal, move in small steps, use the strangler fig, parallel runs and toggles, and handle performance, integrity, transactions, tooling and reporting explicitly.

```python
import sqlite3

reporting = sqlite3.connect(":memory:")
reporting.execute("create table invoice_facts(invoice_id int, customer_id int, cents int, issued text)")

def on_invoice_issued(event):                   # invoicing service publishes; loader writes
    reporting.execute("insert into invoice_facts values (?, ?, ?, ?)",
                      (event["id"], event["customer"], event["cents"], event["issued"]))

for e in [{"id": 1, "customer": 7, "cents": 4200, "issued": "2026-11"},
          {"id": 2, "customer": 9, "cents": 800, "issued": "2026-11"}]:
    on_invoice_issued(e)
print(reporting.execute("select issued, sum(cents) from invoice_facts group by issued").fetchall())
# Output:
# [('2026-11', 5000)]
```

Give reporting its own database fed by services or by change data capture, with a published schema that services own and keep stable.

![Reporting databases](/content/15_Building_Microservices/03_Splitting_the_Monolith/diagrams/splitting-the-monolith-15-reporting-databases.png)

*Source: [`diagrams/splitting-the-monolith.drawio`](/content/15_Building_Microservices/03_Splitting_the_Monolith/diagrams/splitting-the-monolith.drawio), page 15.*
