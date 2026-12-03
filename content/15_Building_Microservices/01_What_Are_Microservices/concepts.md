# What Are Microservices?

## Microservices at a glance

A microservice is a small, independently deployable process that owns one business capability and exposes it over the network through an explicit interface: an HTTP API, a gRPC service, or the events it publishes to a broker. Other services never reach into its code or its database. Everything they know about it is the contract. Microservices are a form of service-oriented architecture (SOA). The difference is mostly in emphasis. Many SOA programmes in the 2000s centralized logic in an enterprise service bus, shared canonical data models across the company, and released large services on a fixed schedule. Microservices push the other way: dumb pipes, smart endpoints, data owned by one service, and teams that can release on their own.

The point is not small code; it is change. A team should be able to alter, test and release its service without coordinating with five other teams. In interviews, define the term by that property, not by line counts or "one function per service". A good answer also says what you pay for it: network calls instead of method calls, partial failure, and data spread across many stores. See [monolith or microservices](#09_System_Design_Interview/12_Microservices_and_System_Decomposition/concepts/monolith-or-microservices) for the system-design view.

```text
SOA in practice (2000s)            Microservices
---------------------------------  ---------------------------------
logic in an enterprise bus         logic in the services
shared canonical data model        each service owns its data
release trains, many teams         one team releases its service
heavy WS-* standards (SOAP)        HTTP/JSON, gRPC, events
```

Microservices are SOA done with independent deployability, owned data and smart endpoints as the non-negotiable rules.

![Microservices at a glance](/content/15_Building_Microservices/01_What_Are_Microservices/diagrams/what-are-microservices-1-microservices-at-a-glance.png)

*Source: [`diagrams/what-are-microservices.drawio`](/content/15_Building_Microservices/01_What_Are_Microservices/diagrams/what-are-microservices.drawio), page 1.*

## Independent deployability

Independent deployability means you can release a new version of one service into production without releasing anything else. It is the property everything else in this course protects. If two services must always ship together, they are effectively one service with a network call in the middle. To keep it, interfaces must change in backward-compatible ways: add fields, never rename or remove them without a migration period, and let old and new clients coexist.

The practical test is simple: pick a recent change and ask whether it shipped alone. If a "small" change needed three coordinated pull requests and a release-night checklist, the boundaries are wrong or the contracts are too tight. Interviewers probe this with questions like "how do you change an API that six teams use?" The answer involves expand-and-contract changes, versioned endpoints when a break is unavoidable, consumer-driven contract tests, and the discipline to not share internal models. A senior engineer also notes that independent deployment is a goal you design for, not a feature of any framework: Kubernetes will happily roll out a service that breaks its callers.

```python
v1_response = {"order_id": 7, "status": "paid"}
v2_response = {"order_id": 7, "status": "paid", "currency": "EUR"}   # expansion only

def old_client(resp):
    return f"order {resp['order_id']} is {resp['status']}"            # ignores unknown fields

print(old_client(v1_response))
print(old_client(v2_response))
# Output:
# order 7 is paid
# order 7 is paid
```

A service is independently deployable when it can ship alone because its changes keep existing consumers working.

![Independent deployability](/content/15_Building_Microservices/01_What_Are_Microservices/diagrams/what-are-microservices-2-independent-deployability.png)

*Source: [`diagrams/what-are-microservices.drawio`](/content/15_Building_Microservices/01_What_Are_Microservices/diagrams/what-are-microservices.drawio), page 2.*

## Modeled around a business domain

Draw service boundaries around business capabilities such as payments, inventory or shipping, not around technical layers such as "the database service" or "the UI tier". Most feature requests are phrased in business terms: "let customers split a payment", "show stock per warehouse". If services follow the domain, a typical change lands in one service owned by one team. If services follow technical layers, every feature cuts through all of them, and three teams must coordinate to ship one button.

This is why domain-driven design (topic 2) is popular for microservices: it gives you vocabulary and techniques for finding those capability boundaries. The trade-off is that business-aligned services each contain a full vertical slice (API, logic, storage), so each team needs broader skills. In an interview, a strong answer explains the cost of the alternative: a layered split maximizes cross-team changes. Count how many services a recent feature touched; a healthy domain split usually keeps most changes to one or two.

```python
features = {
    "split payment": {"payments"},
    "stock per warehouse": {"inventory"},
    "gift wrap option": {"orders", "shipping"},
}
layered = {f: {"ui", "api", "db"} for f in features}       # every feature hits every layer
for name, svc in features.items():
    print(f"{name}: domain split {len(svc)}, layered split {len(layered[name])}")
# Output:
# split payment: domain split 1, layered split 3
# stock per warehouse: domain split 1, layered split 3
# gift wrap option: domain split 2, layered split 3
```

Model services around business capabilities so that most changes touch one service and one team.

![Modeled around a business domain](/content/15_Building_Microservices/01_What_Are_Microservices/diagrams/what-are-microservices-3-modeled-around-a-business-domain.png)

*Source: [`diagrams/what-are-microservices.drawio`](/content/15_Building_Microservices/01_What_Are_Microservices/diagrams/what-are-microservices.drawio), page 3.*

## Owning their own state

Each microservice owns its data and hides it. If the orders service needs a customer's email, it asks the customers service through its API or consumes events the customers service publishes; it never runs SQL against the customers database. A shared database is the most common way teams lose independent deployability: once another service reads your tables, every column rename becomes a cross-team negotiation, and you cannot change the storage engine at all.

Owning state also means deciding what you share. Expose a stable view (a response shape or an event schema) and keep internal columns, indexes and denormalizations private. The costs are real. Joins across services become API calls or local copies; transactions across services need sagas (topic 6); reporting needs a separate data pipeline. Interviewers often ask "what if two services need the same data?" Good answers: one service is the owner and the source of truth; others keep a read-only copy fed by events, or call the owner. See [data ownership](#09_System_Design_Interview/12_Microservices_and_System_Decomposition/concepts/data-ownership).

```python
import sqlite3

customers_db = sqlite3.connect(":memory:")                  # private to customers service
customers_db.execute("create table customer(id int, email text, pw_hash text)")
customers_db.execute("insert into customer values (1, 'a@example.com', 'x9f')")

def get_customer(customer_id):                              # the only public way in
    row = customers_db.execute("select id, email from customer where id = ?", (customer_id,)).fetchone()
    return {"id": row[0], "email": row[1]}                  # pw_hash stays hidden

print(get_customer(1))
# Output:
# {'id': 1, 'email': 'a@example.com'}
```

A microservice owns its data and shares it only through an interface it controls, never through its tables.

![Owning their own state](/content/15_Building_Microservices/01_What_Are_Microservices/diagrams/what-are-microservices-4-owning-their-own-state.png)

*Source: [`diagrams/what-are-microservices.drawio`](/content/15_Building_Microservices/01_What_Are_Microservices/diagrams/what-are-microservices.drawio), page 4.*

## Size and flexibility

There is no correct size for a microservice. Line counts and "two-pizza" rules are weak proxies. Better heuristics: one team can own it and understand it fully; it can be rewritten in a few weeks if needed; it has one clear reason to change. What matters more than size is how many services you can operate. Ten services with good automation are easier than three with manual deploys. Start with fewer, larger services and split when a clear reason appears; splitting later is cheaper than merging.

Flexibility is the payoff. Microservices give you options: scale one part, use a different database for one workload, let one team release daily while another releases monthly, replace a component without a big-bang rewrite. Each option has a cost in operational complexity, so think of it as buying optionality. In interviews, avoid the trap of answering "how small should a service be?" with a number. Say that size follows from boundaries and ownership, and that the number of services should grow with your ability to automate, deploy and observe them.

```python
def services_you_can_run(engineers, deploy_automated, tracing):
    per_team = 3 if deploy_automated and tracing else 1      # rough rule of thumb
    teams = engineers // 7
    return teams * per_team

print(services_you_can_run(28, deploy_automated=False, tracing=False))
print(services_you_can_run(28, deploy_automated=True, tracing=True))
# Output:
# 4
# 12
```

Size a microservice by ownership and reason to change, and grow the number of services only as fast as your automation allows.

![Size and flexibility](/content/15_Building_Microservices/01_What_Are_Microservices/diagrams/what-are-microservices-5-size-and-flexibility.png)

*Source: [`diagrams/what-are-microservices.drawio`](/content/15_Building_Microservices/01_What_Are_Microservices/diagrams/what-are-microservices.drawio), page 5.*

## Alignment of architecture and organization

Teams build systems that mirror how they communicate. This observation, Conway's law, is covered in depth in topic 15. In a microservice setting, the goal is to align a service with one team that owns it end to end: code, deployment, on-call and data. A classic three-tier organization (frontend team, backend team, DBA team) tends to produce a three-tier system where every feature needs a hand-off between all three. A stream-aligned team that owns "checkout" can ship checkout changes on its own.

Alignment works in both directions. If you want independent services, you need teams with the autonomy and skills to own them. If the organization stays layered, the services will drift back into layered coupling no matter how they were drawn on the whiteboard. A useful check is to look at version control: services edited by many teams have unclear ownership, and teams that edit many services have unclear focus. In an interview, mention that architecture decisions are also team-design decisions, and that reorganizing teams is sometimes the cheaper fix.

```python
commits = [("checkout", "team-pay"), ("checkout", "team-pay"), ("catalog", "team-web"),
           ("catalog", "team-search"), ("catalog", "team-pay"), ("search", "team-search")]
owners = {}
for service, team in commits:
    owners.setdefault(service, set()).add(team)
for service, teams in sorted(owners.items()):
    flag = "unclear ownership" if len(teams) > 1 else "ok"
    print(service, len(teams), flag)
# Output:
# catalog 3 unclear ownership
# checkout 1 ok
# search 1 ok
```

Align each service with one team that owns it end to end, because the system will drift toward the shape of the organization.

![Alignment of architecture and organization](/content/15_Building_Microservices/01_What_Are_Microservices/diagrams/what-are-microservices-6-alignment-of-architecture-and-organization.png)

*Source: [`diagrams/what-are-microservices.drawio`](/content/15_Building_Microservices/01_What_Are_Microservices/diagrams/what-are-microservices.drawio), page 6.*

## Single-process and modular monoliths

A monolith is a system deployed as one unit. The most common kind is the single-process monolith: one codebase, one deployable (a JAR, a Docker image, a Rails app), usually one database. A modular monolith keeps the single deployable but divides the code into modules with explicit boundaries and public interfaces, often with separate schemas per module. Shopify's large Rails monolith, split into components with enforced boundaries (their open-source Packwerk tool checks them), is a well-known example.

The modular monolith is underrated. It gives you most of the design benefits of microservices (clear ownership, information hiding, parallel work) without network calls, distributed transactions or a dozen deployment pipelines. Its weakness is that boundaries are only enforced by tooling and discipline, and everything still ships together, so one broken module blocks every release. In interviews, propose it as the default starting point for a new product and as a stepping stone when you plan to extract services later: good module boundaries become good service boundaries.

```python
allowed = {"orders": {"payments.api"}, "payments": set()}      # public interfaces only
imports = {"orders": ["payments.api", "payments.internal.ledger"], "payments": []}
for module, used in imports.items():
    for target in used:
        if target not in allowed[module]:
            print(f"boundary violation: {module} imports {target}")
# Output:
# boundary violation: orders imports payments.internal.ledger
```

A modular monolith keeps one deployable but enforces module boundaries, giving clean design without distributed-system costs.

![Single-process and modular monoliths](/content/15_Building_Microservices/01_What_Are_Microservices/diagrams/what-are-microservices-7-single-process-and-modular-monoliths.png)

*Source: [`diagrams/what-are-microservices.drawio`](/content/15_Building_Microservices/01_What_Are_Microservices/diagrams/what-are-microservices.drawio), page 7.*

## The distributed monolith

A distributed monolith is a system made of several services that must still be deployed together. It has the network calls, partial failures and operational overhead of microservices, but none of the independent deployability. Common causes: a shared database that everyone writes to; shared domain libraries whose version must match everywhere; chatty synchronous chains where every request touches five services; and API changes made without backward compatibility.

It is the worst of both worlds, and it is common, because teams often split code into services before they split responsibilities. The symptoms are easy to spot: release notes that list many services per change, "deploy order" documents, integration environments that must run every service at matching versions, and outages where one slow service takes everything down. The fix is rarely more services. It is usually merging services that change together, removing shared schemas, and adding backward-compatible contracts. In interviews, use the term precisely and name at least two of its causes.

```python
releases = [{"orders", "payments", "shipping"}, {"orders", "payments"},
            {"catalog"}, {"orders", "payments", "shipping"}]
together = {}
for rel in releases:
    for a in rel:
        for b in rel:
            if a < b:
                together[(a, b)] = together.get((a, b), 0) + 1
print({pair: n for pair, n in together.items() if n == 3})
# Output:
# {('orders', 'payments'): 3}
```

A distributed monolith is a set of services that must ship together, paying the costs of distribution without its benefits.

![The distributed monolith](/content/15_Building_Microservices/01_What_Are_Microservices/diagrams/what-are-microservices-8-the-distributed-monolith.png)

*Source: [`diagrams/what-are-microservices.drawio`](/content/15_Building_Microservices/01_What_Are_Microservices/diagrams/what-are-microservices.drawio), page 8.*

## Delivery contention and the advantages of monoliths

Delivery contention is what happens when many people change the same deployable. Merge conflicts pile up, one broken test blocks everyone, and teams queue for a release slot. With 10 developers this is barely noticeable; with 150 it can dominate the working week. Microservices reduce contention by giving each team its own unit of release. A modular monolith with good ownership rules reduces it too, but never eliminates the shared release.

Monoliths have real advantages, and you should say so. Deployment is one artifact. Local development is one process. Debugging uses a stack trace instead of a distributed trace. A database transaction covers the whole operation. Refactoring across modules is one commit, checked by the compiler. Many successful companies run large monoliths (Stack Overflow serves huge traffic from a small number of servers, and Shopify scaled a modular Rails monolith). In an interview, treat "monolith" as a neutral word: the right question is whether delivery contention or scaling needs are hurting enough to pay the distributed-systems tax.

```python
def weekly_blocked_hours(devs, breaks_per_dev_week=0.2, hours_per_break=1.5, separate_units=1):
    people_per_unit = devs / separate_units
    breaks = devs * breaks_per_dev_week
    return round(breaks * hours_per_break * people_per_unit)

print(weekly_blocked_hours(10), weekly_blocked_hours(150), weekly_blocked_hours(150, separate_units=15))
# Output:
# 30 6750 450
```

Monoliths are simpler to build, test and operate; split them when delivery contention or uneven scaling becomes the bigger cost.

![Delivery contention and the advantages of monoliths](/content/15_Building_Microservices/01_What_Are_Microservices/diagrams/what-are-microservices-9-delivery-contention-and-the-advantages-of.png)

*Source: [`diagrams/what-are-microservices.drawio`](/content/15_Building_Microservices/01_What_Are_Microservices/diagrams/what-are-microservices.drawio), page 9.*

## Log aggregation and distributed tracing

Once a request crosses several processes, logging into each machine to read a file stops working. Log aggregation ships every service's logs to one searchable store: Fluent Bit or Vector collect them, and Elasticsearch/OpenSearch, Grafana Loki or a hosted service indexes them. Structured JSON logs with a shared correlation or trace ID let you pull every line for one request across all services. Distributed tracing goes further: OpenTelemetry SDKs record a span for each unit of work, propagate the context in the W3C `traceparent` header, and a backend such as Jaeger, Tempo or Honeycomb draws the timeline.

These tools are prerequisites, not extras. Without them, debugging a production incident across 20 services is guesswork. A common recommendation is to have log aggregation in place before your first service split. Interviewers will ask how you would debug a slow request that crosses five services; the expected answer names trace IDs, span timings and aggregated logs filtered by that ID. Topic 10 covers the details, and [centralized logs](#09_System_Design_Interview/25_Observability/concepts/centralized-logs) gives the system-design summary.

```python
import json

lines = [
    '{"svc": "gateway", "trace": "a1", "ms": 3, "msg": "GET /checkout"}',
    '{"svc": "orders", "trace": "b2", "ms": 2, "msg": "list"}',
    '{"svc": "orders", "trace": "a1", "ms": 41, "msg": "create order"}',
    '{"svc": "payments", "trace": "a1", "ms": 380, "msg": "charge card"}',
]
for rec in map(json.loads, lines):
    if rec["trace"] == "a1":
        print(f'{rec["svc"]:>9} {rec["ms"]:>4} ms  {rec["msg"]}')
# Output:
#   gateway    3 ms  GET /checkout
#    orders   41 ms  create order
#  payments  380 ms  charge card
```

Aggregated, structured logs and distributed traces keyed by a shared ID are what make a multi-service request debuggable.

![Log aggregation and distributed tracing](/content/15_Building_Microservices/01_What_Are_Microservices/diagrams/what-are-microservices-10-log-aggregation-and-distributed-tracing.png)

*Source: [`diagrams/what-are-microservices.drawio`](/content/15_Building_Microservices/01_What_Are_Microservices/diagrams/what-are-microservices.drawio), page 10.*

## Containers and Kubernetes

Containers package a service with its runtime and libraries into an image that runs the same way on a laptop and in production. They start in seconds and isolate processes using Linux namespaces and cgroups, so dozens of services can share a host without dependency conflicts. Kubernetes then schedules those containers across a cluster. You declare the desired state (a Deployment with three replicas, a Service with a stable DNS name), and controllers keep reality matching it: restarting crashed pods, rescheduling them when a node dies, and rolling out new versions gradually.

This is enabling technology: it makes running many services affordable. It is not a requirement, and it has a steep learning curve. A small team with five services may be better served by a managed platform such as Google Cloud Run, AWS ECS on Fargate, or Azure Container Apps, which run containers without the team operating a cluster. Interviewers like to ask "would you use Kubernetes for this?" A senior answer weighs the number of services, team experience and whether a managed control plane (EKS, GKE, AKS) is available. Topic 8 covers Kubernetes concepts.

```yaml
# Illustrative Kubernetes Deployment: three replicas of one service
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders
spec:
  replicas: 3
  selector:
    matchLabels: {app: orders}
  template:
    metadata:
      labels: {app: orders}
    spec:
      containers:
        - name: orders
          image: registry.example.com/orders:1.4.2
          ports: [{containerPort: 8080}]
```

Containers make services portable and cheap to run side by side, and an orchestrator such as Kubernetes keeps many of them running as declared.

![Containers and Kubernetes](/content/15_Building_Microservices/01_What_Are_Microservices/diagrams/what-are-microservices-11-containers-and-kubernetes.png)

*Source: [`diagrams/what-are-microservices.drawio`](/content/15_Building_Microservices/01_What_Are_Microservices/diagrams/what-are-microservices.drawio), page 11.*

## Streaming, public cloud and serverless

Event streaming platforms such as Apache Kafka, Amazon Kinesis and Redpanda let services publish facts ("order placed") to a durable, replayable log that any number of other services can consume at their own pace. That supports loosely coupled, event-driven designs and makes it practical to keep read-only copies of another service's data. Public clouds remove most of the undifferentiated work: managed databases, queues, load balancers and Kubernetes control planes can be created in minutes through an API.

Serverless pushes this further. With function-as-a-service (AWS Lambda, Azure Functions, Google Cloud Functions) you deploy code, and the provider handles servers, scaling and patching; you pay per request and per GB-second of execution. It suits spiky, event-triggered work well and long-running, latency-critical work less well because of cold starts and time limits (Lambda caps an invocation at 15 minutes). In interviews, mention that these platforms lower the cost of operating many services, and quote prices only with a caveat, because they change.

```python
# AWS Lambda x86 list prices in us-east-1 at the time of writing; check the current price page.
per_million_requests = 0.20
per_gb_second = 0.0000166667
requests, avg_ms, memory_gb = 30_000_000, 120, 0.5
compute = requests * (avg_ms / 1000) * memory_gb * per_gb_second
total = compute + requests / 1_000_000 * per_million_requests
print(f"${total:.2f} per month")
# Output:
# $36.00 per month
```

Streaming platforms, managed cloud services and serverless functions lower the cost of running and connecting many small services.

![Streaming, public cloud and serverless](/content/15_Building_Microservices/01_What_Are_Microservices/diagrams/what-are-microservices-12-streaming-public-cloud-and-serverless.png)

*Source: [`diagrams/what-are-microservices.drawio`](/content/15_Building_Microservices/01_What_Are_Microservices/diagrams/what-are-microservices.drawio), page 12.*

## Benefits: technology choice, robustness and scaling

Because each service is its own process behind a network interface, teams can pick the right tool per service: a graph database for recommendations, Go for a high-throughput proxy, Python for a machine-learning model. This is technology heterogeneity. Use it sparingly; most organizations standardize on two or three stacks so that people can move between teams and shared tooling still works.

Robustness comes from isolation. If the recommendations service crashes, the product page can still render without recommendations. In a monolith a memory leak in one module takes the whole process down. But isolation is not automatic: without time-outs, fallbacks and circuit breakers (topic 12), a slow service will exhaust callers' threads and cascade. Scaling becomes targeted. You run 40 instances of the search service at peak and 2 of the admin service, instead of scaling the entire application for one hot path. In interviews, state each benefit with its precondition: heterogeneity needs a paved road, robustness needs stability patterns, and targeted scaling needs stateless services or partitioned data.

```python
load_rps = {"search": 8000, "catalog": 1200, "admin": 20}
per_instance_rps = {"search": 250, "catalog": 400, "admin": 100}
for svc, rps in load_rps.items():
    instances = max(2, -(-rps // per_instance_rps[svc]))      # ceil, keep 2 for redundancy
    print(svc, instances)
# Output:
# search 32
# catalog 3
# admin 2
```

Microservices let you choose technology, contain failures and scale each part separately, but each benefit needs deliberate engineering to appear.

![Benefits: technology choice, robustness and scaling](/content/15_Building_Microservices/01_What_Are_Microservices/diagrams/what-are-microservices-13-benefits-technology-choice-robustness-and.png)

*Source: [`diagrams/what-are-microservices.drawio`](/content/15_Building_Microservices/01_What_Are_Microservices/diagrams/what-are-microservices.drawio), page 13.*

## Benefits: deployment, team alignment and composability

Small units of deployment reduce risk. A release that changes one service with 200 changed lines is easier to test, observe and roll back than a monolith release containing three weeks of work from ten teams. Teams that deploy small changes often tend to have lower change-failure rates and faster recovery; this is one of the main findings of the DORA research on software delivery performance.

Organizational alignment means each team owns a few services fully, which reduces hand-offs and lets the team move at its own pace. Composability means capabilities exposed as services can be reused in new ways: the same pricing service can serve the website, the mobile app, a partner API and a batch job without copying logic. All three benefits depend on stable, well-designed interfaces. If a service's API is shaped around one screen of one app, nobody else can compose it. In an interview, link these benefits to measurable outcomes such as deployment frequency, lead time for changes, change-failure rate and time to restore service, the four DORA metrics.

```python
releases = [
    ("monolith", 1, 2400, "2 h"),        # (unit, deploys per week, lines changed per deploy, rollback)
    ("pricing svc", 15, 60, "2 min"),
]
for unit, per_week, lines, rollback in releases:
    print(f"{unit}: {per_week}/week, ~{lines} lines each, rollback {rollback}")
# Output:
# monolith: 1/week, ~2400 lines each, rollback 2 h
# pricing svc: 15/week, ~60 lines each, rollback 2 min
```

Small, independent releases, team ownership and reusable capabilities are the delivery benefits microservices are usually adopted for.

![Benefits: deployment, team alignment and composability](/content/15_Building_Microservices/01_What_Are_Microservices/diagrams/what-are-microservices-14-benefits-deployment-team-alignment-and.png)

*Source: [`diagrams/what-are-microservices.drawio`](/content/15_Building_Microservices/01_What_Are_Microservices/diagrams/what-are-microservices.drawio), page 14.*

## Pain points: developer experience, technology overload and cost

Developer experience suffers first. Running 30 services, their databases and a broker on one laptop is slow or impossible, so teams need stubs, shared dev environments or remote clusters with tools such as Tilt, Skaffold or Telepresence. Debugging spans processes. Onboarding takes longer because the system no longer fits in one IDE window.

Technology overload follows: service meshes, Kubernetes operators, schema registries, tracing backends. Adopt new tools only when a specific problem demands them, not because a reference architecture lists them. Cost rises too, at least at first. Each service needs its own instances (at least two for redundancy), its own database, pipeline, dashboards and alerts, and the platform to run them all. Teams also spend time learning. The cost may be repaid through faster delivery, but it should be a conscious bet. Interviewers like candidates who can estimate this: "we would go from 3 VMs to 25 pods and 8 managed databases, roughly doubling infrastructure cost before any savings".

```python
services = 12
monolith = {"instances": 3, "databases": 1, "pipelines": 1}
micro = {"instances": services * 2, "databases": services, "pipelines": services}
for item in monolith:
    print(f"{item}: {monolith[item]} -> {micro[item]}")
# Output:
# instances: 3 -> 24
# databases: 1 -> 12
# pipelines: 1 -> 12
```

Microservices make local development harder, invite tool sprawl and raise infrastructure and learning costs, which must be justified by delivery gains.

![Pain points: developer experience, technology overload and cost](/content/15_Building_Microservices/01_What_Are_Microservices/diagrams/what-are-microservices-15-pain-points-developer-experience-technology.png)

*Source: [`diagrams/what-are-microservices.drawio`](/content/15_Building_Microservices/01_What_Are_Microservices/diagrams/what-are-microservices.drawio), page 15.*

## Pain points: reporting, monitoring and security

Reporting gets harder because data lives in many databases. A report that was one SQL join in a monolith now needs data from orders, payments and customers. The usual answer is a reporting pipeline: services publish events or expose change data capture (Debezium reading Postgres's write-ahead log, for example) into a warehouse such as BigQuery, Snowflake or a reporting Postgres, where analysts can join freely. Never let report writers query service databases directly; that recreates the shared-database coupling.

Monitoring and troubleshooting change from "is the server up?" to "why are 2% of checkouts slow?" You need aggregated logs, per-service metrics, distributed traces and service-level objectives. Security exposure grows too: more network traffic to protect (mutual TLS between services), more credentials to rotate, more endpoints to authorize, and more places where sensitive data may be copied. In interviews, show that you know these pain points come with mature, standard mitigations, and that adopting microservices means budgeting for them up front.

```python
import sqlite3

warehouse = sqlite3.connect(":memory:")                 # fed by events, not by direct queries
warehouse.execute("create table orders(id int, customer int, cents int)")
warehouse.execute("create table customers(id int, country text)")
warehouse.executemany("insert into orders values (?,?,?)", [(1, 10, 2500), (2, 11, 900), (3, 10, 400)])
warehouse.executemany("insert into customers values (?,?)", [(10, "DE"), (11, "FR")])
print(warehouse.execute("""select country, sum(cents) from orders join customers
                           on orders.customer = customers.id group by country""").fetchall())
# Output:
# [('DE', 2900), ('FR', 900)]
```

Reporting, troubleshooting and security all get harder when data and traffic are spread out, and each needs its own pipeline or control.

![Pain points: reporting, monitoring and security](/content/15_Building_Microservices/01_What_Are_Microservices/diagrams/what-are-microservices-16-pain-points-reporting-monitoring-and-security.png)

*Source: [`diagrams/what-are-microservices.drawio`](/content/15_Building_Microservices/01_What_Are_Microservices/diagrams/what-are-microservices.drawio), page 16.*

## Pain points: testing, latency and data consistency

End-to-end tests across many services are slow, flaky and hard to own (topic 9 covers better options such as contract tests). Latency grows because in-process calls that took nanoseconds become network calls that take milliseconds, and tail latency compounds: if each of 10 sequential downstream calls is slow 1% of the time, about 1 in 10 user requests will hit at least one slow call. Serialization, TLS and proxies add more.

Data consistency is the deepest change. Without a single database transaction, a checkout that reserves stock, charges a card and creates a shipment can fail halfway. You have to design for it with sagas, idempotent operations, outbox tables and compensating actions (topic 6), and accept that some views are eventually consistent. Interviewers often ask how a candidate would handle "the payment succeeded but the order service crashed". A good answer names an outbox or a durable workflow engine such as Temporal, retries with idempotency keys, and a reconciliation job as the safety net.

```python
for calls in (1, 5, 10, 30):
    p_slow = 1 - 0.99 ** calls          # each call is slower than its p99 with probability 1%
    print(f"{calls:>2} sequential calls -> {p_slow:.1%} of requests hit a p99 call")
# Output:
#  1 sequential calls -> 1.0% of requests hit a p99 call
#  5 sequential calls -> 4.9% of requests hit a p99 call
# 10 sequential calls -> 9.6% of requests hit a p99 call
# 30 sequential calls -> 26.0% of requests hit a p99 call
```

Microservices make testing harder, add network latency that compounds in the tail, and replace database transactions with explicit consistency design.

![Pain points: testing, latency and data consistency](/content/15_Building_Microservices/01_What_Are_Microservices/diagrams/what-are-microservices-17-pain-points-testing-latency-and-data-consistency.png)

*Source: [`diagrams/what-are-microservices.drawio`](/content/15_Building_Microservices/01_What_Are_Microservices/diagrams/what-are-microservices.drawio), page 17.*

## Should you use microservices?

Microservices are a poor fit for brand-new products whose domain is still changing fast, because boundaries drawn too early will be wrong and moving them between services is expensive. They also suit small teams badly: five engineers do not suffer delivery contention, but they will suffer the operational overhead. Software that customers install and run themselves is another weak fit, since you cannot expect each customer to operate a cluster of services.

They work well when many teams need to deliver independently, when parts of the system have very different scaling or availability needs, when you want to adopt new technology in one area without rewriting everything, and for SaaS products that already run their own infrastructure. The honest summary of this topic: microservices are an architecture that buys independent deployability and organizational scaling at the price of distributed-systems complexity. In interviews, describe the decision as reversible in small steps: start modular, extract one service with a clear reason, learn, and continue only if it paid off.

```python
def recommend(teams, domain_stable, needs_separate_scaling, customer_installed):
    if customer_installed or teams < 3 or not domain_stable:
        return "modular monolith"
    if teams >= 5 or needs_separate_scaling:
        return "extract services incrementally"
    return "modular monolith, revisit later"

print(recommend(2, False, False, False))
print(recommend(12, True, True, False))
# Output:
# modular monolith
# extract services incrementally
```

Choose microservices when independent delivery by many teams or uneven scaling needs outweigh the cost of distribution, and get there in small steps.

![Should you use microservices?](/content/15_Building_Microservices/01_What_Are_Microservices/diagrams/what-are-microservices-18-should-you-use-microservices.png)

*Source: [`diagrams/what-are-microservices.drawio`](/content/15_Building_Microservices/01_What_Are_Microservices/diagrams/what-are-microservices.drawio), page 18.*
