# Defining Nonfunctional Requirements

Turn "fast, reliable, scalable and maintainable" into numbers you can design and test against. The social-feed example shows how a load parameter drives a design and how every fix moves cost somewhere else.

## Key points

- **Functional versus nonfunctional** — what it does versus how well; state the latter as measurable targets.
- **Timeline modeling** — a read-time join is simple but costs followees times readers.
- **Fan-out on write** — precompute timelines; skip high-follower accounts and merge them at read time.
- **Response time** — network plus queueing plus service time; queueing explodes near full utilization.
- **Percentiles** — report p50/p95/p99, not the mean; compute from histograms.
- **SLIs, SLOs, SLAs** — measured value, target, contract; error budgets govern risk.
- **Tail amplification** — fan-out to N backends makes their p99 common; hedge, time out, reduce fan-out.
- **Faults versus failures** — tolerate component faults so the service does not fail; test with fault injection.
- **Hardware versus software faults** — independent (replicate) versus correlated (limit blast radius).
- **Humans** — canaries, fast rollback, validation, blameless postmortems.
- **Load parameters** — requests per second, read/write ratio, fan-out, data growth, with peaks.
- **Architectures** — shared-memory, shared-disk, shared-nothing.
- **Scalability principles** — scale the measured bottleneck; redesign at each order of magnitude.
- **Maintainability** — operability, simplicity through abstraction, evolvability through expand-then-contract changes.

## Example

Measure a tail before you optimize it:

```python
import random, statistics
random.seed(1)
lat = [random.expovariate(1 / 20) for _ in range(10_000)]   # mean 20 ms service
q = statistics.quantiles(lat, n=100)
print(f"p50={q[49]:.0f} ms  p99={q[98]:.0f} ms")
# Output:
# p50=14 ms  p99=94 ms
```

Even with no outliers at all, an exponential distribution's p99 is about 6.6 times its median (ln 100 / ln 2).

## Prerequisites

- [Topic 1](#14_Designing_Data_Intensive_Applications/01_Trade_Offs_in_Data_Systems_Architecture): OLTP versus OLAP, derived data.
- Basic statistics: median and percentiles.
- Helpful: [describing load](#09_System_Design_Interview/02_Scalability_Fundamentals/concepts/describing-load) and [availability and the nines](#09_System_Design_Interview/03_High_Availability_and_Reliability/concepts/availability-and-the-nines) in the system-design course.
