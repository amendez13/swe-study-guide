# Scaling — Drills

Answer each drill before reading its answer.

## Name the axis

Which scaling axis is each change? (a) moving PostgreSQL from 16 to 64 vCPUs; (b) running 12 copies of the `thumbnails` worker on one queue; (c) storing EU customers in one cluster and US customers in another; (d) extracting `search` from the monolith onto its own OpenSearch-backed service.

**Answer**

(a) Vertical scaling. (b) Horizontal duplication (competing consumers). (c) Data partitioning, by region. (d) Functional decomposition. Each relieves a different bottleneck: per-node capacity, request or job load, data volume and write load, and uneven needs per function. See [the four axes of scaling](#15_Building_Microservices/13_Scaling/concepts/the-four-axes-of-scaling).

## Where did the bottleneck go?

`orders` was CPU-bound at 4 copies. The team scaled it to 20 copies; throughput rose by only 20%, and p99 latency doubled. Each copy has a connection pool of 25. What is the likely new bottleneck and what do you do?

```python
print("database connections:", 4 * 25, "->", 20 * 25)
# Output:
# database connections: 100 -> 500
```

**Answer**

The shared database: 500 connections (above PostgreSQL's default `max_connections` of 100, so the limit was probably raised or connections are being refused) and much more concurrent load on one primary. Add a connection pooler such as PgBouncer, shrink per-copy pools, move read-heavy queries to replicas or a cache, and profile slow queries; consider vertical scaling or partitioning if writes are the limit. See [horizontal duplication](#15_Building_Microservices/13_Scaling/concepts/horizontal-duplication).

## Choose a partition key

A multi-tenant analytics SaaS stores events. Queries almost always filter by tenant and time range. One tenant produces 40% of all events. Propose a partition key and handle the big tenant.

**Answer**

Partition by tenant ID so most queries hit one partition, and split very large tenants further by a secondary key such as time bucket (tenant plus month) or a fixed sub-shard count, so the 40% tenant is spread over several partitions. Monitor partition sizes and request rates to catch new hot tenants. Cross-tenant reports go to a separate analytical store. See [data partitioning](#15_Building_Microservices/13_Scaling/concepts/data-partitioning).

## Is CQRS worth it here?

Two cases: (a) an internal admin CRUD app with 50 users; (b) a trading platform where order writes need strict validation and the market-data screens serve 20,000 reads per second with very different shapes. Where would you use CQRS or event sourcing?

**Answer**

(a) No: one model and one database are simpler, and eventual consistency would only confuse users. (b) Yes: separate the validated write model from read projections (in-memory or a fast store) shaped for each screen, and consider event sourcing for the order book's audit trail. Accept and design for the read side being slightly behind. See [CQRS and event sourcing](#15_Building_Microservices/13_Scaling/concepts/cqrs-and-event-sourcing).

## Add up the staleness

A price passes through a service-side Redis cache (TTL 10 min), a CDN (TTL 5 min) and the browser (`max-age=300`). Marketing changes a price for a flash sale. What is the worst case before every customer sees it, and how would you reduce it?

**Answer**

About 20 minutes (10 + 5 + 5). Reduce the number of layers that cache prices (the golden rule), shorten TTLs for price data, invalidate Redis and purge the CDN on a `PriceChanged` event, and send `Cache-Control: no-cache` with an ETag to browsers so they revalidate each time cheaply. See [the golden rule of caching, freshness and optimization](#15_Building_Microservices/13_Scaling/concepts/the-golden-rule-of-caching-freshness-and-optimization) and [invalidation: notifications, write-through and write-behind](#15_Building_Microservices/13_Scaling/concepts/invalidation-notifications-write-through-and-write-behind).

## Spot the leak

After enabling CDN caching for `GET /account`, a customer reports seeing another person's name and address. What went wrong, and how do you fix and prevent it?

**Answer**

A personalized response was stored in a shared cache under a key that did not include the user, so later visitors received it. Purge the CDN immediately, mark personalized responses `Cache-Control: private, no-store`, cache only public resources at the CDN, and review which request inputs (cookies, headers) affect each response so they are either part of the cache key or the response is not cached. Treat it as a data breach and follow the incident process. See [cache poisoning](#15_Building_Microservices/13_Scaling/concepts/cache-poisoning).

## Tune the autoscaler

An HPA scales `checkout` on CPU with target 60%, min 1, max 100. During a sale, checkout scaled to 80 pods, the database hit its connection limit and everything failed. Overnight it runs one pod, and a zone failure took it down. Fix the configuration.

**Answer**

Set min replicas to at least 2 (better 3, spread across zones with topology spread constraints). Set max replicas from the downstream limit: if the database allows 400 connections and each pod uses 10, cap well below 40 or add a connection pooler. Consider scaling on requests per second or latency rather than CPU, and add scheduled pre-scaling before known sales, since reactive scaling lags. See [autoscaling](#15_Building_Microservices/13_Scaling/concepts/autoscaling).

## When to start the slow step

Traffic grows 10% a month from 2,000 requests per second; the database tops out around 6,000. Partitioning the database will take four months. When must the work start if you want to finish before reaching 80% of capacity?

```python
load, month = 2000, 0
while load < 6000 * 0.8:
    load *= 1.10; month += 1
print(month, "months to 80%; start by month", month - 4)
# Output:
# 10 months to 80%; start by month 6
```

**Answer**

Load reaches 80% of capacity in about 10 months, so the four-month partitioning project must start by month 6 at the latest; in practice start earlier to leave slack. Meanwhile, cheaper steps (vertical scaling, read replicas, caching) can buy time. See [start small](#15_Building_Microservices/13_Scaling/concepts/start-small).
