# From Monitoring to Observability

## Why production gets harder with microservices

In a monolith, a problem usually has one place to look: one process, one log file, one stack trace. In a microservice system, a single user request may cross ten services, three queues and four databases, each running several instances. When something goes wrong, the symptom (slow checkout) appears far from the cause (a saturated connection pool in a pricing dependency), and the first minutes of an incident are often spent working out where to look at all.

That uncertainty causes disruption, pressure and confusion during incidents: several teams join a call, each checks its own dashboards, each sees "green" for its own service, and nobody can see the request end to end. Failures are also more varied: partial outages, slow dependencies, retries that amplify load, and problems that only affect one customer segment. The answer is not more dashboards. It is telemetry designed so you can follow a request across services and ask new questions during an incident. In interviews, describe the first five minutes of debugging a slow request in a distributed system, and what data you need for it.

```text
symptom seen by users        where the cause actually was
---------------------------  -------------------------------------------------
checkout p99 = 4 s           pricing -> tax client pool exhausted (max 10 conns)
2% of logins fail            one of 6 identity pods had a stale signing key
search results missing       indexer consumer lag of 3 hours after a redeploy
```

With many services, symptoms appear far from causes, so telemetry must let you follow a request across the whole system.

![Why production gets harder with microservices](/content/15_Building_Microservices/10_From_Monitoring_to_Observability/diagrams/observability-1-why-production-gets-harder-with-microservices.png)

*Source: [`diagrams/observability.drawio`](/content/15_Building_Microservices/10_From_Monitoring_to_Observability/diagrams/observability.drawio), page 1.*

## From one server to many services

The difficulty grows in stages. With one service on one server, you check the host's CPU, memory and disk, and read one log file. With one service on several servers behind a load balancer, you need to aggregate: errors may affect only one instance, so you look at metrics across all hosts and at per-instance outliers, and you need logs collected from every machine. The load balancer's own metrics (healthy targets, response codes) become important.

With many services on many servers, aggregation is no longer optional. You need logs from every instance in one searchable place, metrics per service and per instance with consistent names, and a way to connect a request's activity across services. Hosts are also disposable: a container that crashed an hour ago and was replaced has taken its local log file with it. This is the point where ad hoc SSH sessions stop working entirely. In interviews, walk through these stages to justify why centralized logs, metrics and tracing are prerequisites for microservices, not later improvements. See [per-server logs](#09_System_Design_Interview/25_Observability/concepts/per-server-logs) and [centralized logs](#09_System_Design_Interview/25_Observability/concepts/centralized-logs).

```python
error_rates = {"orders-1": 0.002, "orders-2": 0.003, "orders-3": 0.091, "orders-4": 0.002}
fleet = sum(error_rates.values()) / len(error_rates)
outliers = [i for i, r in error_rates.items() if r > 5 * fleet / 2]
print(f"fleet average {fleet:.1%}, outliers {outliers}")
# Output:
# fleet average 2.5%, outliers ['orders-3']
```

Moving from one server to many instances and many services makes aggregated logs, metrics and request correlation a requirement.

![From one server to many services](/content/15_Building_Microservices/10_From_Monitoring_to_Observability/diagrams/observability-2-from-one-server-to-many-services.png)

*Source: [`diagrams/observability.drawio`](/content/15_Building_Microservices/10_From_Monitoring_to_Observability/diagrams/observability.drawio), page 2.*

## Observability versus monitoring

Monitoring is something you do: watch known indicators, such as error rate and CPU, and alert when they cross thresholds. It answers questions you anticipated. Observability is a property of the system: how well you can understand its internal state from the outside, using the telemetry it emits, including for questions you did not anticipate. A highly observable system lets you ask "why are requests from Android clients in Brazil slow since 14:05?" without shipping new code.

People often talk about three pillars of observability: logs, metrics and traces. The idea is useful as a checklist but misleading as a goal, because having all three does not make a system observable. What matters is whether the data is rich (many attributes per event), connected (the same request ID or trace ID across all three) and queryable quickly. Some practitioners argue for wide, structured events as the core data type, from which metrics and traces can be derived. In interviews, define both terms, say that monitoring is one activity enabled by observability, and stress connected, high-context telemetry over the count of tools.

```python
event = {"ts": "2026-12-03T14:05:12Z", "service": "checkout", "route": "POST /orders",
         "status": 500, "duration_ms": 2380, "trace_id": "4bf92f35", "client": "android",
         "country": "BR", "app_version": "8.14.0", "db_pool_wait_ms": 2100}
question = {"client": "android", "country": "BR"}
print(all(event[k] == v for k, v in question.items()), event["db_pool_wait_ms"])
# Output:
# True 2100
```

Monitoring watches known signals, while observability is the ability to answer new questions from rich, connected telemetry.

![Observability versus monitoring](/content/15_Building_Microservices/10_From_Monitoring_to_Observability/diagrams/observability-3-observability-versus-monitoring.png)

*Source: [`diagrams/observability.drawio`](/content/15_Building_Microservices/10_From_Monitoring_to_Observability/diagrams/observability.drawio), page 3.*

## Log aggregation: start here, with a common format

Log aggregation should come before almost anything else when you adopt microservices, even before your first service split. Every instance writes its logs to standard output (the twelve-factor convention), an agent such as Fluent Bit, Vector or the OpenTelemetry Collector ships them, and a back end stores and indexes them. Without it, you cannot debug anything that crosses a process.

Agree on a common format, and make it structured. JSON lines with standard field names (timestamp in UTC with ISO 8601 format, level, service, instance, trace ID, message, plus event-specific fields) can be parsed and queried without fragile regular expressions. Use the same field names in every service, ideally from a shared convention such as OpenTelemetry's semantic conventions or the Elastic Common Schema. Log events, not prose: `{"event": "payment_declined", "reason": "insufficient_funds"}` is far easier to count and filter than a sentence. Avoid logging secrets and personal data, which then spread to every system that stores logs. In interviews, put log aggregation first in any observability plan.

```python
import json, sys, time

def log(event, **fields):
    record = {"ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(0)), "level": "info",
              "service": "payments", "event": event, **fields}
    sys.stdout.write(json.dumps(record) + "\n")      # stdout; an agent ships it

log("payment_declined", trace_id="4bf92f35", reason="insufficient_funds", amount_cents=4200)
# Output:
# {"ts": "1970-01-01T00:00:00Z", "level": "info", "service": "payments", "event": "payment_declined", "trace_id": "4bf92f35", "reason": "insufficient_funds", "amount_cents": 4200}
```

Aggregate logs from every instance first, and write them as structured events with shared field names so they can be queried across services.

![Log aggregation: start here, with a common format](/content/15_Building_Microservices/10_From_Monitoring_to_Observability/diagrams/observability-4-log-aggregation-start-here-with-a-common-format.png)

*Source: [`diagrams/observability.drawio`](/content/15_Building_Microservices/10_From_Monitoring_to_Observability/diagrams/observability.drawio), page 4.*

## Correlating, timing and storing logs

To follow one request through many services, give it a correlation ID at the edge and pass it on every call and message, then include it in every log line. Today the standard way is the W3C Trace Context `traceparent` header, which OpenTelemetry propagates automatically; its trace ID serves as the correlation ID, so logs and traces link up. Message headers carry it across Kafka or RabbitMQ.

Timing is less reliable than it looks. Each machine's clock drifts, and NTP keeps them only roughly in sync, typically within milliseconds, so log timestamps from different services cannot establish precise ordering. Use them for rough timelines and rely on traces (which record parent-child relationships) for causality. Implementations range from Elasticsearch or OpenSearch with Kibana (full-text search, but costly at volume), to Grafana Loki (indexes only labels, cheap storage), to hosted services such as Datadog or Splunk. Shortcomings: volume and cost grow quickly, so set retention, sample noisy debug logs, and prefer metrics for counting. In interviews, explain correlation IDs and why clocks cannot order events across hosts.

```python
import uuid

def handle_request(headers):
    trace_id = headers.get("traceparent", "").split("-")[1] if "traceparent" in headers else uuid.uuid4().hex
    outgoing = {"traceparent": f"00-{trace_id}-{uuid.uuid4().hex[:16]}-01"}   # same trace, new span
    return trace_id, outgoing

incoming = {"traceparent": "00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01"}
trace_id, outgoing = handle_request(incoming)
print(trace_id, outgoing["traceparent"].split("-")[1] == trace_id)
# Output:
# 4bf92f3577b34da6a3ce929d0e0e4736 True
```

Propagate one trace or correlation ID through every call and message, treat cross-host timestamps as approximate, and manage log volume and cost.

![Correlating, timing and storing logs](/content/15_Building_Microservices/10_From_Monitoring_to_Observability/diagrams/observability-5-correlating-timing-and-storing-logs.png)

*Source: [`diagrams/observability.drawio`](/content/15_Building_Microservices/10_From_Monitoring_to_Observability/diagrams/observability.drawio), page 5.*

## Metrics aggregation and cardinality

Metrics are numbers aggregated over time: request rate, error count, latency histograms, queue depth, CPU. They are cheap to store and fast to query because each time series keeps only numbers. Prometheus is the common open-source choice: it scrapes `/metrics` endpoints, stores time series identified by a metric name and labels, and is queried with PromQL. Alternatives and back ends include Grafana Mimir, Thanos, VictoriaMetrics, Datadog and cloud services. OpenTelemetry metrics can export to most of them.

Cardinality is the number of distinct label combinations, and it is the main constraint. A label for `status` (5 values) times `route` (40) times `instance` (30) gives 6,000 series: fine. Add `customer_id` with a million values and you have billions, which will overwhelm Prometheus. So keep high-cardinality data, such as user IDs and order IDs, out of metric labels and put it in logs, traces or wide events, which are built for it. Use histograms for latency so you can compute percentiles across instances. In interviews, explain cardinality with numbers and where high-cardinality data belongs.

```python
labels = {"route": 40, "status": 5, "instance": 30}
series = 1
for name, values in labels.items():
    series *= values
print("series:", series)
print("with customer_id:", series * 1_000_000)
# Output:
# series: 6000
# with customer_id: 6000000000
```

Metrics are cheap, aggregated time series, but every label multiplies the number of series, so high-cardinality IDs belong in logs and traces instead.

![Metrics aggregation and cardinality](/content/15_Building_Microservices/10_From_Monitoring_to_Observability/diagrams/observability-6-metrics-aggregation-and-cardinality.png)

*Source: [`diagrams/observability.drawio`](/content/15_Building_Microservices/10_From_Monitoring_to_Observability/diagrams/observability.drawio), page 6.*

## Distributed tracing: how it works

A trace records the path of one request through the system. Each unit of work (an incoming HTTP request, an outgoing call, a database query, a message being processed) is a span with a start time, duration, status and attributes. Spans share a trace ID and point to their parent span, so a back end can assemble them into a tree and draw a timeline that shows where the time went and where an error started.

Context propagation makes it work: when a service makes a call, it sends the trace ID and its current span ID (in the `traceparent` header for HTTP and gRPC, or in message headers for brokers); the receiving service creates child spans under that parent. Each service exports its spans, usually to an OpenTelemetry Collector, which forwards them to a back end such as Jaeger, Grafana Tempo, Zipkin, Honeycomb or Datadog. Because storing every span is expensive, systems sample: head-based sampling decides at the start of a trace (for example 10%), and tail-based sampling decides after it finishes, keeping all slow or failed traces. In interviews, explain spans, parent IDs, propagation and sampling.

```python
spans = [("a", None, "gateway POST /checkout", 0, 950), ("b", "a", "orders create", 10, 940),
         ("c", "b", "pricing quote", 20, 120), ("d", "b", "payments charge", 130, 930)]
children = {}
for sid, parent, name, start, end in spans:
    children.setdefault(parent, []).append((sid, name, start, end))

def show(parent=None, depth=0):
    for sid, name, start, end in children.get(parent, []):
        print(f"{'  ' * depth + name:<28}{end - start:>4} ms")
        show(sid, depth + 1)
show()
# Output:
# gateway POST /checkout       950 ms
#   orders create              930 ms
#     pricing quote            100 ms
#     payments charge          800 ms
```

A distributed trace links spans across services through propagated context, showing where a request spent its time and where it failed.

![Distributed tracing: how it works](/content/15_Building_Microservices/10_From_Monitoring_to_Observability/diagrams/observability-7-distributed-tracing-how-it-works.png)

*Source: [`diagrams/observability.drawio`](/content/15_Building_Microservices/10_From_Monitoring_to_Observability/diagrams/observability.drawio), page 7.*

## Implementing distributed tracing

OpenTelemetry (OTel), a CNCF project formed in 2019 by merging OpenTracing and OpenCensus, is the standard way to instrument services. It provides APIs and SDKs for most languages, automatic instrumentation for common frameworks and clients (HTTP servers, gRPC, database drivers, Kafka clients), the OTLP wire protocol, and the Collector, a vendor-neutral agent that receives, processes (for example tail-sampling or dropping attributes) and exports telemetry. Instrument once with OTel and you can switch back ends without touching code.

Practical steps: enable automatic instrumentation first, which gives spans for every inbound and outbound call with little effort; add manual spans and attributes for important business operations (`order.id`, `payment.provider`); make sure every service propagates context, including through queues, since one service that drops the header breaks the trace; and decide on sampling. A service mesh can create spans for each hop, but it cannot propagate context through your code, so applications must still forward the headers. In interviews, recommend OpenTelemetry, explain the Collector's role, and name the "one service drops the header" failure.

```python
# Illustrative OpenTelemetry Python setup (needs opentelemetry-sdk and an OTLP endpoint; not run here)
from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter

provider = TracerProvider()
provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter(endpoint="http://otel-collector:4317")))
trace.set_tracer_provider(provider)
tracer = trace.get_tracer("payments")

with tracer.start_as_current_span("charge_card") as span:
    span.set_attribute("payment.provider", "acquirer-a")
```

Instrument services with OpenTelemetry, export through the Collector, propagate context everywhere including queues, and add business attributes to key spans.

![Implementing distributed tracing](/content/15_Building_Microservices/10_From_Monitoring_to_Observability/diagrams/observability-8-implementing-distributed-tracing.png)

*Source: [`diagrams/observability.drawio`](/content/15_Building_Microservices/10_From_Monitoring_to_Observability/diagrams/observability.drawio), page 8.*

## SLAs, SLOs and SLIs

To know whether you are doing well, define it. A service-level indicator (SLI) is a measurement of service behavior that users care about, usually a ratio of good events to total events: the proportion of requests that succeed, or that complete within 300 ms. A service-level objective (SLO) is a target for an SLI over a window: "99.9% of checkout requests succeed over 28 days". A service-level agreement (SLA) is a contract with customers, usually with financial penalties if missed, and its targets should be looser than your internal SLOs so you have room to react.

Choose SLIs from the user's point of view: measure at the load balancer or client, not CPU on a host. Not every service needs the same SLO; a batch reporting service can tolerate more failures than login. SLOs make trade-offs explicit: 99.9% allows about 43 minutes of failure in 30 days; 99.99% allows about 4 minutes, which needs much more investment. Google's SRE books popularized this approach. In interviews, define all three precisely, give an example SLO with a window, and calculate the allowed downtime. See [SLA, SLO and SLI](#09_System_Design_Interview/03_High_Availability_and_Reliability/concepts/sla-slo-and-sli).

```python
for slo in (0.99, 0.999, 0.9999):
    minutes = (1 - slo) * 30 * 24 * 60
    print(f"{slo:.2%} over 30 days -> {minutes:.1f} minutes of failure allowed")
# Output:
# 99.00% over 30 days -> 432.0 minutes of failure allowed
# 99.90% over 30 days -> 43.2 minutes of failure allowed
# 99.99% over 30 days -> 4.3 minutes of failure allowed
```

SLIs measure what users experience, SLOs set internal targets for them over a window, and SLAs are looser contractual promises with penalties.

![SLAs, SLOs and SLIs](/content/15_Building_Microservices/10_From_Monitoring_to_Observability/diagrams/observability-9-slas-slos-and-slis.png)

*Source: [`diagrams/observability.drawio`](/content/15_Building_Microservices/10_From_Monitoring_to_Observability/diagrams/observability.drawio), page 9.*

## Error budgets

An error budget is the amount of unreliability an SLO allows: with a 99.9% success SLO and 10 million requests in a window, the budget is 10,000 failed requests. It turns reliability into a resource the team can spend. While budget remains, the team ships features quickly and takes measured risks; when the budget is used up, the team shifts to reliability work, slows releases or adds safeguards until it recovers.

The budget also drives better alerts. Instead of alerting on every spike, alert on the burn rate: how fast the budget is being consumed. A burn rate of 1 uses exactly the whole budget over the window; a burn rate of 14.4 sustained for one hour consumes 2% of a 30-day budget, a common page-worthy threshold in Google's SRE workbook, usually combined with a short window to confirm the problem is still happening. Error budgets need agreement between product and engineering in advance; otherwise they are ignored when they bite. In interviews, compute a budget and describe the policy for when it runs out.

```python
slo, window_requests = 0.999, 10_000_000
budget = round((1 - slo) * window_requests)
failed_so_far = 7_400
print(f"budget {budget} failures, used {failed_so_far / budget:.0%}")
burn_rate = 14.4
print(f"burn rate {burn_rate} for 1 h uses {burn_rate / (30 * 24):.0%} of a 30-day budget")
# Output:
# budget 10000 failures, used 74%
# burn rate 14.4 for 1 h uses 2% of a 30-day budget
```

An error budget is the failure an SLO allows, spent on change while it lasts, and its burn rate is a better alert signal than raw error spikes.

![Error budgets](/content/15_Building_Microservices/10_From_Monitoring_to_Observability/diagrams/observability-10-error-budgets.png)

*Source: [`diagrams/observability.drawio`](/content/15_Building_Microservices/10_From_Monitoring_to_Observability/diagrams/observability.drawio), page 10.*

## Alerting without alert fatigue

Alerts should wake someone up only for problems that matter to users and need human action now. Some problems are worse than others: a total checkout outage deserves a page at 3 a.m.; one pod restarting, high CPU on one host or a single failed batch job usually does not. Route lower-urgency problems to tickets or dashboards for working hours.

Alert fatigue is what happens when people receive too many alerts, especially ones that are not actionable or that resolve on their own: they start ignoring them, and the real alert gets lost. In some industries, from hospital monitors to aviation, this effect is well documented. Better alerting means alerting on symptoms that users feel (SLO burn rate, failed checkouts) rather than causes (CPU), making every alert actionable with a linked runbook, reviewing alerts after each on-call shift and deleting or tuning noisy ones, and grouping related alerts so one incident produces one page. Tools such as Alertmanager or PagerDuty handle grouping and routing. In interviews, explain symptom-based alerting and how you would measure alert quality, for example the share of pages that led to action.

```python
pages = [("CPU > 80% orders-3", False), ("checkout SLO burn 14x", True), ("pod restarted", False),
         ("disk 85% logs-1", False), ("payments 5xx > 2%", True), ("CPU > 80% orders-1", False)]
actionable = sum(acted for _, acted in pages)
print(f"{actionable}/{len(pages)} pages led to action ({actionable / len(pages):.0%})")
print("keep:", [name for name, acted in pages if acted])
# Output:
# 2/6 pages led to action (33%)
# keep: ['checkout SLO burn 14x', 'payments 5xx > 2%']
```

Page only on user-facing symptoms that need action now, attach runbooks, and prune noisy alerts to prevent alert fatigue.

![Alerting without alert fatigue](/content/15_Building_Microservices/10_From_Monitoring_to_Observability/diagrams/observability-11-alerting-without-alert-fatigue.png)

*Source: [`diagrams/observability.drawio`](/content/15_Building_Microservices/10_From_Monitoring_to_Observability/diagrams/observability.drawio), page 11.*

## Semantic monitoring and real user monitoring

Semantic monitoring asks whether the system is doing its job, not whether each component looks healthy. Every service can report green while users cannot complete a purchase, because a misconfiguration sends orders nowhere. Define what correct behavior means in business terms ("new customers can sign up", "orders placed are shipped within 48 hours", "at least 50 orders per minute at lunchtime") and monitor those signals directly, often from business events or database counts. A sudden drop in orders per minute is one of the most reliable alerts a shop can have.

Real user monitoring (RUM) measures what real users experience in browsers and mobile apps: page load times, errors in JavaScript, failed API calls, and Core Web Vitals such as Largest Contentful Paint, Interaction to Next Paint (which replaced First Input Delay in 2024) and Cumulative Layout Shift. It captures network conditions and devices your servers never see. Its limitation is that it only reports after users are affected, so combine it with synthetic transactions. In interviews, propose at least one business-level signal for the system you are designing.

```python
expected_per_min = {"12:00": 60, "12:01": 62, "12:02": 61}
actual_per_min = {"12:00": 58, "12:01": 12, "12:02": 0}
for minute, expected in expected_per_min.items():
    ratio = actual_per_min[minute] / expected
    print(minute, actual_per_min[minute], "ALERT: orders dropped" if ratio < 0.5 else "ok")
# Output:
# 12:00 58 ok
# 12:01 12 ALERT: orders dropped
# 12:02 0 ALERT: orders dropped
```

Semantic monitoring checks business outcomes such as orders per minute, and real user monitoring measures what actual users experience on their devices.

![Semantic monitoring and real user monitoring](/content/15_Building_Microservices/10_From_Monitoring_to_Observability/diagrams/observability-12-semantic-monitoring-and-real-user-monitoring.png)

*Source: [`diagrams/observability.drawio`](/content/15_Building_Microservices/10_From_Monitoring_to_Observability/diagrams/observability.drawio), page 12.*

## Testing in production as an observability tool

Several production testing techniques double as monitoring. Synthetic transactions run scripted user journeys continuously, for example logging in and searching every minute from several regions, so you find breakage before customers report it and outside busy hours. Smoke tests run a short set of checks right after each deployment and trigger rollback on failure. Both need safeguards so fake activity does not trigger real effects (topic 9).

A/B testing sends different users to different variants and compares business metrics; it depends on good telemetry to measure the outcome. Canary releases compare a new version's error rate and latency with the old version's under real traffic. Parallel runs compare the results of two implementations on the same input. In every case, the technique only works if you can observe the difference: you need per-version, per-variant metrics and traces labeled with the version. In interviews, describe synthetic transactions as an early warning for low-traffic periods, and tie canaries and A/B tests to the metrics they rely on.

```python
synthetic_runs = {"eu-west": ["ok", "ok", "ok"], "us-east": ["ok", "fail", "fail"]}
for region, runs in synthetic_runs.items():
    consecutive_fail = runs[-2:] == ["fail", "fail"]
    print(region, "page on-call" if consecutive_fail else "healthy")
# Output:
# eu-west healthy
# us-east page on-call
```

Synthetic transactions, smoke tests, canaries, A/B tests and parallel runs all test in production, and each depends on telemetry that can tell variants apart.

![Testing in production as an observability tool](/content/15_Building_Microservices/10_From_Monitoring_to_Observability/diagrams/observability-13-testing-in-production-as-an-observability-tool.png)

*Source: [`diagrams/observability.drawio`](/content/15_Building_Microservices/10_From_Monitoring_to_Observability/diagrams/observability.drawio), page 13.*

## Chaos engineering and standardization

Chaos engineering deliberately injects failures (killing instances, adding latency, cutting network paths) to check that the system behaves as expected and that your observability shows what happened. Netflix's Chaos Monkey, which randomly terminated production instances, is the classic example; tools such as Chaos Mesh, LitmusChaos, Gremlin and AWS Fault Injection Service are common today. From an observability angle, an experiment where nobody could tell what was going on is a valuable finding. Topic 12 covers chaos engineering in depth.

Standardization makes observability work across many services. Agree on log field names, metric names and units, standard labels (`service`, `version`, `environment`, `region`), trace propagation, health endpoints and dashboard templates. Provide them through shared libraries or a service template, so a new service is observable from its first deploy. Without standards, every service needs its own queries during an incident, and cross-service views break. In interviews, list the standard telemetry every service in your design must emit, such as RED metrics (rate, errors, duration) per endpoint.

```python
REQUIRED = {"service", "version", "environment", "trace_id"}
services = {"orders": {"service", "version", "environment", "trace_id", "route"},
            "legacy-pricing": {"svc", "env", "trace_id"}}
for name, fields in services.items():
    missing = REQUIRED - fields
    print(name, "compliant" if not missing else f"missing {sorted(missing)}")
# Output:
# orders compliant
# legacy-pricing missing ['environment', 'service', 'version']
```

Chaos experiments test both resilience and observability, and standard telemetry fields and metrics make every service observable in the same way.

![Chaos engineering and standardization](/content/15_Building_Microservices/10_From_Monitoring_to_Observability/diagrams/observability-14-chaos-engineering-and-standardization.png)

*Source: [`diagrams/observability.drawio`](/content/15_Building_Microservices/10_From_Monitoring_to_Observability/diagrams/observability.drawio), page 14.*

## Selecting observability tools

When you choose tools, a few criteria matter more than feature lists. Democratic: everyone who builds and runs services, not just a central operations team, should be able to use the tools and afford to send data to them; pricing that discourages instrumentation hurts. Easy to integrate: support for OpenTelemetry and standard protocols, so services instrument once and back ends can change. Context: from an alert you should be able to jump to the related dashboard, traces and logs for the same time range and service.

Real-time: incident tools must show what is happening now, with seconds of delay, not batch reports from an hour ago. Suitable for your scale: a hosted vendor may be cheapest at small scale and very expensive at large scale, while self-hosting Prometheus, Loki and Tempo (or an all-in-one such as SigNoz or Grafana's stack) trades license cost for operating effort. Pricing models based on hosts, data volume or cardinality matter a lot. In interviews, name a concrete stack, such as OpenTelemetry plus Prometheus, Loki, Tempo and Grafana, or a hosted vendor, and justify it against these criteria.

```text
criterion             question to ask a vendor or tool
--------------------  -------------------------------------------------------
democratic            can every engineer use it, and can we afford full coverage?
easy to integrate     does it accept OTLP and standard exporters?
provides context      can I jump from alert -> trace -> logs in one click?
real-time             how many seconds from event to query?
fits our scale        what does it cost at 10x today's volume?
```

Choose observability tools that everyone can use, that accept open standards, that connect signals, that show data in near real time and that fit your scale and budget.

![Selecting observability tools](/content/15_Building_Microservices/10_From_Monitoring_to_Observability/diagrams/observability-15-selecting-observability-tools.png)

*Source: [`diagrams/observability.drawio`](/content/15_Building_Microservices/10_From_Monitoring_to_Observability/diagrams/observability.drawio), page 15.*

## The expert in the machine and getting started

Many tools promise automated insight: anomaly detection, root-cause suggestions, AI-assisted incident analysis. They can help, especially in pointing at unusual metrics or correlating changes with incidents, but they do not replace people who understand the system. Automated detectors produce false positives, and their explanations are only as good as the telemetry behind them. Treat them as assistants that speed up investigation, not as on-call engineers.

Getting started does not require everything at once. A sensible order: aggregate structured logs with a correlation ID; collect basic metrics per service (request rate, errors, latency histograms, saturation); add tracing with OpenTelemetry; define SLOs for a few user journeys and alert on their burn rate; add synthetic checks for critical paths. In summary, microservices make production harder, so build observability in from the start: connected logs, metrics and traces; SLOs and error budgets; symptom-based alerts; semantic monitoring; and standards across services. In interviews, give this staged plan; it shows you can prioritize.

```text
step  capability                                   rough effort
----  -------------------------------------------  ------------
1     structured logs, aggregated, correlation ID  days
2     RED metrics per service, dashboards          days
3     OpenTelemetry tracing through the Collector  1-2 weeks
4     SLOs and burn-rate alerts for key journeys   1-2 weeks
5     synthetic checks and semantic business KPIs  ongoing
```

Automated analysis helps but does not replace understanding, and observability is best built in stages: logs, metrics, traces, SLOs, then synthetic and business checks.

![The expert in the machine and getting started](/content/15_Building_Microservices/10_From_Monitoring_to_Observability/diagrams/observability-16-the-expert-in-the-machine-and-getting-started.png)

*Source: [`diagrams/observability.drawio`](/content/15_Building_Microservices/10_From_Monitoring_to_Observability/diagrams/observability.drawio), page 16.*
