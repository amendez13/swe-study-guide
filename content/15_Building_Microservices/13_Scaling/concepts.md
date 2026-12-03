# Scaling

## The four axes of scaling

Scaling means handling more load, more data or more users, or handling the same load more cheaply or with less latency. There are four broad ways to do it, and naming them helps you choose deliberately. Vertical scaling uses a bigger machine. Horizontal duplication runs more identical copies of a component behind a load balancer. Data partitioning splits data and load by some key, such as customer or region, so each copy handles a subset. Functional decomposition splits a system by function, so each part can be scaled on its own; that is what extracting a microservice does.

These overlap with the classic "scale cube" from the book *The Art of Scalability* (Abbott and Fisher), which uses three axes: cloning, splitting by function and splitting by data. Each axis solves different problems. Duplication helps with request load on stateless code, partitioning helps with data volume and write load, decomposition helps when parts have different needs. Before scaling, find the actual bottleneck with measurements (CPU, memory, I/O, locks, a downstream dependency); scaling the wrong component wastes money. In interviews, name the axis you are using and the bottleneck it relieves.

```text
axis                      what grows               relieves                    main limit
------------------------  -----------------------  --------------------------  ---------------------------
vertical                  one bigger machine       CPU, memory, disk per node  largest machine, one failure domain
horizontal duplication    more identical copies    request load                shared state, the database
data partitioning         copies own data subsets  data volume, write load     cross-partition queries, hot keys
functional decomposition  separate services        uneven needs per function   distributed-system costs
```

Scale along four axes (bigger machines, more copies, partitioned data or split functions), choosing the one that relieves the bottleneck you measured.

![The four axes of scaling](/content/15_Building_Microservices/13_Scaling/diagrams/scaling-1-the-four-axes-of-scaling.png)

*Source: [`diagrams/scaling.drawio`](/content/15_Building_Microservices/13_Scaling/diagrams/scaling.drawio), page 1.*

## Vertical scaling

Vertical scaling means moving to a bigger machine: more CPU cores, more memory, faster disks. In the cloud it is often a configuration change and a restart, such as moving a database from 8 to 32 vCPUs. Its key benefits are simplicity and speed: no code changes, no new failure modes, and it works for software that cannot easily be distributed, such as a single-primary relational database. It can also buy time while a better long-term design is built.

Its limitations are clear. There is a largest machine, and costs rise steeply near the top. Software may not use extra cores well: a single-threaded process gets nothing from them, and lock contention can limit gains (Amdahl's law). A bigger machine is still one failure domain, so it does nothing for availability, and resizing may need downtime. Modern hardware is large, though: cloud instances with hundreds of vCPUs and terabytes of memory exist, and a single PostgreSQL server on such hardware handles a lot. In interviews, mention vertical scaling as the first, cheapest step for databases, and state its ceiling.

```python
def speedup(cores, parallel_fraction):           # Amdahl's law
    return 1 / ((1 - parallel_fraction) + parallel_fraction / cores)

for cores in (8, 32, 128):
    print(f"{cores:>3} cores: {speedup(cores, 0.95):.1f}x faster than 1 core")
# Output:
#   8 cores: 5.9x faster than 1 core
#  32 cores: 12.5x faster than 1 core
# 128 cores: 17.4x faster than 1 core
```

Vertical scaling is simple and code-free but limited by the largest machine, by how parallel the software is, and by being a single failure domain.

![Vertical scaling](/content/15_Building_Microservices/13_Scaling/diagrams/scaling-2-vertical-scaling.png)

*Source: [`diagrams/scaling.drawio`](/content/15_Building_Microservices/13_Scaling/diagrams/scaling.drawio), page 2.*

## Horizontal duplication

Horizontal duplication runs several identical copies of a component and spreads work among them. For request-driven services, a load balancer (AWS ALB, NGINX, Envoy, a Kubernetes Service) distributes requests. For message-driven work, several consumers read from the same queue (competing consumers). Copies must be interchangeable, so state lives outside the process: sessions in Redis or in signed tokens, files in object storage, data in a database.

The benefits are straightforward scaling for stateless services, more redundancy and rolling deployments. Its limits come from what the copies share. The database behind 40 copies of a service still has one primary, so duplication of the service often moves the bottleneck to the database, where you then need read replicas, caching or partitioning. Load balancers themselves need to be redundant. Some work does not split across copies, such as a scheduled job that must run once, which needs leader election or a lock. In interviews, show how state is externalized and where the next bottleneck appears after you add copies.

```python
from itertools import cycle

instances = cycle(["orders-1", "orders-2", "orders-3"])
requests = [f"req-{i}" for i in range(6)]
assignment = {r: next(instances) for r in requests}       # round robin; any copy can serve any request
print(assignment)
print("db connections:", 3 * 20, "from 3 copies x pool of 20")
# Output:
# {'req-0': 'orders-1', 'req-1': 'orders-2', 'req-2': 'orders-3', 'req-3': 'orders-1', 'req-4': 'orders-2', 'req-5': 'orders-3'}
# db connections: 60 from 3 copies x pool of 20
```

Horizontal duplication scales stateless work by adding interchangeable copies, but shared state, usually the database, becomes the next bottleneck.

![Horizontal duplication](/content/15_Building_Microservices/13_Scaling/diagrams/scaling-3-horizontal-duplication.png)

*Source: [`diagrams/scaling.drawio`](/content/15_Building_Microservices/13_Scaling/diagrams/scaling.drawio), page 3.*

## Data partitioning

Data partitioning, also called sharding, splits data and its load across several nodes by a partition key, so each node holds and serves a subset. A multi-tenant SaaS product might put each customer's data on one of 16 database shards based on a hash of the tenant ID; a global service might partition by region. Routing logic, in the application, a proxy or the database itself, sends each request to the right partition. Citus for PostgreSQL, Vitess for MySQL, and natively partitioned stores such as Cassandra, DynamoDB and MongoDB do this.

Partitioning scales writes and data volume, which duplication cannot, and can isolate tenants from each other. Its limitations: queries that span partitions (reports across all customers) become expensive or need a separate store; transactions across partitions are hard; choosing a bad key creates hot partitions, for example one huge tenant or a sequential key that sends all new writes to one shard; and rebalancing when you add partitions needs care, which is why consistent hashing or many small virtual partitions are used. It does not improve robustness by itself, since each partition still needs replicas. In interviews, justify the partition key with access patterns and name the hot-key risk. See [data partitioning and consistent hashing](#09_System_Design_Interview/08_Data_Partitioning_and_Consistent_Hashing/concepts/consistent-hashing) for depth.

```python
import zlib
from collections import Counter

def shard_for(tenant_id, shards=4):
    return zlib.crc32(tenant_id.encode()) % shards

tenants = [f"tenant-{i}" for i in range(1000)]
print(sorted(Counter(shard_for(t) for t in tenants).values()))
requests = Counter({**{t: 100 for t in tenants[:20]}, "tenant-7": 90_000})   # one hot tenant
print("hot shard:", shard_for("tenant-7"), "serves", requests["tenant-7"], "requests from one tenant")
# Output:
# [249, 249, 251, 251]
# hot shard: 2 serves 90000 requests from one tenant
```

Data partitioning spreads data and writes across nodes by a key, at the cost of cross-partition queries, harder transactions and the risk of hot keys.

![Data partitioning](/content/15_Building_Microservices/13_Scaling/diagrams/scaling-4-data-partitioning.png)

*Source: [`diagrams/scaling.drawio`](/content/15_Building_Microservices/13_Scaling/diagrams/scaling.drawio), page 4.*

## Functional decomposition

Functional decomposition splits a system by function so each part can be scaled, deployed and tuned separately. Extracting the search feature of a shop into its own service lets you run 30 search instances on CPU-optimized machines with an Elasticsearch or OpenSearch cluster behind them, while the account pages run on 3 small instances. It is the axis microservices are built on, and it lets each part pick the best technology for its load: a cache-heavy read path, a write-optimized store, a GPU pool for a model.

Its benefits are targeted scaling, independent technology choices and isolation of load: a spike in search does not slow checkout. Its limitations are the costs of distribution covered throughout this course: network calls, data consistency, operational overhead and organizational change. It is also the slowest axis to apply, since extracting a service takes weeks or months, while adding copies takes minutes. So use it when parts have clearly different scaling needs, and use the other axes for quick relief. In interviews, explain why you would decompose for scaling only after cheaper axes stop working, unless there are other reasons, such as team autonomy, to split.

```python
load = {"search": 9000, "catalog": 1500, "accounts": 120}           # requests per second
capacity = {"search": 300, "catalog": 500, "accounts": 200}         # per instance
monolith_instances = max(-(-load[s] // capacity[s]) for s in load)  # every copy runs everything
split = {s: max(2, -(-load[s] // capacity[s])) for s in load}
print("monolith copies:", monolith_instances, "each sized for all functions")
print("decomposed:", split)
# Output:
# monolith copies: 30 each sized for all functions
# decomposed: {'search': 30, 'catalog': 3, 'accounts': 2}
```

Functional decomposition lets each function scale and use technology to suit its own load, but it is the slowest and most expensive axis to apply.

![Functional decomposition](/content/15_Building_Microservices/13_Scaling/diagrams/scaling-5-functional-decomposition.png)

*Source: [`diagrams/scaling.drawio`](/content/15_Building_Microservices/13_Scaling/diagrams/scaling.drawio), page 5.*

## Combining models

Real systems combine the axes. A typical evolution: an orders service is extracted from the monolith (functional decomposition); it runs as 10 copies behind a load balancer (horizontal duplication); its database moves to a bigger instance (vertical); later, orders are sharded by customer ID across 8 database clusters (partitioning), each with replicas (duplication again). Each step targeted a different bottleneck.

Combining also means applying different axes to different parts. Reads might be scaled with replicas and caches while writes are partitioned. A queue-based worker pool might be duplicated freely while its database is vertically scaled. The mistake to avoid is applying one axis everywhere because it is fashionable, for instance sharding every service's database from day one. Each axis adds operational cost, so add them in response to measured need. In interviews, walk through how a design would evolve as load grows by 10x and then 100x, naming which axis you add at each stage and why. Interviewers value this kind of staged reasoning more than a final architecture drawn all at once.

```text
load    orders service                         orders database
------  -------------------------------------  ---------------------------------------
1x      part of monolith, 2 copies             db.m6g.large, 1 replica
10x     extracted service, 8 copies            db.r6g.4xlarge (vertical), 2 read replicas
100x    40 copies, autoscaled                  8 shards by customer_id, 2 replicas each
```

Combine scaling axes, applying each one to the part and the bottleneck it fits, and add them step by step as measured load grows.

![Combining models](/content/15_Building_Microservices/13_Scaling/diagrams/scaling-6-combining-models.png)

*Source: [`diagrams/scaling.drawio`](/content/15_Building_Microservices/13_Scaling/diagrams/scaling.drawio), page 6.*

## Start small

Premature optimization applies to architecture too. Designing for 100 times today's load usually means building complexity you do not need, in places that turn out not to matter, while the real bottleneck appears somewhere else. Systems that grow tend to be redesigned several times anyway, because the shape of the load changes along with its size.

So start with the simplest thing that meets current needs with reasonable headroom, measure, and scale where the data says. Load-test to find the first bottleneck before customers find it. Keep the design easy to change: stateless services, clear data ownership and good observability make later scaling much easier than any upfront cleverness. Know your growth estimates and the lead time of each scaling step: adding instances takes minutes, a database migration takes weeks, re-partitioning can take months, so start the slow steps well before they are needed. In interviews, avoid starting with sharding, caching layers and multiple regions for a system with a few thousand users; show the simple design, then explain the triggers that would make you add each piece.

```python
current_rps, growth_per_month, capacity_rps = 400, 0.15, 1200
months, load = 0, current_rps
while load < capacity_rps * 0.7:                      # act at 70% of capacity
    load *= 1 + growth_per_month
    months += 1
print(f"~{months} months until 70% of capacity; a 3-month migration must start by month {months - 3}")
# Output:
# ~6 months until 70% of capacity; a 3-month migration must start by month 3
```

Start with a simple design, measure, and scale where the data shows a need, starting slow changes early enough to finish before they are required.

![Start small](/content/15_Building_Microservices/13_Scaling/diagrams/scaling-7-start-small.png)

*Source: [`diagrams/scaling.drawio`](/content/15_Building_Microservices/13_Scaling/diagrams/scaling.drawio), page 7.*

## CQRS and event sourcing

Command Query Responsibility Segregation (CQRS) separates the model that handles writes (commands) from the model or models that serve reads (queries). The write side enforces business rules on a normalized store; the read side keeps projections shaped for each query, perhaps a denormalized table, a search index or a cache, updated from the write side's changes, typically through events. Reads and writes can then be scaled, stored and optimized independently: 50 read replicas or an Elasticsearch cluster for queries, one consistent store for writes.

Event sourcing stores the state of an entity as the sequence of events that changed it ("AccountOpened", "MoneyDeposited") rather than as the current value, and derives current state by replaying them. It gives a complete audit trail and makes it easy to build new projections later. Both patterns add complexity: read models are eventually consistent, projections must be rebuilt and versioned, and event schemas live forever. Use them where reads and writes have very different shapes or loads, or where a full history is valuable, as in ledgers, not as defaults. In interviews, explain the eventual consistency of read models. See [CDC versus event sourcing](#14_Designing_Data_Intensive_Applications/12_Stream_Processing/concepts/cdc-versus-event-sourcing).

```python
events = [("acc-1", "opened", 0), ("acc-1", "deposited", 500), ("acc-1", "withdrew", 120), ("acc-1", "deposited", 40)]

def balance(stream):                               # event sourcing: state is a fold over events
    total = 0
    for _, kind, amount in stream:
        total += amount if kind == "deposited" else -amount if kind == "withdrew" else 0
    return total

read_model = {"acc-1": balance(events)}            # CQRS: a projection shaped for queries
print(read_model, "events kept:", len(events))
# Output:
# {'acc-1': 420} events kept: 4
```

CQRS separates write and read models so each can scale and be shaped independently, and event sourcing stores history as events, both at the cost of eventual consistency and complexity.

![CQRS and event sourcing](/content/15_Building_Microservices/13_Scaling/diagrams/scaling-8-cqrs-and-event-sourcing.png)

*Source: [`diagrams/scaling.drawio`](/content/15_Building_Microservices/13_Scaling/diagrams/scaling.drawio), page 8.*

## Why cache: performance, scale and robustness

A cache stores the result of an earlier operation so later requests can reuse it instead of recomputing or refetching. Caches help in three ways. Performance: serving a product page from Redis in 1 ms instead of assembling it from three services in 80 ms improves latency. Scale: if 95% of reads are served from cache, the origin handles one twentieth of the load, so a cache can postpone expensive scaling of a database or service. Robustness: a cache can keep serving slightly stale data while the origin is down, which is the idea behind `stale-if-error` in HTTP caching and serving last-known-good values from a client-side cache.

Caches also add problems: stale data, invalidation logic, extra infrastructure to run, cold starts after a cache restart (when all requests hit the origin at once), and subtle bugs when cached data is wrong. Measure the hit ratio, latency with and without cache, and origin load, to know whether a cache is paying for itself. In interviews, state which of the three goals a cache serves and what staleness the business accepts. See [when caching helps](#09_System_Design_Interview/05_Caching/concepts/when-caching-helps).

```python
def effective_latency(hit_ratio, cache_ms=1, origin_ms=80):
    return hit_ratio * cache_ms + (1 - hit_ratio) * origin_ms

for hit in (0.0, 0.8, 0.95, 0.99):
    print(f"hit ratio {hit:.0%}: {effective_latency(hit):5.1f} ms average, origin load {1 - hit:.0%}")
# Output:
# hit ratio 0%:  80.0 ms average, origin load 100%
# hit ratio 80%:  16.8 ms average, origin load 20%
# hit ratio 95%:   5.0 ms average, origin load 5%
# hit ratio 99%:   1.8 ms average, origin load 1%
```

Caching improves latency, reduces origin load and can serve stale data during outages, and its value depends on the hit ratio and the staleness you can accept.

![Why cache: performance, scale and robustness](/content/15_Building_Microservices/13_Scaling/diagrams/scaling-9-why-cache-performance-scale-and-robustness.png)

*Source: [`diagrams/scaling.drawio`](/content/15_Building_Microservices/13_Scaling/diagrams/scaling.drawio), page 9.*

## Where to cache

Client-side caching stores results in the caller: a browser cache, a mobile app's local store, or an in-memory cache inside a calling service. It removes the network call entirely and keeps working when the origin is down, but each client has its own copy, so invalidation is harder and clients may disagree about the current value. HTTP caching headers (`Cache-Control: max-age`) let the server control how clients cache.

Server-side caching sits at or near the origin: a Redis or Memcached cluster used by a service, a reverse proxy cache such as Varnish or NGINX, or a CDN such as Cloudflare, Fastly or CloudFront in front of an API. The owner controls it, so invalidation is easier and all clients see the same cached value, but clients still make a network call. A request cache stores the final answer to a whole request (the rendered response for `GET /products/A1`), which saves the most work but is the most specific: any change to an input invalidates it. Multi-layer caching combines these, and each layer adds staleness. In interviews, say where each cache sits and who controls invalidation. See [cache tier placement](#09_System_Design_Interview/05_Caching/concepts/cache-tier-placement).

```text
location              examples                         removes network hop?  invalidation control
--------------------  -------------------------------  --------------------  --------------------
client (browser/app)  HTTP cache, local storage        yes                   weak (headers only)
client (calling svc)  in-process LRU, Caffeine         yes                   caller's own TTL
server-side           Redis, Varnish, CDN              no (shorter hop)      owner controls
request (full answer) cached HTTP response at edge     depends               coarse
```

Cache in clients to remove calls, on the server side to keep control, or whole responses to save the most work, knowing each layer adds staleness.

![Where to cache](/content/15_Building_Microservices/13_Scaling/diagrams/scaling-10-where-to-cache.png)

*Source: [`diagrams/scaling.drawio`](/content/15_Building_Microservices/13_Scaling/diagrams/scaling.drawio), page 10.*

## Invalidation: TTL and conditional GETs

The simplest invalidation is a time to live (TTL): each entry expires after a fixed time, say 60 seconds, after which the next request fetches a fresh copy. It needs no coordination and bounds staleness, but you must pick a value: too short and the hit ratio falls, too long and users see old data. HTTP expresses it with `Cache-Control: max-age=60`. Add random jitter to TTLs, or refresh early, so many entries do not expire at once and stampede the origin.

Conditional GETs make revalidation cheap. The server sends an `ETag` (a version identifier) or `Last-Modified` with a response. When the cached copy's TTL expires, the client sends `If-None-Match` with the ETag; if nothing changed, the server returns `304 Not Modified` with no body, so the client keeps using its copy. That saves bandwidth and serialization, though not the round trip, and the server must still compute or look up the ETag cheaply, for example from a version column. In interviews, pair TTLs with conditional requests for data that changes rarely but must not be stale for long.

```python
import time

class TTLCache:
    def __init__(self, ttl_s): self.ttl, self.data = ttl_s, {}
    def get(self, key, loader, now):
        hit = self.data.get(key)
        if hit and now - hit[1] < self.ttl:
            return hit[0], "hit"
        value = loader(key); self.data[key] = (value, now); return value, "miss"

cache, t0 = TTLCache(60), time.time()
load = lambda k: f"price of {k}"
print(cache.get("A1", load, t0)[1], cache.get("A1", load, t0 + 30)[1], cache.get("A1", load, t0 + 61)[1])
# Output:
# miss hit miss
```

TTLs bound staleness with no coordination, and conditional GETs with ETags make revalidation cheap when data has not changed.

![Invalidation: TTL and conditional GETs](/content/15_Building_Microservices/13_Scaling/diagrams/scaling-11-invalidation-ttl-and-conditional-gets.png)

*Source: [`diagrams/scaling.drawio`](/content/15_Building_Microservices/13_Scaling/diagrams/scaling.drawio), page 11.*

## Invalidation: notifications, write-through and write-behind

Notification-based invalidation reacts to changes as they happen. When the owner of the data changes it, it publishes an event (`PriceChanged`), and caches holding that key evict or update it. Staleness drops to the event delivery delay, often under a second, but you need reliable event delivery: a lost event means a stale entry that lives until its TTL, so keep a TTL as a safety net.

Write-through caching updates the cache as part of every write: the service writes to the database and then to the cache, so reads after a write see the new value. It suits read-after-write needs but adds latency to writes, and a failure between the two writes leaves them out of step. Write-behind (write-back) writes to the cache first and flushes to the database asynchronously, in batches. It makes writes very fast and absorbs bursts, but risks losing data if the cache fails before flushing, so it suits data such as counters or analytics rather than orders or payments. In interviews, match the strategy to the data's tolerance for staleness and loss. See [read-through and write-through](#09_System_Design_Interview/05_Caching/concepts/read-through-and-write-through) and [write-behind](#09_System_Design_Interview/05_Caching/concepts/write-behind-write-back).

```python
db, cache, pending = {}, {}, []

def write_through(key, value):
    db[key] = value; cache[key] = value             # both updated on the write path

def write_behind(key, value):
    cache[key] = value; pending.append((key, value)) # database updated later in a batch

write_through("price:A1", 1299)
write_behind("views:A1", 51)
print(db, cache, "pending flush:", pending)
# Output:
# {'price:A1': 1299} {'price:A1': 1299, 'views:A1': 51} pending flush: [('views:A1', 51)]
```

Notification-based invalidation cuts staleness to the event delay, write-through keeps cache and store in step on writes, and write-behind trades durability for write speed.

![Invalidation: notifications, write-through and write-behind](/content/15_Building_Microservices/13_Scaling/diagrams/scaling-12-invalidation-notifications-write-through-and.png)

*Source: [`diagrams/scaling.drawio`](/content/15_Building_Microservices/13_Scaling/diagrams/scaling.drawio), page 12.*

## The golden rule of caching, freshness and optimization

The golden rule: cache in as few places as possible. Every cache layer adds potential staleness, and the layers add up: a CDN with a 5-minute TTL in front of a service cache with a 5-minute TTL in front of a client cache with a 5-minute TTL can serve data up to 15 minutes old, and debugging which layer holds the stale copy is painful. Start with one well-placed cache, usually closest to the origin or at the point that saves the most work, and add another only when measurements justify it.

The broader trade-off is freshness versus optimization. A cache is an optimization that deliberately serves data that might be out of date. That is fine when the business accepts it (a product description an hour old) and harmful when it does not (an account balance, stock for the last item, permissions). Ask the product owner how stale each kind of data may be, write that down, and design TTLs and invalidation from the answer. Also make it possible to bypass or flush caches during incidents. In interviews, add up worst-case staleness across layers.

```python
layers = {"CDN": 300, "service Redis": 300, "browser": 300}     # TTLs in seconds
worst_case = sum(layers.values())
print(f"worst-case staleness: {worst_case // 60} minutes across {len(layers)} layers")
print("one layer:", layers["service Redis"] // 60, "minutes")
# Output:
# worst-case staleness: 15 minutes across 3 layers
# one layer: 5 minutes
```

Cache in as few places as possible, because staleness adds up across layers, and set freshness limits per kind of data with the business.

![The golden rule of caching, freshness and optimization](/content/15_Building_Microservices/13_Scaling/diagrams/scaling-13-the-golden-rule-of-caching-freshness-and.png)

*Source: [`diagrams/scaling.drawio`](/content/15_Building_Microservices/13_Scaling/diagrams/scaling.drawio), page 13.*

## Cache poisoning

Caches amplify mistakes. If a wrong response gets into a shared cache, every user receives it until it expires or is purged, and if it was cached with a long lifetime in clients you do not control, such as browsers or third-party proxies, you may not be able to purge it at all. Common causes include caching error pages or empty results as if they were valid, sending long `max-age` values by accident (a configuration default applied to all responses), and caching personalized responses in a shared cache, which leaks one user's data to others.

Web cache poisoning is the deliberate version. If a response depends on a request header that is not part of the cache key, an attacker can send a crafted header (for example a forged `X-Forwarded-Host`), get a malicious response cached under a normal URL, and have it served to everyone. Security researchers have documented this against real CDNs. Defenses: make every input that affects the response part of the cache key (or strip it), mark personalized responses `Cache-Control: private` or `no-store`, never cache errors with long TTLs, keep TTLs short where you cannot purge, and know how to purge every layer quickly. In interviews, treat cache configuration as security-relevant.

```python
cache = {}
def handler(path, headers):
    host = headers.get("X-Forwarded-Host", "shop.example.com")
    return f'<script src="https://{host}/app.js">'

def cached_get(path, headers, key_headers=()):
    key = (path, tuple(headers.get(h) for h in key_headers))
    cache.setdefault(key, handler(path, headers))
    return cache[key]

cached_get("/home", {"X-Forwarded-Host": "evil.example"})          # attacker primes the cache
print(cached_get("/home", {}))                                       # victim gets the poisoned page
# Output:
# <script src="https://evil.example/app.js">
```

Shared caches spread any wrong or malicious response to everyone, so key on every input that affects the response, keep personal data out, and be able to purge fast.

![Cache poisoning](/content/15_Building_Microservices/13_Scaling/diagrams/scaling-14-cache-poisoning.png)

*Source: [`diagrams/scaling.drawio`](/content/15_Building_Microservices/13_Scaling/diagrams/scaling.drawio), page 14.*

## Autoscaling

Autoscaling adjusts the number of instances to the load automatically. Reactive autoscaling watches a metric and adds or removes instances to keep it near a target: Kubernetes' Horizontal Pod Autoscaler computes the desired replicas as current replicas times current metric divided by target, for metrics such as CPU or requests per second; KEDA scales on queue length or other event sources, including scaling to zero; cloud auto scaling groups do the same for VMs. The cluster autoscaler or Karpenter then adds nodes when pods cannot be scheduled.

Predictive or scheduled scaling adds capacity ahead of known patterns, such as weekday mornings or a planned sale, because reactive scaling lags: new instances take time to start and warm up. Set sensible minimums (at least two, spread across zones), maximums (to cap cost and protect downstream dependencies such as the database's connection limit), and cool-down periods to avoid flapping. Autoscaling also helps resilience by replacing failed instances. In interviews, mention the lag, the downstream limits and the metric you would scale on; CPU is often a poor signal for I/O-bound services.

```python
import math

def desired_replicas(current, current_metric, target, min_r=2, max_r=20):
    raw = math.ceil(current * current_metric / target)       # Kubernetes HPA formula
    return max(min_r, min(max_r, raw))

print(desired_replicas(4, current_metric=90, target=60))      # CPU 90% vs target 60%
print(desired_replicas(4, current_metric=20, target=60))
print(desired_replicas(15, current_metric=120, target=60))    # capped by max
# Output:
# 6
# 2
# 20
```

Autoscaling adds and removes instances from a metric or a schedule, but needs minimums, maximums and lead time, and must respect the limits of downstream systems.

![Autoscaling](/content/15_Building_Microservices/13_Scaling/diagrams/scaling-15-autoscaling.png)

*Source: [`diagrams/scaling.drawio`](/content/15_Building_Microservices/13_Scaling/diagrams/scaling.drawio), page 15.*

## Starting again

Sometimes no axis of scaling will rescue a design. An architecture built for 1,000 users may have assumptions baked in, such as one database, synchronous calls everywhere or in-memory state, that cannot stretch to 1,000,000. Then the right move is to redesign that part. That is not a failure: systems that succeed usually outgrow their first design, and building for the scale you have, rather than one you might reach, was the right decision at the time.

Plan for it by keeping components replaceable: clear interfaces, owned data, and the strangler fig pattern (topic 3) make it possible to rebuild one part while the rest keeps running. To summarize this topic: find the bottleneck first; use vertical scaling, horizontal duplication, data partitioning and functional decomposition, often in combination; start small; use CQRS and event sourcing only where they fit; cache deliberately, in few places, with clear invalidation and freshness rules; autoscale with limits; and accept that growth may require redesign. In interviews, saying "at 100x we would rebuild this component" with a plan for doing it incrementally is a strong answer.

```text
signal that a redesign is due                  example
---------------------------------------------  -------------------------------------------
every scaling step needs heroic effort         nightly batch now takes 23 of 24 hours
a core assumption no longer holds              "one region is enough" with global users
cost grows faster than load                    2x traffic needs 5x database spend
```

When a design's assumptions stop holding, rebuild that part incrementally behind stable interfaces, because outgrowing a first design is normal.

![Starting again](/content/15_Building_Microservices/13_Scaling/diagrams/scaling-16-starting-again.png)

*Source: [`diagrams/scaling.drawio`](/content/15_Building_Microservices/13_Scaling/diagrams/scaling.drawio), page 16.*
