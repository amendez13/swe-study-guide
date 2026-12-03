# From Monitoring to Observability

How to understand a running system of many services: aggregated logs, metrics and traces, SLOs and error budgets, alerting that people trust, business-level monitoring, production testing, and how to choose tools and get started.

## Key points

- **Production pain** — symptoms appear far from causes; you must follow a request across services.
- **Scaling the problem** — one server, many instances, many services: aggregation becomes mandatory.
- **Observability** — answering new questions from rich, connected telemetry; pillars are a checklist, not a goal.
- **Logs** — aggregate first; structured JSON with shared fields; correlation IDs; clocks are approximate.
- **Metrics** — cheap time series; every label multiplies series; keep IDs out of labels.
- **Tracing** — spans with parent IDs; `traceparent` propagation, including through brokers; sampling.
- **OpenTelemetry** — SDKs, auto-instrumentation, OTLP and the Collector.
- **SLI, SLO, SLA** — user-centered measure, internal target, looser contract.
- **Error budgets** — allowed failure; spend on change; alert on burn rate.
- **Alerting** — page on user-facing symptoms with runbooks; prune noise.
- **Semantic monitoring and RUM** — business outcomes and real user experience.
- **Production testing** — synthetic transactions, smoke tests, canaries, A/B tests, parallel runs.
- **Standards and tools** — shared fields and RED metrics; tools that are open, connected, real-time and affordable.
- **Getting started** — logs, metrics, traces, SLOs, then synthetic and business checks.

## Example

Compute an error budget and how much is left:

```python
slo, requests, failed = 0.995, 2_000_000, 6_500
budget = round((1 - slo) * requests)
print(budget, f"{1 - failed / budget:.0%} left")
# Output:
# 10000 35% left
```

With 35% of the budget left mid-window, the team can still ship but should watch the burn rate.

## Prerequisites

- [Topic 1](#15_Building_Microservices/01_What_Are_Microservices/concepts/log-aggregation-and-distributed-tracing): why logs and traces enable microservices.
- [Topic 9](#15_Building_Microservices/09_Testing/concepts/testing-in-production): testing in production.
- Helpful: [centralized logs](#09_System_Design_Interview/25_Observability/concepts/centralized-logs) and [business metrics](#09_System_Design_Interview/25_Observability/concepts/business-metrics) in the system-design course.
