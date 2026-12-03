# Scaling

How to handle more load and data: the four axes of scaling and how to combine them, starting small, CQRS and event sourcing, caching and its invalidation, autoscaling, and knowing when to redesign.

## Key points

- **Four axes** — vertical, horizontal duplication, data partitioning, functional decomposition; measure the bottleneck first.
- **Vertical** — simple, no code changes; limited by the largest machine and by parallelism; one failure domain.
- **Horizontal duplication** — stateless copies behind a balancer or on a queue; the database becomes the next bottleneck.
- **Partitioning** — scales data and writes; cross-partition queries, transactions and hot keys are the costs.
- **Functional decomposition** — targeted scaling and technology per function; slowest and costliest.
- **Combining** — different axes for different parts, added step by step.
- **Start small** — simple design, measure, start slow changes early.
- **CQRS and event sourcing** — separate read and write models; history as events; eventual consistency.
- **Why cache** — performance, scale, robustness; watch the hit ratio.
- **Where** — client, server side, whole-request; each layer adds staleness.
- **Invalidation** — TTL, conditional GETs, notifications, write-through, write-behind.
- **Golden rule** — cache in as few places as possible; agree freshness with the business.
- **Poisoning** — key on every input; no personal data in shared caches; purge quickly.
- **Autoscaling** — metric or schedule driven; min, max and downstream limits.
- **Starting again** — outgrowing a design is normal; rebuild incrementally.

## Example

A conditional GET that avoids resending unchanged data:

```python
versions = {"A1": 7}
def get(sku, if_none_match=None):
    etag = f'"v{versions[sku]}"'
    return (304, etag) if if_none_match == etag else (200, etag)

status, etag = get("A1")
print(status, get("A1", etag)[0])
versions["A1"] += 1
print(get("A1", etag)[0])
# Output:
# 200 304
# 200
```

The client revalidates cheaply until the version changes.

## Prerequisites

- [Topic 8](#15_Building_Microservices/08_Deployment): instances, databases and Kubernetes.
- [Topic 12](#15_Building_Microservices/12_Resiliency): redundancy and stability patterns.
- Helpful: [cache-aside lazy loading](#09_System_Design_Interview/05_Caching/concepts/cache-aside-lazy-loading) and [cache stampede protection](#09_System_Design_Interview/05_Caching/concepts/cache-stampede-protection) in the system-design course.
