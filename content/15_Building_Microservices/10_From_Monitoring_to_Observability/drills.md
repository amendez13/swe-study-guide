# From Monitoring to Observability — Drills

Answer each drill before reading its answer.

## First five minutes

Users report that checkout is slow. You have 25 services. Describe what you look at, in order, in the first five minutes.

**Answer**

Confirm the symptom with the checkout SLI (latency percentiles and error rate at the edge) and when it started. Open slow traces for `POST /checkout` from that period and see which span dominates. Jump from that span's service to its metrics (saturation: pool waits, CPU, queue depth) and to logs filtered by the trace IDs. Check recent deploys and config changes around the start time. This works only if logs, metrics and traces share trace IDs and standard labels. See [why production gets harder with microservices](#15_Building_Microservices/10_From_Monitoring_to_Observability/concepts/why-production-gets-harder-with-microservices) and [distributed tracing: how it works](#15_Building_Microservices/10_From_Monitoring_to_Observability/concepts/distributed-tracing-how-it-works).

## Fix the cardinality explosion

After a release, Prometheus memory usage grows tenfold and queries time out. The diff added this metric. What is wrong, and how do you keep the information?

```python
from math import prod

labels_before = {"route": 40, "status": 5}
labels_after = {"route": 40, "status": 5, "user_id": 250_000}
print(prod(labels_before.values()), prod(labels_after.values()))
# Output:
# 200 50000000
```

**Answer**

Adding `user_id` as a label multiplies the number of time series by the number of users (200 to 50 million). Remove the label; keep per-user detail in logs, trace attributes or wide events, which handle high cardinality. If you need per-customer reliability, aggregate to a bounded label such as plan tier or region. See [metrics aggregation and cardinality](#15_Building_Microservices/10_From_Monitoring_to_Observability/concepts/metrics-aggregation-and-cardinality).

## The broken trace

Traces show `gateway` and `orders` spans, but `orders` publishes to Kafka and the spans from `fulfilment`, which consumes the message, appear as separate traces. What is missing?

**Answer**

Trace context is not propagated through the broker. The producer must inject the `traceparent` into Kafka message headers, and the consumer must extract it and start its processing span as a child (or a linked span) of that context. OpenTelemetry's Kafka instrumentation does this; hand-rolled producers and consumers often forget it. See [implementing distributed tracing](#15_Building_Microservices/10_From_Monitoring_to_Observability/concepts/implementing-distributed-tracing).

## Write the SLO

Turn "login should be fast and reliable" into one SLI and SLO, and state the error budget for 30 days at 4 million logins.

**Answer**

SLI: the share of login requests, measured at the load balancer, that return a non-5xx response within 500 ms. SLO: 99.9% over a rolling 30 days. Error budget: 0.1% of 4,000,000 = 4,000 bad logins in 30 days. The SLA offered to customers, if any, should be looser, for example 99.5%. See [SLAs, SLOs and SLIs](#15_Building_Microservices/10_From_Monitoring_to_Observability/concepts/slas-slos-and-slis) and [error budgets](#15_Building_Microservices/10_From_Monitoring_to_Observability/concepts/error-budgets).

## Prune the pager

The on-call engineer received 140 pages last week: CPU above 80% on any host, every pod restart, disk above 75%, any 5xx response, and the checkout SLO burn rate. Rewrite the alerting policy.

**Answer**

Page only on user-facing symptoms that need action now: SLO burn-rate alerts (fast burn over 1 hour confirmed by a 5-minute window) for checkout and other key journeys. Turn CPU, single pod restarts and disk at 75% into tickets or dashboard signals, alert on disk only when it will fill within hours, and replace "any 5xx" with error-rate SLOs. Attach a runbook to every page and review alert usefulness after each shift. See [alerting without alert fatigue](#15_Building_Microservices/10_From_Monitoring_to_Observability/concepts/alerting-without-alert-fatigue).

## All green, no orders

At 12:01 every service dashboard is green, but orders per minute drop from 60 to 12. What kind of monitoring caught this, and what could the cause be?

**Answer**

Semantic (business-level) monitoring: it checks the outcome rather than component health. Causes that leave components healthy include a front-end bug that stops the buy button from submitting, a misrouted event so orders never reach the orders service, a payment provider rejecting a card type, or a feature flag switched on by mistake. Real user monitoring (JavaScript errors) and synthetic checkouts would help locate it. See [semantic monitoring and real user monitoring](#15_Building_Microservices/10_From_Monitoring_to_Observability/concepts/semantic-monitoring-and-real-user-monitoring).

## Spot the low-traffic blind spot

A B2B service gets almost no traffic between 22:00 and 06:00. An expired certificate broke it at 23:10; nobody noticed until 08:30. What would have caught it earlier?

**Answer**

A synthetic transaction that exercises the main journey every minute or few minutes from outside, with an alert after two consecutive failures. Error-rate alerts need traffic to fire, so quiet periods need synthetic traffic. Certificate expiry should also be monitored directly, days in advance. See [testing in production as an observability tool](#15_Building_Microservices/10_From_Monitoring_to_Observability/concepts/testing-in-production-as-an-observability-tool).

## Plan observability for a new platform

You are starting a platform of 10 new services with a team of 12. What do you set up first, and what do you standardize?

**Answer**

In order: structured JSON logs to stdout with aggregated storage and a trace ID on every line; RED metrics per endpoint with standard labels (`service`, `version`, `environment`); OpenTelemetry tracing exported through a Collector; SLOs with burn-rate alerts for two or three key journeys; then synthetic checks. Standardize field and metric names, propagation, health endpoints and dashboard templates through a service template so every new service is observable on day one. See [the expert in the machine and getting started](#15_Building_Microservices/10_From_Monitoring_to_Observability/concepts/the-expert-in-the-machine-and-getting-started) and [chaos engineering and standardization](#15_Building_Microservices/10_From_Monitoring_to_Observability/concepts/chaos-engineering-and-standardization).
