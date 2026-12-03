# Resiliency

How to keep a system of services working when parts fail: what resiliency means, setting targets, degrading gracefully, the stability patterns, spreading risk, the CAP trade-off, chaos engineering and blameless learning.

## Key points

- **Four kinds** — robustness, rebound, graceful extensibility, sustained adaptability.
- **Failure is normal** — design every interaction for failure; automate recovery.
- **Targets** — availability, latency and durability per service from business impact.
- **Degradation** — critical versus optional dependencies; fallbacks agreed with product.
- **Time-outs** — on every call; from measured percentiles; propagate deadlines.
- **Retries** — transient errors, safe operations, backoff with jitter, one layer, budgets.
- **Bulkheads** — separate bounded pools per dependency or workload; shed load.
- **Circuit breakers** — closed, open, half-open; fail fast and fall back.
- **Isolation and redundancy** — independent copies; correlated copies do not help.
- **Middleware** — brokers decouple in time but need their own redundancy; outbox.
- **Idempotency** — natural idempotency or idempotency keys stored with the change.
- **Spreading risk** — multiple zones, topology spread, hidden shared dependencies.
- **CAP** — during partitions choose consistency or availability, per piece of data.
- **Chaos and game days** — hypothesis-driven fault injection; rehearse response.
- **Blame** — blameless reviews produce learning and safer systems.

## Example

Exponential backoff with full jitter for three retries:

```python
import random

random.seed(1)
print([round(random.uniform(0, min(2000, 100 * 2 ** a))) for a in range(3)])
# Output:
# [13, 169, 306]
```

Random waits under a growing cap keep many clients from retrying in lockstep.

## Prerequisites

- [Topic 4](#15_Building_Microservices/04_Microservice_Communication_Styles/concepts/synchronous-blocking-disadvantages-and-where-to-use-it): why synchronous chains cascade.
- [Topic 10](#15_Building_Microservices/10_From_Monitoring_to_Observability/concepts/slas-slos-and-slis): SLOs.
- Helpful: [cascading failures](#09_System_Design_Interview/15_Distributed_System_Failure_Modes/concepts/cascading-failures) and [partial failures](#09_System_Design_Interview/15_Distributed_System_Failure_Modes/concepts/partial-failures) in the system-design course.
