# Splitting the Monolith — Drills

Answer each drill before reading its answer.

## Ask the first question

Your director says: "Our competitors use microservices. Plan our migration of the 400k-line Django monolith." What do you ask first, and what might change your plan?

**Answer**

Ask what problem the migration should solve and how success will be measured, for example lead time for changes, independent releases for a given team, or scaling one hot path. The answer may point to cheaper fixes: faster tests, a cache, a read replica, or module ownership inside the monolith. If a split is justified, the goal also decides what to extract first and when to stop. See [have a goal](#15_Building_Microservices/03_Splitting_the_Monolith/concepts/have-a-goal).

## Pick the first extraction

Candidates: `orders` (central, 30 tables, called by everything, high value), `pdf-export` (2 tables, called from 3 places, moderate value), `audit-log` (append-only, written by everything, low value). The team has never run a service in production. Which do you extract first?

**Answer**

`pdf-export`. It has real value, few dependencies and little data, so the team can learn pipelines, observability, data migration and on-call with low risk. `orders` is the biggest prize but the hardest; tackle it after a few successful extractions. `audit-log` is easy but brings little benefit toward most goals. See [what to split first](#15_Building_Microservices/03_Splitting_the_Monolith/concepts/what-to-split-first).

## Design the strangler route

You are extracting order tracking from a monolith served behind NGINX. Tracking is served at `/orders/{id}/tracking`; everything else under `/orders` stays in the monolith. Write the routing rule order and describe the rollback.

```python
routes = [("/orders/", "/tracking", "tracking-svc"), ("/", "", "monolith")]
def route(path):
    return next(t for prefix, suffix, t in routes if path.startswith(prefix) and path.endswith(suffix))
print(route("/orders/9/tracking"), route("/orders/9"))
# Output:
# tracking-svc monolith
```

**Answer**

Put the specific rule first: paths that start with `/orders/` and end with `/tracking` go to the new service, then the catch-all goes to the monolith. In NGINX that is a regex `location ~ ^/orders/[^/]+/tracking$` before the generic `location /`. Rollback is a config change that removes the specific rule, with no code deploy. See [strangler fig pattern](#15_Building_Microservices/03_Splitting_the_Monolith/concepts/strangler-fig-pattern).

## Spot the parallel-run hazard

A team runs the new `refunds` service in parallel with the monolith's refund code for every request, compares results, and serves the monolith's answer. After a day, customers complain about being refunded twice. What went wrong and how should the run be set up?

**Answer**

The candidate had side effects: it actually issued refunds to the payment provider, so each refund happened twice. In a parallel run the candidate must be side-effect free: run it in a dry-run mode that computes the refund without calling the provider, or point it at a stub, and compare the computed amounts. See [parallel run](#15_Building_Microservices/03_Splitting_the_Monolith/concepts/parallel-run).

## Fix the N+1 page

After extracting `customers`, the invoice list page takes 4 seconds. The code calls `GET /customers/{id}` for each of 300 invoices. Give two fixes and their trade-offs.

**Answer**

(1) Add a batch endpoint (`GET /customers?ids=1,2,3`) and call it once: always fresh data, one extra round trip. (2) Keep a local read-only copy of customer name and VAT ID in the invoicing service, updated from `CustomerUpdated` events: no extra call on the hot path, but the data is eventually consistent and the copy must be maintained. Caching the per-customer calls is a third option. See [data decomposition: performance](#15_Building_Microservices/03_Splitting_the_Monolith/concepts/data-decomposition-performance).

## The broken transaction

In the monolith, "approve loan" inserts a loan and decrements the branch's lending budget in one transaction. You are splitting `loans` and `budgets` into separate services. A colleague proposes XA two-phase commit across the two databases. What do you propose instead?

**Answer**

Avoid two-phase commit across services. Either keep loans and budgets in one service if they are tightly bound, or model approval as a saga: reserve budget first (a local transaction in `budgets`), then create the loan; if loan creation fails, release the reservation as a compensating action. Use an outbox in each service so the events that drive the saga are published reliably. See [data decomposition: transactions](#15_Building_Microservices/03_Splitting_the_Monolith/concepts/data-decomposition-transactions).

## Order the migration steps

You must move `customer.address` (a text column) into a new `address` table without downtime. Put these steps in order: (a) drop the old column; (b) create the new table; (c) switch reads to the new table; (d) write to both; (e) backfill existing rows; (f) confirm nothing reads the old column.

**Answer**

b, d, e, c, f, a. Expand (create the table and dual-write), backfill, move readers, verify there are no readers left (query logs, code search, metrics), then contract. Each step is a separate, backward-compatible deployment managed by a migration tool such as Flyway or Alembic. See [data decomposition: tooling](#15_Building_Microservices/03_Splitting_the_Monolith/concepts/data-decomposition-tooling).

## Keep the analysts working

The BI team's dashboards query the monolith's `orders` tables directly. Orders is being extracted into a service with its own database, and the team wants to change the schema. How do you keep dashboards working without re-creating a shared database?

**Answer**

Create a reporting database with a schema designed for reporting, and have the orders service publish into it, either by writing events that a loader consumes or by change data capture (for example Debezium into Kafka, then a transform into the warehouse). The orders team owns the published reporting schema and keeps it stable while changing its internal tables freely. See [reporting databases](#15_Building_Microservices/03_Splitting_the_Monolith/concepts/reporting-databases).
