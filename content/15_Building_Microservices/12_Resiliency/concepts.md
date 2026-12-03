# Resiliency

## What resiliency means

"Resilient" is used loosely, so it helps to separate four ideas, following the resilience-engineering researcher David Woods. Robustness is the ability to absorb disturbances you expected: a dependency times out, a node dies, traffic doubles, and the system copes because you designed for it. Rebound is recovering after a disruption: restoring from backup, failing over, getting back to normal quickly. Graceful extensibility is how well the system and its people handle the unexpected, a situation nobody planned for, by stretching rather than snapping. Sustained adaptability is the ability to keep adapting over years as the environment, the business and the threats change.

Most engineering work, including the patterns in this topic, targets robustness and rebound. The other two depend on people and organization: skilled operators, good observability, the freedom to improvise and learn, and a culture that does not punish honest mistakes. Microservices help with robustness by isolating failures, but add more failure modes to design for. In interviews, if asked "how do you make this resilient?", name which kind you mean, and include the human side, not only time-outs and retries.

```text
concept                   question it answers                      typical tools
------------------------  ---------------------------------------  -------------------------------
robustness                can we absorb the failures we expect?    time-outs, retries, redundancy
rebound                   how fast do we recover?                  backups, failover, runbooks
graceful extensibility    how do we cope with the unexpected?      observability, skilled on-call
sustained adaptability    do we keep learning over years?          blameless reviews, culture
```

Resiliency covers robustness to expected failures, rebound after them, coping with surprises and adapting over time, and the last two depend mostly on people.

![What resiliency means](/content/15_Building_Microservices/12_Resiliency/diagrams/resiliency-1-what-resiliency-means.png)

*Source: [`diagrams/resiliency.drawio`](/content/15_Building_Microservices/12_Resiliency/diagrams/resiliency.drawio), page 1.*

## Failure is everywhere

At scale, failure is a constant, not an exception. Disks fail, machines lose power, networks drop or delay packets, deployments introduce bugs, certificates expire, dependencies slow down, and cloud regions have outages: AWS's us-east-1 region had a major disruption in December 2021, and an S3 outage in 2017 took down many websites. With 1,000 instances, a machine failing somewhere in the fleet every day is normal.

Accepting this changes the design question from "how do we prevent failure?" to "what happens when this fails, and how do we limit the damage?" Every remote call can fail or be slow. Every instance can disappear. Every message can be delivered twice. Design each interaction with its failure in mind, and make recovery routine and automated, such as restarting crashed processes and replacing unhealthy instances. Also remember that being too clever about prevention can make things worse: complex failover logic is itself a source of outages. In interviews, ask "what if this is down or slow?" for every box you draw, and say what the user would see.

```python
disk_afr = 0.015                    # annualized failure rate of 1.5% per disk, a typical figure
disks = 4000
per_day = disks * disk_afr / 365
print(f"expected disk failures per day across {disks} disks: {per_day:.2f}")
print(f"per year: {disks * disk_afr:.0f}")
# Output:
# expected disk failures per day across 4000 disks: 0.16
# per year: 60
```

At scale something is always failing, so design every interaction for failure and make recovery routine instead of trying to prevent every fault.

![Failure is everywhere](/content/15_Building_Microservices/12_Resiliency/diagrams/resiliency-2-failure-is-everywhere.png)

*Source: [`diagrams/resiliency.drawio`](/content/15_Building_Microservices/12_Resiliency/diagrams/resiliency.drawio), page 2.*

## How much is too much

Resilience has a cost, so decide how much each service needs. Write down cross-functional requirements per service: acceptable response time (as percentiles under a stated load), availability target, and data durability. A payment authorization service might need 99.99% availability and p99 under 300 ms; an internal reporting service might be fine at 99.5% and minutes of delay. Those numbers come from the business impact of failure, not from engineering pride.

Without explicit targets, teams either over-engineer everything (multi-region active-active for a newsletter signup) or under-engineer the critical paths. Targets also make trade-offs discussable: going from 99.9% to 99.99% availability cuts allowed downtime from about 43 minutes to about 4 minutes a month, and usually requires redundancy across zones or regions, automated failover and faster detection, which cost money and complexity. Different services can and should have different targets. In interviews, ask what an outage of this part costs per hour before proposing a resilience design, and set SLOs per service accordingly.

```python
services = {"payments-auth": (0.9999, 300), "checkout": (0.999, 800), "monthly-reports": (0.995, 60_000)}
for name, (availability, p99_ms) in services.items():
    downtime_min = (1 - availability) * 30 * 24 * 60
    print(f"{name:<16} {availability:.2%}  ~{downtime_min:>5.1f} min/month down  p99 {p99_ms} ms")
# Output:
# payments-auth    99.99%  ~  4.3 min/month down  p99 300 ms
# checkout         99.90%  ~ 43.2 min/month down  p99 800 ms
# monthly-reports  99.50%  ~216.0 min/month down  p99 60000 ms
```

Set availability, latency and durability targets per service from the business cost of failure, and invest in resilience accordingly.

![How much is too much](/content/15_Building_Microservices/12_Resiliency/diagrams/resiliency-3-how-much-is-too-much.png)

*Source: [`diagrams/resiliency.drawio`](/content/15_Building_Microservices/12_Resiliency/diagrams/resiliency.drawio), page 3.*

## Degrading functionality

When a dependency fails, the system should keep doing as much as it safely can, rather than failing entirely. An online shop whose recommendations service is down can still show products without recommendations. If the reviews service is slow, show the page without reviews. If pricing is down, you probably cannot sell, but you can still let people browse and add to a wish list. Decide, for each dependency, whether it is critical or optional, and what the fallback is: hide the feature, show cached or default data, queue the action for later, or show a clear message.

These decisions are business decisions as much as technical ones, so involve product owners. Is it acceptable to show a price cached 10 minutes ago? To accept an order and confirm stock later? Then implement fallbacks in the calling code with time-outs and circuit breakers, and test them. Graceful degradation is what turns isolated services into real robustness; without it, a microservice system can be less available than a monolith, because it has more parts that can fail. See [graceful degradation](#09_System_Design_Interview/03_High_Availability_and_Reliability/concepts/graceful-degradation) for the system-design view.

```python
def product_page(sku, deps):
    page = {"sku": sku, "price": deps["pricing"](sku)}          # critical: let it raise
    for optional in ("reviews", "recommendations"):
        try:
            page[optional] = deps[optional](sku)
        except Exception:
            page[optional] = None                               # degrade: hide the widget
    return page

def down(sku): raise TimeoutError
print(product_page("A1", {"pricing": lambda s: 1299, "reviews": lambda s: [5, 4], "recommendations": down}))
# Output:
# {'sku': 'A1', 'price': 1299, 'reviews': [5, 4], 'recommendations': None}
```

Classify each dependency as critical or optional and give optional ones a fallback, so a failure removes a feature instead of the whole page.

![Degrading functionality](/content/15_Building_Microservices/12_Resiliency/diagrams/resiliency-4-degrading-functionality.png)

*Source: [`diagrams/resiliency.drawio`](/content/15_Building_Microservices/12_Resiliency/diagrams/resiliency.drawio), page 4.*

## Time-outs

Every remote call needs a time-out. Without one, a caller waiting on a hung dependency holds a thread, a connection or memory indefinitely; enough such calls exhaust the caller's resources and it fails too, which is how cascading failures spread. Many client libraries have no time-out or a very long one by default (Python's `requests` waits forever unless you pass `timeout`), so set them explicitly.

Choose values from data: set the time-out somewhat above the dependency's normal p99 or p99.9 latency, so healthy calls rarely time out while hung calls are cut off. Set both a connect time-out (short, often 1 second or less) and a read or overall time-out. For call chains, use an overall deadline: the edge sets a budget (say 2 seconds) and each hop passes the remaining time down, so a deep service does not keep working on a request the user has abandoned. gRPC propagates deadlines natively. Log and count time-outs, because they are early signals of trouble. In interviews, give actual numbers and explain deadline propagation.

```python
clock_ms = 0                                       # simulated clock, so the output is stable

def call(service_ms, deadline_ms):
    global clock_ms
    remaining = deadline_ms - clock_ms
    if remaining <= 0:
        return "skipped: deadline already passed"
    if service_ms > remaining:
        clock_ms = deadline_ms
        return f"timed out after {remaining} ms"
    clock_ms += service_ms
    return "ok"

deadline = clock_ms + 300                          # 300 ms budget set at the edge
print(call(100, deadline), "|", call(400, deadline), "|", call(50, deadline))
# Output:
# ok | timed out after 200 ms | skipped: deadline already passed
```

Put a time-out on every remote call, choose it from measured latency, and propagate an overall deadline so no hop works on an abandoned request.

![Time-outs](/content/15_Building_Microservices/12_Resiliency/diagrams/resiliency-5-time-outs.png)

*Source: [`diagrams/resiliency.drawio`](/content/15_Building_Microservices/12_Resiliency/diagrams/resiliency.drawio), page 5.*

## Retries

Many failures are transient: a dropped connection, a pod being replaced, a brief overload. Retrying such calls often succeeds. But retries must be controlled. Only retry operations that are safe to repeat (idempotent, or protected by an idempotency key) and errors that might be transient (time-outs, 503, 429, connection resets), not 400s. Wait between attempts with exponential backoff and random jitter, so thousands of clients do not retry in lockstep and hammer a recovering service. AWS's architecture guidance recommends full jitter: a random wait between zero and the exponential cap.

Retries multiply load: if each of three layers retries three times, one user request can become 27 calls to the bottom service during an outage, a retry storm. Retry at one layer only, usually closest to the failing call, cap attempts (two or three), use a retry budget (for example retries may add at most 10% extra load), and make sure the total fits within the caller's time-out. In interviews, name backoff, jitter, idempotency and retry amplification. See [timeouts and retries](#09_System_Design_Interview/15_Distributed_System_Failure_Modes/concepts/timeouts-and-retries).

```python
import random

random.seed(7)
def backoff_ms(attempt, base=100, cap=2000):
    return random.uniform(0, min(cap, base * 2 ** attempt))      # full jitter

print([round(backoff_ms(a)) for a in range(4)])
layers, attempts_per_layer = 3, 3
print("calls to the bottom service per user request:", attempts_per_layer ** layers)
# Output:
# [32, 30, 260, 58]
# calls to the bottom service per user request: 27
```

Retry only safe operations on transient errors, with capped attempts, exponential backoff and jitter, and at one layer, to avoid retry storms.

![Retries](/content/15_Building_Microservices/12_Resiliency/diagrams/resiliency-6-retries.png)

*Source: [`diagrams/resiliency.drawio`](/content/15_Building_Microservices/12_Resiliency/diagrams/resiliency.drawio), page 6.*

## Bulkheads

A bulkhead, named after the watertight compartments in a ship's hull, isolates resources so a failure in one area cannot sink the whole system. In a service, this usually means separate pools: a separate connection pool or thread pool per downstream dependency, so a slow recommendations service can exhaust only its own 10 connections, not the 200 that checkout needs. In Java, Resilience4j provides semaphore and thread-pool bulkheads; in other stacks, separate HTTP client instances with bounded pools or semaphores do the same.

Bulkheads apply at larger scales too: separate instance groups for internal and external traffic, separate queues and consumers for high- and low-priority work, separate clusters or cells for different customer groups. Load shedding is a related idea: when overloaded, reject excess work quickly (HTTP 503 or 429) rather than accepting everything and slowing down for everyone. In interviews, describe bulkheads as limiting the blast radius of resource exhaustion, and give a concrete example with pool sizes. It is one of the cheapest stability patterns to apply.

```python
import threading

pools = {"recommendations": threading.BoundedSemaphore(2), "pricing": threading.BoundedSemaphore(5)}

def try_call(dep):
    if not pools[dep].acquire(blocking=False):
        return f"{dep}: rejected (bulkhead full)"
    return f"{dep}: call started"                 # release() when the call finishes

print([try_call("recommendations") for _ in range(3)])
print(try_call("pricing"))                         # unaffected by the slow dependency
# Output:
# ['recommendations: call started', 'recommendations: call started', 'recommendations: rejected (bulkhead full)']
# pricing: call started
```

Bulkheads give each dependency or workload its own bounded resources, so exhaustion in one place cannot drain capacity needed elsewhere.

![Bulkheads](/content/15_Building_Microservices/12_Resiliency/diagrams/resiliency-7-bulkheads.png)

*Source: [`diagrams/resiliency.drawio`](/content/15_Building_Microservices/12_Resiliency/diagrams/resiliency.drawio), page 7.*

## Circuit breakers

A circuit breaker stops calling a dependency that is clearly failing. While closed, calls pass through and failures are counted. When failures cross a threshold (for example 50% of the last 20 calls, or 5 consecutive time-outs), the breaker opens: further calls fail immediately without touching the network, which protects both the caller's resources and the struggling dependency. After a cool-down, the breaker goes half-open and lets a few trial calls through; if they succeed it closes, otherwise it opens again.

Failing fast lets callers use their fallback at once instead of waiting for time-outs, and gives the dependency room to recover. Libraries include Resilience4j (Java), Polly (.NET) and pybreaker (Python); Envoy and Istio provide outlier detection and connection limits that act similarly at the proxy level. Tune thresholds with care, expose breaker state as a metric, and alert when breakers open. Breakers can also serve as a manual switch to take a dependency out of service during maintenance. In interviews, draw the three states and say what the caller does while the breaker is open. See [circuit breaker pattern](#09_System_Design_Interview/03_High_Availability_and_Reliability/concepts/circuit-breaker-pattern).

```python
class CircuitBreaker:
    def __init__(self, threshold=3, cooldown=2):
        self.failures, self.threshold, self.cooldown, self.state, self.opened_at = 0, threshold, cooldown, "closed", None

    def call(self, fn, now):
        if self.state == "open" and now - self.opened_at >= self.cooldown:
            self.state = "half-open"
        if self.state == "open":
            return "fail fast"
        try:
            result = fn(); self.failures, self.state = 0, "closed"; return result
        except Exception:
            self.failures += 1
            if self.state == "half-open" or self.failures >= self.threshold:
                self.state, self.opened_at = "open", now
            return "error"

def broken(): raise TimeoutError
cb = CircuitBreaker()
print([cb.call(broken, t) for t in range(4)], cb.call(lambda: "ok", now=6), cb.state)
# Output:
# ['error', 'error', 'error', 'fail fast'] ok closed
```

A circuit breaker opens after repeated failures so callers fail fast and use fallbacks, then probes in half-open state before closing again.

![Circuit breakers](/content/15_Building_Microservices/12_Resiliency/diagrams/resiliency-8-circuit-breakers.png)

*Source: [`diagrams/resiliency.drawio`](/content/15_Building_Microservices/12_Resiliency/diagrams/resiliency.drawio), page 8.*

## Isolation and redundancy

Isolation means one service's problems do not leak into another's runtime. Separate processes, containers with resource limits, separate databases and separate hosts all reduce the chance that a memory leak, a full disk or a noisy query in one service affects others. Asynchronous communication isolates in time: a consumer that is down does not stop the producer. The more isolated services are, the less coordination is needed when one of them fails, at the cost of more infrastructure to run.

Redundancy means having more than one of everything that can fail: several instances of each service behind a load balancer, database replicas with automatic failover, replicas spread across availability zones. Redundancy only helps if failures are independent: three instances on one host, or three replicas sharing one power supply, fail together. Also check that failover works by testing it, because untested failover often fails when it is finally needed. In interviews, calculate availability with redundancy, and immediately state the independence assumption behind the calculation.

```python
single = 0.99
for n in (1, 2, 3):
    print(f"{n} independent instance(s): {1 - (1 - single) ** n:.4%}")
print("3 instances on one host (correlated): ~99.0000%")
# Output:
# 1 independent instance(s): 99.0000%
# 2 independent instance(s): 99.9900%
# 3 independent instance(s): 99.9999%
# 3 instances on one host (correlated): ~99.0000%
```

Isolate services so failures stay local, and add redundancy only where copies fail independently, because correlated copies give no real protection.

![Isolation and redundancy](/content/15_Building_Microservices/12_Resiliency/diagrams/resiliency-9-isolation-and-redundancy.png)

*Source: [`diagrams/resiliency.drawio`](/content/15_Building_Microservices/12_Resiliency/diagrams/resiliency.drawio), page 9.*

## Middleware

Middleware such as message brokers can make systems more robust by decoupling producers from consumers. A queue between `orders` and `invoicing` means invoicing can be down for an hour without losing orders or blocking checkout: messages wait, then get processed. Brokers also offer retries, dead-letter queues and buffering of load spikes, all of which you would otherwise build yourself.

But middleware is itself a system that can fail, and it is shared by many services, so its failure has a large blast radius. Run it with redundancy (a Kafka cluster with replication factor 3 across zones, RabbitMQ quorum queues, or a managed service such as SQS), monitor it closely, and know its failure behavior: what happens to producers when the broker is unreachable? Many client libraries buffer in memory and lose messages if the process dies, which the transactional outbox pattern avoids by storing outgoing messages in the service's own database first. In interviews, present the broker as both a resilience tool and a dependency that needs its own resilience plan. See [transactional outbox](#09_System_Design_Interview/11_Message_Queues_and_Async_Processing/concepts/transactional-outbox).

```python
import sqlite3

db = sqlite3.connect(":memory:")
db.execute("create table orders(id int)")
db.execute("create table outbox(id integer primary key, payload text, sent int default 0)")
with db:                                            # order and message saved atomically
    db.execute("insert into orders values (17)")
    db.execute("insert into outbox(payload) values ('OrderPlaced:17')")

broker_up = False
pending = db.execute("select payload from outbox where sent = 0").fetchall()
print("broker down, kept for retry:" if not broker_up else "sent:", pending)
# Output:
# broker down, kept for retry: [('OrderPlaced:17',)]
```

Brokers decouple services in time and absorb spikes, but they are shared dependencies that need their own redundancy and an outbox to avoid losing messages.

![Middleware](/content/15_Building_Microservices/12_Resiliency/diagrams/resiliency-10-middleware.png)

*Source: [`diagrams/resiliency.drawio`](/content/15_Building_Microservices/12_Resiliency/diagrams/resiliency.drawio), page 10.*

## Idempotency

An operation is idempotent if doing it twice has the same effect as doing it once. Setting an order's status to `SHIPPED` is naturally idempotent; adding 10 loyalty points is not. Idempotency matters because retries, at-least-once message delivery and client double-clicks all cause repeated requests, and you often cannot tell whether a first attempt succeeded.

Make non-idempotent operations safe with an idempotency key: the client generates a unique key per logical operation and sends it with each attempt (Stripe's API uses an `Idempotency-Key` header). The server records the key with the result, ideally in the same transaction as the change, and returns the stored result for repeats instead of acting again. For messages, deduplicate by message ID. Keys need an expiry policy and must be scoped per client so that two clients cannot collide. Design operations to be naturally idempotent where possible, for example "set balance reservation for order 17 to 50" instead of "add 50 to reservations". In interviews, make retries safe before adding them. See [idempotency](#09_System_Design_Interview/10_Networking_and_Communication/concepts/idempotency).

```python
import sqlite3

db = sqlite3.connect(":memory:")
db.execute("create table points(customer text, total int)")
db.execute("create table idem(key text primary key, result text)")
db.execute("insert into points values ('c1', 0)")

def award(customer, n, key):
    with db:
        row = db.execute("select result from idem where key = ?", (key,)).fetchone()
        if row: return row[0]
        db.execute("update points set total = total + ? where customer = ?", (n, customer))
        db.execute("insert into idem values (?, ?)", (key, f"awarded {n}"))
        return f"awarded {n}"

print(award("c1", 10, "order-17"), award("c1", 10, "order-17"), db.execute("select total from points").fetchone())
# Output:
# awarded 10 awarded 10 (10,)
```

Make repeated requests harmless with naturally idempotent operations or idempotency keys stored alongside the change, so retries and redeliveries are safe.

![Idempotency](/content/15_Building_Microservices/12_Resiliency/diagrams/resiliency-11-idempotency.png)

*Source: [`diagrams/resiliency.drawio`](/content/15_Building_Microservices/12_Resiliency/diagrams/resiliency.drawio), page 11.*

## Spreading your risk

Redundancy only helps if copies do not fail together, so spread them across failure domains. In the cloud, run instances across at least two, preferably three, availability zones in a region; zones have separate power, cooling and networking, and providers design them to fail independently. Kubernetes topology spread constraints and pod anti-affinity keep replicas of one service off the same node and zone. Use managed databases in multi-zone configurations.

For even higher availability, use several regions, but that is much harder: data replication across regions adds latency and consistency problems, and failover must be practiced. Look for hidden shared dependencies too: one DNS provider, one identity provider, one region's control plane, one CI system or one certificate. Several large outages have come from such single points rather than from servers. Also check contracts with suppliers: a hosting provider's SLA may not cover what you assume. In interviews, say how many zones you use, how replicas are spread and which shared dependencies remain.

```python
replicas = [("orders-1", "zone-a"), ("orders-2", "zone-a"), ("orders-3", "zone-b")]
def survives_zone_loss(replicas):
    zones = {z for _, z in replicas}
    return all(any(z2 != z for _, z2 in replicas) for z in zones), sorted(zones)

ok, zones = survives_zone_loss(replicas)
print("zones used:", zones, "| survives any single zone loss:", ok)
print("but losing zone-a removes", sum(z == "zone-a" for _, z in replicas), "of 3 replicas")
# Output:
# zones used: ['zone-a', 'zone-b'] | survives any single zone loss: True
# but losing zone-a removes 2 of 3 replicas
```

Spread redundant copies across zones and other failure domains, and look for hidden shared dependencies that would take every copy down together.

![Spreading your risk](/content/15_Building_Microservices/12_Resiliency/diagrams/resiliency-12-spreading-your-risk.png)

*Source: [`diagrams/resiliency.drawio`](/content/15_Building_Microservices/12_Resiliency/diagrams/resiliency.drawio), page 12.*

## The CAP theorem

The CAP theorem, conjectured by Eric Brewer and proved by Seth Gilbert and Nancy Lynch in 2002, says that when a network partition separates replicas of data, a system must choose between consistency (every read sees the latest write, in the strong, linearizable sense) and availability (every request to a non-failed node gets a non-error response). It cannot guarantee both during the partition.

Sacrificing consistency (AP) means both sides of the partition keep accepting reads and writes, and data diverges until the partition heals, after which conflicts must be resolved. Shopping carts, likes and many caches can live with that. Sacrificing availability (CP) means the side without a majority refuses requests, so it never returns stale or conflicting data; systems built on consensus such as etcd, ZooKeeper and Consul's catalog behave this way, as do the leader-based writes of many databases. Sacrificing partition tolerance is not a real option in a distributed system: networks do partition, so the choice only concerns what to do when they do. In interviews, define C and A precisely, as most people use them loosely.

```python
def write(side_has_majority, mode):
    if mode == "CP":
        return "accepted" if side_has_majority else "rejected (stay consistent)"
    return "accepted (may conflict later)"

for mode in ("CP", "AP"):
    print(mode, "| majority side:", write(True, mode), "| minority side:", write(False, mode))
# Output:
# CP | majority side: accepted | minority side: rejected (stay consistent)
# AP | majority side: accepted (may conflict later) | minority side: accepted (may conflict later)
```

During a network partition a replicated system must give up either strong consistency or availability, and partition tolerance itself is not optional.

![The CAP theorem](/content/15_Building_Microservices/12_Resiliency/diagrams/resiliency-13-the-cap-theorem.png)

*Source: [`diagrams/resiliency.drawio`](/content/15_Building_Microservices/12_Resiliency/diagrams/resiliency.drawio), page 13.*

## AP or CP in practice

The choice is rarely all or nothing. Within one system, different data can make different choices: a stock count for a limited-edition sale may need CP behavior, while the product catalog and reviews can be AP. Even within a database, settings choose per request: Cassandra and DynamoDB let you pick consistency levels (for example `QUORUM` or strongly consistent reads), trading latency and availability for consistency per operation. Also remember that partitions are rare; most of the time the real trade-off is between latency and consistency, which the PACELC formulation makes explicit.

In the real world, the business often already tolerates inconsistency. A shop may sell an item that turns out to be out of stock and apologize with a voucher; a bank may allow a small overdraft during an outage and reconcile later. Compensation and reconciliation, not perfect consistency, are how many businesses work. When choosing, ask what the cost of a wrong answer is versus the cost of no answer. In interviews, pick AP or CP per piece of data and justify it with business impact. See [eventual consistency](#09_System_Design_Interview/09_Consistency_and_Replication/concepts/eventual-consistency).

```text
data                          choice  reason
----------------------------  ------  -------------------------------------------------
limited stock (100 units)     CP      overselling is expensive; refuse during partition
product catalog, reviews      AP      slightly stale data is harmless
shopping cart                 AP      merge conflicting carts later
account balance (bank)        CP*     *with an agreed offline limit, reconciled later
```

Choose consistency or availability per piece of data based on the cost of a wrong answer versus no answer, and remember businesses often reconcile instead.

![AP or CP in practice](/content/15_Building_Microservices/12_Resiliency/diagrams/resiliency-14-ap-or-cp-in-practice.png)

*Source: [`diagrams/resiliency.drawio`](/content/15_Building_Microservices/12_Resiliency/diagrams/resiliency.drawio), page 14.*

## Chaos engineering and game days

Chaos engineering is the practice of running experiments on a system to build confidence that it can withstand turbulent conditions. An experiment has a hypothesis ("if one of three `orders` pods is killed, checkout error rate stays under 0.1%"), a steady-state metric to watch, a controlled fault (kill a pod, add 300 ms latency, drop traffic to a dependency, fail a zone) and a stop condition. Netflix's Chaos Monkey popularized it; Chaos Mesh, LitmusChaos, Gremlin and AWS Fault Injection Service are common tools.

Game days are scheduled exercises where a team simulates a failure, such as losing the primary database or a whole region, and practices the response, often in a staging environment at first. They test people and runbooks as much as software. Production experiments come next, starting small (one instance, a fraction of traffic) with an easy abort. The goal goes beyond robustness: experiments improve observability, teach teams how the system really behaves, and build the skills needed to handle surprises, which is graceful extensibility. In interviews, describe one concrete experiment with its hypothesis, metric and abort condition.

```python
import random

random.seed(3)
pods = ["orders-1", "orders-2", "orders-3"]
victim = random.choice(pods)
alive = [p for p in pods if p != victim]
error_rate = 0.0004 if len(alive) >= 2 else 0.2         # observed during the experiment
hypothesis_holds = error_rate < 0.001
print(f"killed {victim}; error rate {error_rate:.2%}; hypothesis {'holds' if hypothesis_holds else 'FAILED: abort'}")
# Output:
# killed orders-1; error rate 0.04%; hypothesis holds
```

Chaos engineering tests resilience with controlled, hypothesis-driven fault injection, and game days rehearse how people respond to major failures.

![Chaos engineering and game days](/content/15_Building_Microservices/12_Resiliency/diagrams/resiliency-15-chaos-engineering-and-game-days.png)

*Source: [`diagrams/resiliency.drawio`](/content/15_Building_Microservices/12_Resiliency/diagrams/resiliency.drawio), page 15.*

## Blame and learning from failure

When something goes wrong, organizations that look for someone to blame learn less. People hide mistakes, avoid risky but necessary changes, and stop reporting near misses, so the same failures happen again. Most incidents in complex systems have several contributing causes, such as a confusing tool, a missing alert, time pressure and an untested assumption, not one careless person.

A blameless post-incident review asks what happened, why it made sense to the people involved at the time, and what would make the system safer, then tracks the resulting actions. Google's SRE practices and Etsy's writing on blameless postmortems made this mainstream. It does not mean no accountability; it means accountability for learning and improving, not for punishment. To summarize this topic: understand the kinds of resiliency, accept that failure is everywhere, set targets per service, degrade gracefully, apply time-outs, retries, bulkheads, circuit breakers, isolation, redundancy and idempotency, spread risk across failure domains, choose AP or CP per piece of data, experiment with chaos, and learn without blame. In interviews, mention post-incident reviews as part of resilience.

```text
blameful review                     blameless review
----------------------------------  ----------------------------------------------
"who ran the bad command?"          "why did the tool allow that command in prod?"
action: retrain the engineer        action: add confirmation, safer default, alert
outcome: fewer reports next time    outcome: near misses reported and fixed early
```

Blameless reviews treat incidents as system problems to learn from, which surfaces more information and makes the organization more resilient over time.

![Blame and learning from failure](/content/15_Building_Microservices/12_Resiliency/diagrams/resiliency-16-blame-and-learning-from-failure.png)

*Source: [`diagrams/resiliency.drawio`](/content/15_Building_Microservices/12_Resiliency/diagrams/resiliency.drawio), page 16.*
