# Defining Nonfunctional Requirements

## Functional versus nonfunctional requirements

A functional requirement says what the system does: "a user can follow another user", "a shipment can be marked delivered". A nonfunctional requirement says how well it must do it: how fast, how available, how much load, how cheap to run, how easy to change, how secure, and what legal rules apply. Two systems with identical features can differ wildly in nonfunctional terms, and most architecture decisions are driven by those terms, not by features.

Vague words such as "fast", "scalable" and "reliable" are useless until they are measurable. "p99 read latency under 200 ms at 20,000 requests per second, 99.95% monthly availability, no committed write lost after acknowledgment" is a requirement you can design and test against. In interviews, spend the first minutes turning adjectives into numbers. Interviewers probe whether you ask about read/write ratio, data growth, latency percentile targets and acceptable staleness before drawing boxes. The [interview framework](#09_System_Design_Interview/01_Interview_Framework_and_Process/concepts/functional-vs-non-functional-requirements) card covers how to run that conversation; this topic covers what each term really means.

```text
vague               measurable
"fast"            → p99 < 200 ms for GET /timeline at 20k req/s
"reliable"        → 99.95% monthly; RPO 0 for orders, 1 h for analytics
"scalable"        → 3x traffic in 12 months without redesign
"maintainable"    → a new engineer ships a schema change in week one
```

Nonfunctional requirements describe how well a system works, and they must be stated as numbers before they can guide design.

![Functional versus nonfunctional requirements](/content/14_Designing_Data_Intensive_Applications/02_Defining_Nonfunctional_Requirements/diagrams/nonfunctional-requirements-1-functional-versus-nonfunctional-requirements.png)

*Source: [`diagrams/nonfunctional-requirements.drawio`](/content/14_Designing_Data_Intensive_Applications/02_Defining_Nonfunctional_Requirements/diagrams/nonfunctional-requirements.drawio), page 1.*

## Modeling a social feed: users, posts and follows

A home timeline (the feed of recent posts from accounts you follow) is the standard example for reasoning about load, because reads vastly outnumber writes and one write can affect millions of readers. The simplest model is three relational tables: `users`, `posts(author_id, created_at, body)` and `follows(follower_id, followee_id)`. A timeline is then a join: find everyone I follow, fetch their recent posts, sort by time, take the top 50.

This read-time join is easy to build and always fresh, but its cost grows with how many accounts a user follows. A user following 2,000 accounts triggers an index lookup per followee, and if a million users open the app at the same moment, the database performs billions of lookups per minute. Indexes on `posts(author_id, created_at)` help each probe but do not change the fan-in. The interview angle is to estimate before optimizing: average follows, timeline reads per second, posts per second. Only then decide whether to precompute, which the [next card](#14_Designing_Data_Intensive_Applications/02_Defining_Nonfunctional_Requirements/concepts/materializing-timelines-fan-out-on-write-versus-read) covers.

```python
import sqlite3
db = sqlite3.connect(":memory:")
db.executescript("""
create table posts(id integer primary key, author int, ts int, body text);
create table follows(follower int, followee int);
create index posts_by_author on posts(author, ts);
insert into follows values (1, 2), (1, 3);
insert into posts(author, ts, body) values (2, 10, 'a'), (3, 12, 'b'), (4, 13, 'c'), (2, 15, 'd');
""")
q = """select p.author, p.body from posts p join follows f on f.followee = p.author
       where f.follower = ? order by p.ts desc limit 3"""
print(db.execute(q, (1,)).fetchall())
# Output:
# [(2, 'd'), (3, 'b'), (2, 'a')]
```

Computing a timeline with a join at read time is simple and fresh, but its cost scales with followees times readers.

![Modeling a social feed: users, posts and follows](/content/14_Designing_Data_Intensive_Applications/02_Defining_Nonfunctional_Requirements/diagrams/nonfunctional-requirements-2-modeling-a-social-feed-users-posts-and-follows.png)

*Source: [`diagrams/nonfunctional-requirements.drawio`](/content/14_Designing_Data_Intensive_Applications/02_Defining_Nonfunctional_Requirements/diagrams/nonfunctional-requirements.drawio), page 2.*

## Materializing timelines: fan-out on write versus read

Fan-out on write precomputes each user's timeline. When someone posts, the system inserts the post ID into a cached timeline list for each follower (often a Redis list or sorted set capped at a few hundred entries). Reading a timeline becomes a single key lookup. This moves work from the read path, which is frequent and latency-sensitive, to the write path, which is rarer and can be asynchronous through a queue.

The catch is skew. An account with 50 million followers turns one post into 50 million cache writes, which can take minutes and swamps the queue. The usual fix is a hybrid: fan out on write for ordinary accounts, but skip accounts above a follower threshold and merge their recent posts into the timeline at read time. Other trade-offs: wasted work for inactive followers (many systems only fan out to users active in the last N days), storage for millions of lists, and handling deletes and unfollows. In an interview, explain that this is a materialized view (see [derived data](#14_Designing_Data_Intensive_Applications/01_Trade_Offs_in_Data_Systems_Architecture/concepts/systems-of-record-and-derived-data)) and that the hot-key problem decides the design.

```python
from collections import defaultdict, deque
followers = {"alice_dev": ["u1", "u2"], "megastar": [f"u{i}" for i in range(1_000_000)]}
timelines = defaultdict(lambda: deque(maxlen=200))
CELEB = 10_000
def post(author, post_id):
    if len(followers[author]) >= CELEB:
        return "skipped fan-out; merged at read time"
    for f in followers[author]:
        timelines[f].appendleft(post_id)
    return f"fanned out to {len(followers[author])}"
print(post("alice_dev", 101)); print(post("megastar", 102)); print(list(timelines["u1"]))
# Output:
# fanned out to 2
# skipped fan-out; merged at read time
# [101]
```

Fan-out on write makes reads cheap by precomputing timelines, and a hybrid that pulls celebrity posts at read time keeps writes bounded.

![Materializing timelines: fan-out on write versus read](/content/14_Designing_Data_Intensive_Applications/02_Defining_Nonfunctional_Requirements/diagrams/nonfunctional-requirements-3-materializing-timelines-fan-out-on-write-versus.png)

*Source: [`diagrams/nonfunctional-requirements.drawio`](/content/14_Designing_Data_Intensive_Applications/02_Defining_Nonfunctional_Requirements/diagrams/nonfunctional-requirements.drawio), page 3.*

## Latency and response time

Response time is what the client sees: the total time from sending a request until the response arrives. It includes network delay in both directions, waiting in queues (load balancer, thread pool, connection pool), and service time, the time the server actually spends working. Latency is the time a request spends waiting to be handled, though people often use "latency" loosely for the whole response time. Being precise matters when debugging: a request whose service time is 5 ms but whose response time is 800 ms is stuck in a queue, not slow code.

Queueing explains why systems fall off a cliff. When a server is near capacity, a small burst creates a queue, and every later request waits behind it. This is called head-of-line blocking. As utilization approaches 100%, average queueing delay grows without bound, so a service at 90% CPU can have far worse response times than at 70%. Measure response time on the client side, because server-side timers miss queueing before the request is read. In interviews, mention that adding capacity reduces queueing delay but not service time, and that timeouts and load shedding protect the queue.

```python
# M/M/1 queue: mean time in system = service_time / (1 - utilization)
service_ms = 5
for util in (0.5, 0.7, 0.9, 0.99):
    print(f"utilization {util:.0%}: mean response {service_ms / (1 - util):.0f} ms")
# Output:
# utilization 50%: mean response 10 ms
# utilization 70%: mean response 17 ms
# utilization 90%: mean response 50 ms
# utilization 99%: mean response 500 ms
```

Response time is network plus queueing plus service time, and queueing delay explodes as utilization nears 100%.

![Latency and response time](/content/14_Designing_Data_Intensive_Applications/02_Defining_Nonfunctional_Requirements/diagrams/nonfunctional-requirements-4-latency-and-response-time.png)

*Source: [`diagrams/nonfunctional-requirements.drawio`](/content/14_Designing_Data_Intensive_Applications/02_Defining_Nonfunctional_Requirements/diagrams/nonfunctional-requirements.drawio), page 4.*

## Average, median and percentiles

Response times form a distribution, not a single number, so describe them with percentiles. The median (p50) is the value half of requests beat; p95, p99 and p999 are the thresholds that 95%, 99% and 99.9% of requests beat. The mean is a poor summary because a few very slow requests pull it up while hiding how many users are affected. It also does not tell you what a typical user experiences.

The high percentiles, or tail latencies, matter because they often hit your most valuable users. A customer with a large account has more data per request, so their requests are slower. Tails come from garbage collection pauses, cache misses, lock contention, retransmitted packets and background compaction. Optimizing p999 is often too expensive, so teams pick a target such as p99. Know how to compute percentiles: sort the samples and index, or in production use a histogram sketch such as HdrHistogram, t-digest or Prometheus histogram buckets. An interviewer may ask why you cannot average two servers' p99 values (see [the next card](#14_Designing_Data_Intensive_Applications/02_Defining_Nonfunctional_Requirements/concepts/using-response-time-metrics-slos-and-tail-amplification)).

```python
import statistics
ms = [12, 14, 15, 15, 16, 18, 19, 21, 25, 30, 32, 35, 40, 48, 60, 75, 90, 120, 400, 1500]
def pct(data, p):
    s = sorted(data)
    return s[min(len(s) - 1, int(p / 100 * len(s)))]
print("mean", statistics.mean(ms), "p50", pct(ms, 50), "p95", pct(ms, 95), "max", max(ms))
# Output:
# mean 129.25 p50 32 p95 1500 max 1500
```

Report response times as percentiles, because the mean hides the slow tail that real users feel.

![Average, median and percentiles](/content/14_Designing_Data_Intensive_Applications/02_Defining_Nonfunctional_Requirements/diagrams/nonfunctional-requirements-5-average-median-and-percentiles.png)

*Source: [`diagrams/nonfunctional-requirements.drawio`](/content/14_Designing_Data_Intensive_Applications/02_Defining_Nonfunctional_Requirements/diagrams/nonfunctional-requirements.drawio), page 5.*

## Using response time metrics: SLOs and tail amplification

A service level indicator (SLI) is a measured value such as p99 latency or the fraction of successful requests. A service level objective (SLO) is the target for it, for example "99.9% of requests under 300 ms over 30 days". A service level agreement (SLA) is a contract with penalties if the objective is missed. SLOs give an error budget: if you are inside the target you can ship risky changes, and if you have burned the budget you slow down.

Tail latency gets amplified when one user request fans out to many backends. If each of 100 backend calls has a 1% chance of being slow, about 63% of user requests hit at least one slow call, so the backends' p99 becomes the user's median. Mitigations include hedged requests (send a second copy after the p95 deadline and take whichever finishes first), tighter timeouts and fewer fan-out hops. Aggregation is another trap: percentiles cannot be averaged across servers or time windows. You must merge the underlying histograms, which is why Prometheus stores bucket counts and you query `histogram_quantile` over summed buckets. See [SLA, SLO and SLI](#09_System_Design_Interview/03_High_Availability_and_Reliability/concepts/sla-slo-and-sli) for the operational side.

```python
for n in (1, 10, 100):
    print(f"{n:>3} backends: {1 - 0.99 ** n:.0%} of requests see a p99-slow call")
# Output:
#   1 backends: 1% of requests see a p99-slow call
#  10 backends: 10% of requests see a p99-slow call
# 100 backends: 63% of requests see a p99-slow call
```

Set SLOs on percentile SLIs, merge histograms rather than averaging percentiles, and expect fan-out to amplify tail latency.

![Using response time metrics: SLOs and tail amplification](/content/14_Designing_Data_Intensive_Applications/02_Defining_Nonfunctional_Requirements/diagrams/nonfunctional-requirements-6-using-response-time-metrics-slos-and-tail.png)

*Source: [`diagrams/nonfunctional-requirements.drawio`](/content/14_Designing_Data_Intensive_Applications/02_Defining_Nonfunctional_Requirements/diagrams/nonfunctional-requirements.drawio), page 6.*

## Reliability, faults and failures

A reliable system keeps doing what users expect even when things go wrong. Engineers separate a fault, where one component deviates from its spec (a disk dies, a process crashes, a network link drops packets), from a failure, where the system as a whole stops providing the service users need. Fault tolerance means designing so that faults do not become failures. A single point of failure is any component whose fault alone causes a failure.

You cannot prevent all faults, so you choose which ones to tolerate. Tolerating the loss of one machine is routine; tolerating the loss of a region costs real money and complexity. Deliberately injecting faults, as Netflix's Chaos Monkey does by killing instances in production, proves that the fault-handling paths actually work instead of rotting untested. Interviewers often ask "what happens when X dies?" for each box. A strong answer names the fault, the detection mechanism (health check, heartbeat, timeout), the recovery action (failover, retry, re-replication) and the data-loss window (RPO) and recovery time (RTO).

```text
component        fault tolerated?   detection        recovery         RPO / RTO
app server       yes (N+2)          LB health check  route around     0 / seconds
Postgres primary yes (standby)      Patroni + etcd   promote standby  ~0 sync / 30 s
whole region     no (accepted)      —                restore backup   1 h / 4 h
```

Fault tolerance means stopping component faults from becoming user-visible failures, by deciding which faults to tolerate and testing that the recovery works.

![Reliability, faults and failures](/content/14_Designing_Data_Intensive_Applications/02_Defining_Nonfunctional_Requirements/diagrams/nonfunctional-requirements-7-reliability-faults-and-failures.png)

*Source: [`diagrams/nonfunctional-requirements.drawio`](/content/14_Designing_Data_Intensive_Applications/02_Defining_Nonfunctional_Requirements/diagrams/nonfunctional-requirements.drawio), page 7.*

## Hardware and software faults

Hardware faults are frequent at scale but mostly independent. Backblaze's published drive statistics show annual failure rates of roughly 1–2% for hard disks, so a fleet of 10,000 disks loses several per week. Machines also suffer memory bit flips (hence ECC RAM), power supply failures and whole-rack or availability-zone outages. The answer is redundancy: RAID or erasure coding, replicas across zones, and software that tolerates losing a machine so you can do rolling upgrades without downtime.

Software faults are rarer but correlated, because the same bug runs on every node at once. Examples include a leap second that hangs many Linux kernels simultaneously, a bad configuration push that crashes every instance, a dependency that slows down and causes retry storms, and resource leaks that exhaust memory after exactly N days of uptime. Redundancy does not help when all replicas run the same buggy code. Defenses are process isolation, crash-and-restart supervision, staged rollouts with automated rollback, bulkheads, [circuit breakers](#09_System_Design_Interview/03_High_Availability_and_Reliability/concepts/circuit-breaker-pattern), and monitoring invariants (for example, messages in should equal messages out). In an interview, separate "independent faults solved by replication" from "correlated faults solved by limiting blast radius."

```python
afr, disks = 0.015, 10_000
per_week = afr * disks / 52
p_two_of_three = 3 * (afr ** 2) * (1 - afr) + afr ** 3     # independent faults only
print(f"{per_week:.1f} disk failures/week; P(lose 2 of 3 replicas in a year) = {p_two_of_three:.5f}")
# Output:
# 2.9 disk failures/week; P(lose 2 of 3 replicas in a year) = 0.00067
```

Hardware faults are common and independent, so replicate; software faults are correlated, so limit blast radius with staged rollouts and isolation.

![Hardware and software faults](/content/14_Designing_Data_Intensive_Applications/02_Defining_Nonfunctional_Requirements/diagrams/nonfunctional-requirements-8-hardware-and-software-faults.png)

*Source: [`diagrams/nonfunctional-requirements.drawio`](/content/14_Designing_Data_Intensive_Applications/02_Defining_Nonfunctional_Requirements/diagrams/nonfunctional-requirements.drawio), page 8.*

## Humans and reliability

Studies of large internet services repeatedly find that operator actions, especially configuration changes, cause a large share of outages. The response is not to blame individuals but to design systems where mistakes are hard to make and cheap to undo. Good interfaces make the safe action the easy one; admin APIs validate input; dangerous operations need confirmation or a second reviewer.

Practical techniques include staging and canary environments so a change hits 1% of traffic first, fast rollback of code and configuration, feature flags, sandboxes with production-like data, automated testing of the whole system, and detailed monitoring that shows the effect of a change within minutes. After an incident, a blameless postmortem asks how the system allowed the mistake, not who made it. People share information honestly only when they will not be punished for doing so. Interviewers like candidates who mention rollback plans and canaries as part of a design, not as an afterthought. A deployment you cannot roll back in five minutes is a reliability risk.

```sh
# Canary: send 5% of traffic to the new version, watch error rate, then continue or roll back.
kubectl argo rollouts set image orders orders=registry.example.com/orders:v42
kubectl argo rollouts status orders          # steps: 5% → pause → 50% → 100%
kubectl argo rollouts abort orders           # one command back to the previous version
```

Humans cause many outages, so design for mistakes with canaries, fast rollback, validation and blameless postmortems.

![Humans and reliability](/content/14_Designing_Data_Intensive_Applications/02_Defining_Nonfunctional_Requirements/diagrams/nonfunctional-requirements-9-humans-and-reliability.png)

*Source: [`diagrams/nonfunctional-requirements.drawio`](/content/14_Designing_Data_Intensive_Applications/02_Defining_Nonfunctional_Requirements/diagrams/nonfunctional-requirements.drawio), page 9.*

## Understanding load

Before discussing scalability you must describe the current load with load parameters, the few numbers that best capture the workload. Examples include requests per second, the read/write ratio, concurrent active users, cache hit rate, average and maximum fan-out, and data volume and growth per day. The right parameters depend on the system: for a timeline it is posts per second and followers per author; for a database it may be transactions per second and working-set size relative to RAM.

Throughput is how much work the system completes per unit time (requests per second, MB per second). Capacity is the maximum throughput before response times breach the SLO. When you describe load, include the peak, not just the average. Traffic often peaks at 3–10 times the daily mean, and a launch or flash sale can multiply it again. Then ask two questions. If load grows and resources stay the same, how does performance change? How much must resources grow to keep performance unchanged? In interviews, write the load parameters on the board early. They are what every later trade-off is measured against, as in the [back-of-the-envelope](#09_System_Design_Interview/01_Interview_Framework_and_Process/concepts/back-of-the-envelope-estimation) card.

```python
daily_active, reads_per_user, writes_per_user, peak_factor = 2_000_000, 40, 2, 5
avg_read_qps = daily_active * reads_per_user / 86_400
print(f"avg reads {avg_read_qps:.0f}/s, peak {avg_read_qps * peak_factor:.0f}/s, "
      f"read:write {reads_per_user // writes_per_user}:1")
# Output:
# avg reads 926/s, peak 4630/s, read:write 20:1
```

Describe load with a few workload-specific parameters, including peaks, before claiming anything about scalability.

![Understanding load](/content/14_Designing_Data_Intensive_Applications/02_Defining_Nonfunctional_Requirements/diagrams/nonfunctional-requirements-10-understanding-load.png)

*Source: [`diagrams/nonfunctional-requirements.drawio`](/content/14_Designing_Data_Intensive_Applications/02_Defining_Nonfunctional_Requirements/diagrams/nonfunctional-requirements.drawio), page 10.*

## Shared-memory, shared-disk and shared-nothing architectures

There are three ways to add hardware. Shared-memory (vertical scaling, scale-up) means buying a bigger machine with more CPUs, RAM and disks that all share one memory space. It is simple, because the database sees one machine, but cost grows faster than linearly and one machine is still one fault domain. Shared-disk means several machines with their own CPUs and RAM using one storage array over a fast network, as in Oracle RAC or cloud designs such as Aurora where compute nodes share a distributed storage layer. Coordinating locks and caches between nodes limits how far it scales.

Shared-nothing (horizontal scaling, scale-out) means independent nodes, each with its own CPU, RAM and disk, coordinating only over the network. Cassandra, CockroachDB, sharded MySQL with Vitess, and Kafka work this way. It scales almost linearly, survives node and zone loss, and runs on cheap hardware, but you inherit every distributed-systems problem: sharding, rebalancing, cross-node queries and transactions. Modern cloud warehouses blur the line by separating storage and compute (see [cloud-native architecture](#14_Designing_Data_Intensive_Applications/01_Trade_Offs_in_Data_Systems_Architecture/concepts/cloud-native-architecture-separating-storage-and-compute)). In an interview, start with scale-up plus replicas and justify shared-nothing with numbers.

```text
shared-memory   [CPU CPU CPU | RAM | disks]           one box, simplest, fault domain = 1
shared-disk     [CPU+RAM] [CPU+RAM] ─► [shared storage] lock/cache coordination limits
shared-nothing  [CPU+RAM+disk] x N  ── network ──      linear scale, distributed problems
```

Scale up while you can, share storage when you need independent compute, and go shared-nothing when data or availability needs exceed one machine.

![Shared-memory, shared-disk and shared-nothing architectures](/content/14_Designing_Data_Intensive_Applications/02_Defining_Nonfunctional_Requirements/diagrams/nonfunctional-requirements-11-shared-memory-shared-disk-and-shared-nothing.png)

*Source: [`diagrams/nonfunctional-requirements.drawio`](/content/14_Designing_Data_Intensive_Applications/02_Defining_Nonfunctional_Requirements/diagrams/nonfunctional-requirements.drawio), page 11.*

## Principles for scalability

Scalability is not a yes-or-no property; it is the ability to keep performance acceptable as a particular load parameter grows. Architectures that scale well are usually specific to their workload. A system built for 100,000 small writes per second looks nothing like one built for three huge analytical queries per minute, even at the same data volume. So the first principle is to design for the load parameters you measured, not for imagined generic scale.

Common principles: break the system into components that can scale independently; keep request handlers stateless so you can add copies behind a load balancer; push slow or bursty work onto queues; partition data so no single node holds everything; and cache derived results close to readers. Avoid scaling prematurely, because distributed designs are harder to change, and a design for 10 times current load usually lasts years while one for 1,000 times may be wrong anyway. A good rule of thumb is to rethink the architecture at each order of magnitude of growth. In interviews, name the bottleneck you expect first (often the database's write path or a hot key) and what you would change when you hit it. The [scale cube](#09_System_Design_Interview/02_Scalability_Fundamentals/concepts/the-scale-cube) is a useful vocabulary.

```text
growth        typical next step
1x → 10x      bigger instance, read replicas, cache, async queues
10x → 100x    shard the hot tables, split services by team
100x → 1000x  new architecture for the dominant load parameter
```

Scale the bottleneck your load parameters reveal, keep components independent and stateless, and revisit the design at each order of magnitude.

![Principles for scalability](/content/14_Designing_Data_Intensive_Applications/02_Defining_Nonfunctional_Requirements/diagrams/nonfunctional-requirements-12-principles-for-scalability.png)

*Source: [`diagrams/nonfunctional-requirements.drawio`](/content/14_Designing_Data_Intensive_Applications/02_Defining_Nonfunctional_Requirements/diagrams/nonfunctional-requirements.drawio), page 12.*

## Operability: making life easy for operations

Operability is how easy it is for the people running a system to keep it healthy. A large share of a system's cost comes after launch: monitoring, upgrades, capacity changes, incident response and debugging. Operations teams need to see what the system is doing, change it safely and recover from problems without heroics.

Systems help operators by exposing good metrics and health endpoints, structured logs and traces; by avoiding dependence on any single machine, so maintenance can drain one node at a time; by documenting behavior and runbooks; by supporting zero-downtime rolling upgrades and configuration reloads; by offering sane defaults while letting experts override them; and by behaving predictably, with no surprises such as a background job that silently doubles disk usage. Automation is valuable, but automation that acts with no visibility makes incidents harder to understand. Postgres is a good example of mixed operability: `pg_stat_statements` and `EXPLAIN (ANALYZE, BUFFERS)` are excellent, while major-version upgrades and transaction ID wraparound need careful planning. A senior engineer asks "how do we know it's broken and how do we fix it at 3 a.m.?" during the design.

```sql
-- postgres
-- Built-in visibility: what is every backend doing right now? (pg_stat_statements adds per-query
-- totals but must be listed in shared_preload_libraries before CREATE EXTENSION works.)
SELECT count(*) > 0 AS has_backends FROM pg_stat_activity WHERE backend_type = 'client backend';
-- Output:
-- t
```

Operable systems are visible, predictable and safe to change, which keeps the long tail of running costs low.

![Operability: making life easy for operations](/content/14_Designing_Data_Intensive_Applications/02_Defining_Nonfunctional_Requirements/diagrams/nonfunctional-requirements-13-operability-making-life-easy-for-operations.png)

*Source: [`diagrams/nonfunctional-requirements.drawio`](/content/14_Designing_Data_Intensive_Applications/02_Defining_Nonfunctional_Requirements/diagrams/nonfunctional-requirements.drawio), page 13.*

## Simplicity: managing complexity

As software grows, accidental complexity accumulates. That is complexity that comes from the implementation rather than the problem: tangled dependencies, inconsistent naming, special cases, hidden coupling through shared tables, and performance hacks nobody remembers. It slows every change and is a major source of bugs, because nobody can hold the whole system in their head.

The main tool against it is abstraction: a clean interface that hides a complicated implementation and can be reused. SQL is a famous example. It hides storage layouts, concurrency control and crash recovery behind a declarative language, so millions of developers never think about B-tree page splits. Good abstractions in data systems include a replicated log, a transaction, and a stream processor's exactly-once state. Bad abstractions leak at the worst moment, such as an ORM that hides an N+1 query until production. Simplicity does not mean fewer features; it means the essential complexity is contained and named. Interviewers value designs where each component has one clear responsibility and the data flow can be explained in a sentence.

```python
# Abstraction: callers see "save" and "get"; the storage engine can change underneath.
class Store:
    def __init__(self): self._data = {}
    def save(self, key, value): self._data[key] = value
    def get(self, key, default=None): return self._data.get(key, default)
s = Store(); s.save("user:1", {"name": "Ada"})
print(s.get("user:1"), s.get("user:2", "missing"))
# Output:
# {'name': 'Ada'} missing
```

Fight accidental complexity with good abstractions that hide implementation detail without leaking it at critical moments.

![Simplicity: managing complexity](/content/14_Designing_Data_Intensive_Applications/02_Defining_Nonfunctional_Requirements/diagrams/nonfunctional-requirements-14-simplicity-managing-complexity.png)

*Source: [`diagrams/nonfunctional-requirements.drawio`](/content/14_Designing_Data_Intensive_Applications/02_Defining_Nonfunctional_Requirements/diagrams/nonfunctional-requirements.drawio), page 14.*

## Evolvability: making change easy

Requirements never stop changing: new features, new regulations, new scale, deprecated platforms. Evolvability, also called extensibility or modifiability, is how cheaply a data system can absorb such changes. It depends heavily on simplicity, because small and loosely coupled components with clear interfaces are easier to change than a big tangle.

For data systems, evolvability has special challenges. Data outlives code: a row written five years ago must still be readable by today's code. Schema changes need migrations that work while the old and new application versions run side by side during a rolling deploy. Changes that cannot be undone (deleting a column, sending an email, publishing an event) are the riskiest, so prefer reversible steps such as add before remove, dual write, backfill, switch reads, then clean up. This "expand and contract" pattern and the encoding rules in [encoding and evolution](#14_Designing_Data_Intensive_Applications/05_Encoding_and_Evolution) are what let a team change a live system weekly. In interviews, say how you would roll out a schema change without downtime, not just what the new schema is.

```python
import sqlite3
db = sqlite3.connect(":memory:")
db.execute("create table users(id integer primary key, name text)")
db.execute("insert into users(name) values ('Ada Lovelace')")
db.execute("alter table users add column display_name text")          # 1. expand (old code still works)
db.execute("update users set display_name = name where display_name is null")  # 2. backfill
print(db.execute("select name, display_name from users").fetchall())   # 3. switch reads, later drop 'name'
# Output:
# [('Ada Lovelace', 'Ada Lovelace')]
```

Make change cheap with loose coupling and reversible, expand-then-contract migrations, because data and old code versions outlive any single release.

![Evolvability: making change easy](/content/14_Designing_Data_Intensive_Applications/02_Defining_Nonfunctional_Requirements/diagrams/nonfunctional-requirements-15-evolvability-making-change-easy.png)

*Source: [`diagrams/nonfunctional-requirements.drawio`](/content/14_Designing_Data_Intensive_Applications/02_Defining_Nonfunctional_Requirements/diagrams/nonfunctional-requirements.drawio), page 15.*

## Summary: from adjectives to numbers

Nonfunctional requirements turn into design decisions only after they become numbers. Performance becomes percentile response times under a stated throughput. Reliability becomes a list of tolerated faults with detection and recovery for each, plus RPO and RTO. Scalability becomes load parameters and how the system behaves as each grows. Maintainability becomes operability, simplicity and evolvability: can you see it, understand it and change it safely?

The timeline example shows the pattern that recurs throughout the course. A naive design (join at read time) fails a load parameter (read QPS times followees), so you precompute derived data (fan-out on write), which in turn has a skew problem (celebrities) that needs a hybrid. Every fix moves cost somewhere else. In an interview, keep a short list of requirements visible and refer back to it when you justify each choice.

```text
performance     p50/p99 at peak QPS, measured client-side, histograms merged
reliability     faults tolerated, detection, recovery, RPO/RTO, rollback plan
scalability     load parameters, expected bottleneck, next step at 10x
maintainability metrics/logs/traces, simple data flow, expand-contract migrations
```

Write each requirement as a measurable target, and justify every design choice by which target it serves and what it costs elsewhere.

![Summary: from adjectives to numbers](/content/14_Designing_Data_Intensive_Applications/02_Defining_Nonfunctional_Requirements/diagrams/nonfunctional-requirements-16-summary-from-adjectives-to-numbers.png)

*Source: [`diagrams/nonfunctional-requirements.drawio`](/content/14_Designing_Data_Intensive_Applications/02_Defining_Nonfunctional_Requirements/diagrams/nonfunctional-requirements.drawio), page 16.*
