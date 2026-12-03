# What Are Microservices?

What a microservice is, the properties that matter (independent deployability, domain boundaries, owned state), the kinds of monolith, the technology that makes many services practical, and the benefits and costs you must weigh.

## Key points

- **Definition** — an independently deployable service around one business capability, reached only through its interface; SOA with owned data and smart endpoints.
- **Independent deployability** — the core property; keep changes backward compatible so a service ships alone.
- **Domain boundaries** — split by business capability, not by technical layer, so most changes touch one service.
- **Owned state** — no shared databases; share data through APIs or events.
- **Size** — set by ownership and reason to change, not line counts; grow the number of services with your automation.
- **Organization** — one team owns a service end to end; the system drifts toward the org chart.
- **Monoliths** — single-process, modular and distributed; the modular monolith is a strong default, the distributed monolith the worst of both.
- **Enabling technology** — log aggregation, tracing, containers, Kubernetes, streaming, cloud and serverless make many services affordable.
- **Benefits** — technology choice, robustness, targeted scaling, small releases, team alignment, composability.
- **Pain points** — developer experience, tool sprawl, cost, reporting, troubleshooting, security, testing, latency, consistency.
- **Fit** — poor for small teams, unstable domains and customer-installed software; good for many teams and uneven scaling.

## Example

Count how often services are released together to find lockstep coupling:

```python
from collections import Counter
from itertools import combinations

releases = [{"orders", "payments"}, {"catalog"}, {"orders", "payments", "shipping"}, {"orders", "payments"}]
pairs = Counter(p for r in releases for p in combinations(sorted(r), 2))
print(pairs.most_common(1))
# Output:
# [(('orders', 'payments'), 3)]
```

Services that always ship together are candidates for merging or for looser contracts.

## Prerequisites

- Basic HTTP APIs and relational databases.
- Helpful: [monolith or microservices](#09_System_Design_Interview/12_Microservices_and_System_Decomposition/concepts/monolith-or-microservices) and [service boundaries](#09_System_Design_Interview/12_Microservices_and_System_Decomposition/concepts/service-boundaries) in the system-design course.
