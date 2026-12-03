# Implementing Microservice Communication

## Looking for the ideal technology

Before comparing REST, gRPC, GraphQL and brokers, agree on what any choice must make easy. Backward compatibility: adding a field or an endpoint should not break existing consumers. An explicit interface: consumers and producers should be able to see exactly what is offered, ideally as a machine-readable schema such as an OpenAPI document, a `.proto` file or an AsyncAPI document. Technology agnosticism: the protocol should not force consumers to use your language or framework, which rules out things like Java serialization or .NET remoting between services.

Two more goals complete the list. Make the service simple for consumers: clear documentation, generated clients where useful, sensible defaults, and errors that explain what to do. Hide internal implementation detail: the interface should expose business operations, not database tables or internal classes, so internals can change freely. These five goals are a checklist for any communication technology and for any interface design review. In interviews, use them to justify a choice ("gRPC gives us an explicit, versionable schema and works across languages") instead of naming a technology because it is popular.

```text
goal                        REST+OpenAPI  gRPC     GraphQL  Kafka+Avro
--------------------------  ------------  -------  -------  ----------
backward-compatible change  good          good     good     good (registry checks)
explicit interface          OpenAPI doc   .proto   schema   Avro schema
technology agnostic         yes           yes      yes      yes
simple for consumers        very          codegen  flexible client libraries
hides internals             by design     by design by design by design
```

Any communication technology should make backward compatibility easy, keep interfaces explicit and language-neutral, serve consumers simply and hide internals.

![Looking for the ideal technology](/content/15_Building_Microservices/05_Implementing_Microservice_Communication/diagrams/implementing-communication-1-looking-for-the-ideal-technology.png)

*Source: [`diagrams/implementing-communication.drawio`](/content/15_Building_Microservices/05_Implementing_Microservice_Communication/diagrams/implementing-communication.drawio), page 1.*

## Remote procedure calls and gRPC

Remote procedure call (RPC) makes a call to another process look like a local function call. Modern RPC is dominated by gRPC: you define services and messages in a Protocol Buffers `.proto` file, generate client and server code for many languages, and calls travel over HTTP/2 as compact binary messages. gRPC supports unary calls and client, server and bidirectional streaming, carries deadlines that propagate across hops, and returns well-defined status codes such as `UNAVAILABLE` and `DEADLINE_EXCEEDED`. Older RPC systems include SOAP, Java RMI and Apache Thrift.

The challenges are worth knowing. Making a remote call look local hides its cost and its failure modes, so developers write chatty code. Some RPC technologies tie you to one platform (Java RMI), and code generation means a schema change requires regenerating clients. gRPC is awkward from browsers (it needs gRPC-Web or a translating proxy) and harder to inspect with curl. Use it for internal service-to-service calls where performance, strong typing and streaming matter, and when you control both sides. In interviews, mention deadlines and field-number rules for safe schema evolution.

```protobuf
// Illustrative inventory.proto (compile with protoc or buf; not run here)
syntax = "proto3";
package inventory.v1;

service Inventory {
  rpc Reserve(ReserveRequest) returns (ReserveReply);
}
message ReserveRequest {
  string sku = 1;
  int32 quantity = 2;
  string idempotency_key = 3;   // new fields get new numbers; never reuse old ones
}
message ReserveReply { bool reserved = 1; }
```

gRPC gives fast, strongly typed, language-neutral RPC over HTTP/2 with deadlines and streaming, at the price of codegen and weaker browser support.

![Remote procedure calls and gRPC](/content/15_Building_Microservices/05_Implementing_Microservice_Communication/diagrams/implementing-communication-2-remote-procedure-calls-and-grpc.png)

*Source: [`diagrams/implementing-communication.drawio`](/content/15_Building_Microservices/05_Implementing_Microservice_Communication/diagrams/implementing-communication.drawio), page 2.*

## REST over HTTP

REST is an architectural style described by Roy Fielding in 2000: clients act on resources identified by URIs, through a uniform interface, using representations such as JSON. In practice REST almost always means HTTP, and HTTP gives a lot for free. Methods carry meaning (`GET` is safe, `PUT` and `DELETE` are idempotent, `POST` is neither by default). Status codes communicate outcomes. Caching works through `Cache-Control` and `ETag` headers, and conditional requests with `If-None-Match` or `If-Match` support caching and optimistic concurrency. Every proxy, load balancer and browser understands it.

Hypermedia as the engine of application state (HATEOAS) is the part of REST most APIs skip: responses include links to related resources and available actions, so clients follow links rather than building URLs. Formats such as HAL and JSON:API standardize those links. It decouples clients from URL structure, but few client developers use it, and it can make clients chattier. REST's challenges are weaker typing (unless you publish OpenAPI), verbose JSON, and no standard streaming. Use it for public APIs, browser-facing APIs and most internal APIs where simplicity wins. In interviews, show you know idempotency per method and HTTP caching.

```python
import hashlib, json

product = {"sku": "A1", "name": "Tea", "price_cents": 1299}
etag = '"' + hashlib.sha256(json.dumps(product, sort_keys=True).encode()).hexdigest()[:12] + '"'

def get_product(if_none_match=None):
    if if_none_match == etag:
        return 304, None                    # not modified: no body sent
    return 200, {"data": product, "_links": {"self": "/products/A1", "price-history": "/products/A1/prices"}}

status, body = get_product()
print(status, body["_links"]["price-history"])
print(get_product(if_none_match=etag)[0])
# Output:
# 200 /products/A1/prices
# 304
```

REST over HTTP gives a uniform, widely understood interface with method semantics, status codes and caching built in, and optional hypermedia links.

![REST over HTTP](/content/15_Building_Microservices/05_Implementing_Microservice_Communication/diagrams/implementing-communication-3-rest-over-http.png)

*Source: [`diagrams/implementing-communication.drawio`](/content/15_Building_Microservices/05_Implementing_Microservice_Communication/diagrams/implementing-communication.drawio), page 3.*

## GraphQL

GraphQL is a query language and runtime, created at Facebook and open-sourced in 2015, in which a client sends a query describing exactly the fields it needs, and a server resolves them against a typed schema. One request can fetch an order, its lines and each product's name, which is attractive for mobile apps on slow networks that would otherwise make many REST calls. Tools such as Apollo Federation compose one graph from several services' subgraphs.

Its challenges are real. Clients can write expensive queries, so servers need depth limits, query cost analysis or persisted (allow-listed) queries. Caching is harder because queries are usually `POST` requests to a single endpoint, so standard HTTP caches do not help; clients and servers cache by object ID instead. Naive resolvers create N+1 calls to downstream services; batching with DataLoader fixes that. Mutations are less natural than reads. Use GraphQL at the edge, as an aggregation layer for user interfaces with varied needs (topic 14 discusses this), not as the protocol between every pair of backend services. In interviews, name query cost control and the N+1 resolver problem.

```python
calls = []
def fetch_products(skus):                       # batched downstream call (DataLoader style)
    calls.append(sorted(skus)); return {s: f"name-{s}" for s in skus}

order = {"id": "o-1", "lines": [{"sku": "A1"}, {"sku": "B2"}, {"sku": "A1"}]}
names = fetch_products({line["sku"] for line in order["lines"]})
result = {"id": order["id"], "lines": [{"sku": l["sku"], "name": names[l["sku"]]} for l in order["lines"]]}
print(result["lines"][1], "downstream calls:", len(calls))
# Output:
# {'sku': 'B2', 'name': 'name-B2'} downstream calls: 1
```

GraphQL lets clients ask for exactly the data they need in one request, but servers must control query cost, batch resolvers and rethink caching.

![GraphQL](/content/15_Building_Microservices/05_Implementing_Microservice_Communication/diagrams/implementing-communication-4-graphql.png)

*Source: [`diagrams/implementing-communication.drawio`](/content/15_Building_Microservices/05_Implementing_Microservice_Communication/diagrams/implementing-communication.drawio), page 4.*

## Message brokers: queues, topics, delivery and trust

A message broker sits between services and stores messages until they are consumed. Two shapes matter. A queue delivers each message to one of the consumers reading it, which is how you spread work over several workers (competing consumers). A topic delivers each message to every subscriber, which is how events reach several services. Many brokers offer both: RabbitMQ exchanges route to queues; Amazon SNS topics fan out to SQS queues; Kafka topics are read by consumer groups, where each group gets every message and members of a group share partitions.

Guaranteed delivery means the broker will keep a message until it is acknowledged, even through restarts. It depends on configuration: persistent messages and replicated queues in RabbitMQ (quorum queues use the Raft protocol), and in Kafka a replication factor of 3 with `acks=all` and `min.insync.replicas=2`. Delivery is normally at least once, so consumers must tolerate duplicates. Trust follows: the broker becomes critical infrastructure, so you must understand how it behaves when a node fails, who operates it, and how it is secured and monitored. In interviews, explain queue versus topic semantics and the exact settings behind "durable".

```python
from itertools import cycle

messages = ["m1", "m2", "m3", "m4"]
workers = cycle(["worker-a", "worker-b"])               # queue: each message to one consumer
print("queue:", [(m, next(workers)) for m in messages])
subscribers = ["billing", "analytics"]                  # topic: each message to every subscriber
print("topic:", {s: messages[:2] for s in subscribers})
# Output:
# queue: [('m1', 'worker-a'), ('m2', 'worker-b'), ('m3', 'worker-a'), ('m4', 'worker-b')]
# topic: {'billing': ['m1', 'm2'], 'analytics': ['m1', 'm2']}
```

Brokers offer queues that share work among consumers and topics that copy messages to every subscriber, with delivery guarantees that depend on configuration.

![Message brokers: queues, topics, delivery and trust](/content/15_Building_Microservices/05_Implementing_Microservice_Communication/diagrams/implementing-communication-5-message-brokers-queues-topics-delivery-and-trust.png)

*Source: [`diagrams/implementing-communication.drawio`](/content/15_Building_Microservices/05_Implementing_Microservice_Communication/diagrams/implementing-communication.drawio), page 5.*

## Broker choices and Kafka

Brokers differ in ordering, retention, throughput, routing and operational model. RabbitMQ is a flexible AMQP broker with rich routing (direct, topic and fanout exchanges), per-message acknowledgments and, in recent versions, append-only streams. Amazon SQS and SNS, Google Pub/Sub and Azure Service Bus are managed and need no servers. NATS is lightweight and fast, with persistence through JetStream. Apache Pulsar separates serving from storage. Choose a managed service when you can, and pick by required semantics, not by benchmark headlines.

Kafka deserves its own note because it is so widely used for events. A topic is a partitioned, replicated, append-only log. Messages are retained for a configured time (7 days by default) or kept forever with log compaction, which keeps the latest value per key. Consumers track their own position (offset), so a new service can replay history, and ordering is guaranteed within a partition, which is why events are keyed by entity ID. Kafka 4.0 (2025) removed ZooKeeper; clusters use the built-in KRaft consensus. Kafka also offers idempotent producers and transactions, and Kafka Streams for processing. In interviews, explain partitions, keys, consumer groups and replay.

```python
import zlib

partitions = 3
def partition_for(key):                          # same key -> same partition -> ordered
    return zlib.crc32(key.encode()) % partitions

log = {p: [] for p in range(partitions)}
for key, event in [("order-7", "placed"), ("order-9", "placed"), ("order-7", "paid"), ("order-7", "shipped")]:
    log[partition_for(key)].append((key, event))
print([e for p in log.values() for k, e in p if k == "order-7"])
# Output:
# ['placed', 'paid', 'shipped']
```

Pick a broker by the semantics you need, and know Kafka's model: partitioned, retained logs with ordering per key and consumer-managed offsets.

![Broker choices and Kafka](/content/15_Building_Microservices/05_Implementing_Microservice_Communication/diagrams/implementing-communication-6-broker-choices-and-kafka.png)

*Source: [`diagrams/implementing-communication.drawio`](/content/15_Building_Microservices/05_Implementing_Microservice_Communication/diagrams/implementing-communication.drawio), page 6.*

## Serialization formats: textual and binary

Every message must be encoded into bytes. Textual formats such as JSON and XML are human-readable, easy to debug with curl and logs, and supported everywhere. JSON dominates for HTTP APIs. Its weaknesses: no schema by default, ambiguous numbers (JavaScript loses precision above 2^53, so large IDs should be strings), no binary data without Base64, and verbose field names repeated in every message.

Binary formats such as Protocol Buffers, Avro, Thrift, MessagePack and CBOR are smaller and faster to parse. Protobuf and Avro rely on schemas: Protobuf encodes field numbers instead of names, and Avro encodes values in schema order with no tags at all, so the reader must know the writer's schema, usually via a schema registry. The trade-off is readability: you need tools to inspect messages. Do not choose binary formats only for speed; for most services, network latency dominates encoding time. Choose them for high volume, strict schemas, or gRPC. In interviews, mention the 2^53 integer issue and that schema-based binary formats make compatibility rules explicit.

```python
import json, struct

order = {"order_id": 123456789, "quantity": 3, "price_cents": 1299}
as_json = json.dumps(order).encode()
as_binary = struct.pack("<QHI", order["order_id"], order["quantity"], order["price_cents"])  # fixed layout
print(len(as_json), "bytes as JSON,", len(as_binary), "bytes packed")
print(float(2**53 + 1) == float(2**53))          # JavaScript numbers are doubles
# Output:
# 59 bytes as JSON, 14 bytes packed
# True
```

Text formats such as JSON are readable and universal, while schema-based binary formats such as Protobuf and Avro are compact and make compatibility explicit.

![Serialization formats: textual and binary](/content/15_Building_Microservices/05_Implementing_Microservice_Communication/diagrams/implementing-communication-7-serialization-formats-textual-and-binary.png)

*Source: [`diagrams/implementing-communication.drawio`](/content/15_Building_Microservices/05_Implementing_Microservice_Communication/diagrams/implementing-communication.drawio), page 7.*

## Schemas and contract breakages

A schema describes the shape of the data a service accepts and returns: JSON Schema and OpenAPI for HTTP, `.proto` files for gRPC, Avro or Protobuf schemas for events. Schemas make interfaces explicit, allow code generation and validation, and, most importantly, let tools detect breaking changes automatically.

Breakages come in two kinds. A structural breakage changes the shape: a field is removed, renamed or changes type, so consumers fail to parse or find nothing. Schemas and tooling catch these. A semantic breakage keeps the shape but changes the meaning: `price_cents` used to exclude tax and now includes it; `status = "closed"` now also covers refunds. No schema tool catches that; only tests that check behavior (such as consumer-driven contract tests) and good communication do. Should you use schemas? For anything with more than one consumer, yes: the cost is small, and the alternative is discovering breakages in production. Schema-less JSON is fine inside one team's boundary, or for quick prototypes. In interviews, give an example of each kind of breakage.

```python
schema = {"order_id": int, "total_cents": int}
def validate(msg):
    return [f for f, t in schema.items() if not isinstance(msg.get(f), t)]

print(validate({"order_id": 7, "total_cents": 1190}))       # structurally fine
print(validate({"order_id": 7, "total": 1190}))             # structural break: caught
print(validate({"order_id": 7, "total_cents": 1416}))       # now includes 19% VAT: not caught
# Output:
# []
# ['total_cents']
# []
```

Schemas make interfaces explicit and catch structural breakages automatically, but semantic breakages need behavioral tests and communication.

![Schemas and contract breakages](/content/15_Building_Microservices/05_Implementing_Microservice_Communication/diagrams/implementing-communication-8-schemas-and-contract-breakages.png)

*Source: [`diagrams/implementing-communication.drawio`](/content/15_Building_Microservices/05_Implementing_Microservice_Communication/diagrams/implementing-communication.drawio), page 8.*

## Avoiding breaking changes: expansion and tolerant readers

Services change constantly, so the first strategy is to change interfaces without breaking anyone. Expansion changes only add: a new optional field, a new endpoint, a new event type, a new enum value that old clients can ignore. Removing, renaming or retyping is a breaking change. When you need to replace something, add the new version alongside the old one, move consumers over, and remove the old one only when nobody uses it.

The consumer side matters just as much. A tolerant reader extracts only the fields it needs and ignores everything else, so additions never break it. It does not fail on unknown fields, does not depend on field order, and treats unknown enum values sensibly (for example as "other"). Many JSON libraries reject unknown fields by default in some configurations (Jackson's `FAIL_ON_UNKNOWN_PROPERTIES` is `true` by default, though Spring Boot turns it off), so check your settings. This is Postel's robustness principle applied to services. In interviews, describe both halves: producers that only expand, consumers that tolerate.

```python
def read_shipment(msg):                          # tolerant reader
    status = msg.get("status", "unknown")
    known = {"created", "in_transit", "delivered"}
    return msg["tracking_id"], status if status in known else "other"

print(read_shipment({"tracking_id": "T1", "status": "in_transit"}))
print(read_shipment({"tracking_id": "T2", "status": "held_at_customs", "eta": "2026-12-09"}))
# Output:
# ('T1', 'in_transit')
# ('T2', 'other')
```

Avoid breaking changes by only adding to interfaces and by writing consumers that read only what they need and tolerate the rest.

![Avoiding breaking changes: expansion and tolerant readers](/content/15_Building_Microservices/05_Implementing_Microservice_Communication/diagrams/implementing-communication-9-avoiding-breaking-changes-expansion-and.png)

*Source: [`diagrams/implementing-communication.drawio`](/content/15_Building_Microservices/05_Implementing_Microservice_Communication/diagrams/implementing-communication.drawio), page 9.*

## Catching breaking changes early

Some technologies make compatibility easier than others. Protobuf and Avro have explicit evolution rules; JSON over HTTP has none until you add a schema. Choosing technology that supports safe evolution is part of avoiding breakages. So is keeping the interface explicit: if the contract lives only in code, a refactoring can change the wire format without anyone noticing, for example a renamed class field that a serializer turns into a renamed JSON property.

Then check automatically, in the pipeline, before deployment. For Protobuf, `buf breaking` compares a change against the last released schema. For OpenAPI, tools such as oasdiff report breaking differences between versions. For events, a schema registry such as Confluent Schema Registry rejects new schema versions that violate the configured compatibility mode (`BACKWARD` by default). For behavior, consumer-driven contract tests with Pact verify the provider against what consumers actually use (topic 9). In interviews, describe a pipeline step that fails the build on a breaking change; it is much cheaper than finding it in production.

```python
old = {"order_id": "int", "total_cents": "int", "note": "str"}
new = {"order_id": "int", "total_cents": "str", "currency": "str"}

def breaking_changes(old, new):
    removed = [f"removed {f}" for f in old if f not in new]
    retyped = [f"retyped {f}" for f in old if f in new and old[f] != new[f]]
    return removed + retyped

print(breaking_changes(old, new) or "compatible")
# Output:
# ['removed note', 'retyped total_cents']
```

Pick technology with clear evolution rules, keep the contract explicit, and fail the build automatically when a change would break consumers.

![Catching breaking changes early](/content/15_Building_Microservices/05_Implementing_Microservice_Communication/diagrams/implementing-communication-10-catching-breaking-changes-early.png)

*Source: [`diagrams/implementing-communication.drawio`](/content/15_Building_Microservices/05_Implementing_Microservice_Communication/diagrams/implementing-communication.drawio), page 10.*

## Managing breaking changes

Sometimes a break is unavoidable. There are three ways to handle it. Lockstep deployment releases the producer and all consumers together; it works for one or two consumers owned by one team, but it is the opposite of independent deployability. Coexisting versions runs two deployments, say `orders-v1` and `orders-v2`, and routes old consumers to the old one; the catch is that bug fixes must go into both, and if both write data, they must share storage consistently.

Emulating the old interface keeps one deployment that serves both the new endpoint (`/v2/orders`) and the old one (`/v1/orders`), with the old endpoint implemented as an adapter over the new logic. One codebase, one data store, and old consumers migrate at their own pace. It is usually the best default, with coexisting versions reserved for short periods such as a canary of a new version. Versioning can live in the URL path, a header or the media type; URL versions are the easiest to route and observe. In interviews, compare the three and say why emulation scales best.

```python
def create_order_v2(customer_id, lines, currency):
    total = sum(qty * cents for qty, cents in lines)
    return {"customer_id": customer_id, "total": {"amount": total, "currency": currency}}

def create_order_v1(customer_id, lines):             # adapter keeps the old contract alive
    v2 = create_order_v2(customer_id, lines, currency="EUR")
    return {"customer_id": customer_id, "total_cents": v2["total"]["amount"]}

print(create_order_v1(7, [(2, 500), (1, 250)]))
print(create_order_v2(7, [(2, 500)], "USD"))
# Output:
# {'customer_id': 7, 'total_cents': 1250}
# {'customer_id': 7, 'total': {'amount': 1000, 'currency': 'USD'}}
```

Handle unavoidable breaks by emulating the old interface on top of the new code, using coexisting deployments only briefly and lockstep releases only for tiny cases.

![Managing breaking changes](/content/15_Building_Microservices/05_Implementing_Microservice_Communication/diagrams/implementing-communication-11-managing-breaking-changes.png)

*Source: [`diagrams/implementing-communication.drawio`](/content/15_Building_Microservices/05_Implementing_Microservice_Communication/diagrams/implementing-communication.drawio), page 11.*

## The social contract, usage tracking and extreme measures

Breaking changes are a people problem as much as a technical one. Agree a social contract between producers and consumers: how breaking changes are announced, how long old versions stay available (for example 90 days for internal APIs), who helps consumers migrate, and how disputes are resolved. Write it down and make it the same across teams. HTTP has standard signals for this: the `Sunset` header (RFC 8594) gives the retirement date, and the `Deprecation` header (RFC 9745) marks an endpoint as deprecated.

You cannot retire a version safely without knowing who still uses it, so track usage: require a client identifier (an API key, a service account, or a `User-Agent` convention), and record calls per version per consumer. When a consumer will not move, there are escalating options: direct conversations, deadlines with management support, and, as a last resort, scheduled brownouts, where the old version is deliberately switched off for short windows so remaining users notice. GitHub has used brownouts when retiring deprecated APIs. In interviews, show that you would measure usage before deleting anything.

```python
from collections import Counter

access_log = [("v1", "billing"), ("v2", "web"), ("v1", "billing"), ("v2", "mobile"), ("v1", "reports")]
v1_users = Counter(client for version, client in access_log if version == "v1")
print("still on v1:", dict(v1_users))
# Output:
# still on v1: {'billing': 2, 'reports': 1}
```

Retire old interfaces through an agreed social contract, measure who still calls them, and escalate to brownouts only as a last resort.

![The social contract, usage tracking and extreme measures](/content/15_Building_Microservices/05_Implementing_Microservice_Communication/diagrams/implementing-communication-12-the-social-contract-usage-tracking-and-extreme.png)

*Source: [`diagrams/implementing-communication.drawio`](/content/15_Building_Microservices/05_Implementing_Microservice_Communication/diagrams/implementing-communication.drawio), page 12.*

## DRY and code reuse across services

"Don't repeat yourself" is good advice inside a service and risky across services. A shared library used by many services is a form of coupling: if the library contains domain logic, such as an `Order` class, every service must upgrade together when it changes, or services drift onto different versions with different behavior. That can quietly recreate lockstep deployment. The general guidance is to accept some duplication across services in exchange for independence, and to share only code that is truly generic, such as logging, metrics, tracing setup and HTTP client resilience.

Client libraries are a special case. A generated client (from an OpenAPI document or a `.proto` file) is fine: it contains no business logic and can be regenerated. A hand-written client library owned by the service team is riskier, because logic tends to leak into it, and then the service's behavior depends on which client version a consumer uses. If you write one, keep it thin, let consumers choose when to upgrade, and keep the server as the source of truth. In interviews, distinguish infrastructure libraries from shared domain models.

```text
shared code                     risk   guidance
------------------------------  -----  ------------------------------------------
logging / tracing setup         low    share as a versioned library
generated API client            low    regenerate from the schema
retry/time-out HTTP wrapper     low    share; or let a service mesh do it
shared Order / Customer model   high   do not share; each service owns its model
hand-written "smart" client     high   keep thin; no business rules in it
```

Share generic infrastructure code freely, but avoid shared domain models and thick client libraries, because they couple service releases.

![DRY and code reuse across services](/content/15_Building_Microservices/05_Implementing_Microservice_Communication/diagrams/implementing-communication-13-dry-and-code-reuse-across-services.png)

*Source: [`diagrams/implementing-communication.drawio`](/content/15_Building_Microservices/05_Implementing_Microservice_Communication/diagrams/implementing-communication.drawio), page 13.*

## Service discovery

Services need to find each other's network addresses, which change as instances scale and move. The simplest mechanism is DNS: `orders.internal` resolves to a load balancer or to instance IPs. It works with every client, but caching makes it slow to react: records have a time to live, and some runtimes cache longer than the TTL (older JVMs cached forever under a security manager). Pointing DNS at a load balancer that tracks healthy instances avoids most of that.

Dynamic registries track instances as they come and go. ZooKeeper stores registrations as ephemeral nodes that disappear when a session ends. Consul offers a service catalog with health checks, a DNS interface (port 8600 by default) and an HTTP API. etcd is the Raft-based key-value store behind Kubernetes, where a Service gives pods a stable name such as `orders.shop.svc.cluster.local` and a virtual IP, while EndpointSlices list the ready pods. Rolling your own (Netflix built Eureka) is rarely worth it now. Inside Kubernetes, use its built-in discovery. In interviews, explain how unhealthy instances are removed and how quickly clients notice.

```python
import time

registry = {}                                  # name -> {instance: last_heartbeat}
def heartbeat(name, addr, now): registry.setdefault(name, {})[addr] = now
def lookup(name, now, ttl=10):
    return sorted(a for a, seen in registry.get(name, {}).items() if now - seen <= ttl)

t0 = time.time()
heartbeat("orders", "10.0.1.5:8080", t0)
heartbeat("orders", "10.0.1.6:8080", t0 - 30)  # stopped sending heartbeats
print(lookup("orders", t0))
# Output:
# ['10.0.1.5:8080']
```

Service discovery maps service names to live instances, through DNS with care for caching or through registries such as Consul and Kubernetes Services.

![Service discovery](/content/15_Building_Microservices/05_Implementing_Microservice_Communication/diagrams/implementing-communication-14-service-discovery.png)

*Source: [`diagrams/implementing-communication.drawio`](/content/15_Building_Microservices/05_Implementing_Microservice_Communication/diagrams/implementing-communication.drawio), page 14.*

## API gateways

An API gateway sits at the edge of your system and handles traffic from outside: mobile apps, browsers and partners. It routes requests to the right service, terminates TLS, checks API keys or tokens, enforces rate limits and quotas, and often publishes a developer portal. Examples include Kong, Apigee, AWS API Gateway, Azure API Management, and gateways built on Envoy. The Kubernetes Gateway API is the newer standard way to configure such edge routing inside a cluster.

Use a gateway for north-south traffic, that is, between the outside world and your services, especially when you expose APIs to third parties and need keys, quotas and usage reports. What to avoid: putting business logic or heavy request aggregation into the gateway, which creates a shared bottleneck that every team must change and turns it into a new monolith; and routing internal east-west traffic through it, which adds a hop and a central point of failure. Keep gateway configuration owned by teams through self-service, not by a central gatekeeper team. In interviews, list what belongs in a gateway and what does not.

```python
RATE = {"partner-a": 2}
used = {}
routes = {"/v1/orders": "orders", "/v1/catalog": "catalog"}

def gateway(api_key, path):
    if api_key not in RATE:
        return 401, None
    used[api_key] = used.get(api_key, 0) + 1
    if used[api_key] > RATE[api_key]:
        return 429, None
    return 200, routes.get(path, "404")

print([gateway("partner-a", "/v1/orders") for _ in range(3)], gateway("nobody", "/v1/orders"))
# Output:
# [(200, 'orders'), (200, 'orders'), (429, None)] (401, None)
```

An API gateway handles edge concerns such as routing, TLS, authentication and rate limits for outside callers, and should stay free of business logic.

![API gateways](/content/15_Building_Microservices/05_Implementing_Microservice_Communication/diagrams/implementing-communication-15-api-gateways.png)

*Source: [`diagrams/implementing-communication.drawio`](/content/15_Building_Microservices/05_Implementing_Microservice_Communication/diagrams/implementing-communication.drawio), page 15.*

## Service meshes and other protocols

A service mesh handles east-west traffic between services. In the classic design, each service instance gets a sidecar proxy (Envoy in Istio, the Rust-based linkerd2-proxy in Linkerd) that intercepts all its inbound and outbound traffic. A control plane (`istiod` in Istio) pushes configuration to the proxies. The mesh then provides, without application code changes, mutual TLS between services, retries, time-outs, circuit breaking, traffic splitting for canaries, and uniform metrics and traces. Istio's ambient mode, generally available since Istio 1.24 (2024), replaces per-pod sidecars with a per-node proxy (ztunnel) plus optional waypoint proxies.

Are meshes "smart pipes" that bring back the enterprise service bus? Not if they stay generic: a mesh should carry policy that is the same for every service (encryption, retries, telemetry), never business rules. Do you need one? With a handful of services, libraries and a load balancer are simpler; meshes add moving parts, latency (typically a millisecond or less per hop) and expertise. They pay off with many services, many languages and strong security requirements. Meshes mainly handle HTTP and gRPC; other protocols, such as Kafka or database traffic, get only basic TCP-level features.

```yaml
# Illustrative Istio VirtualService: 3 s time-out, 2 retries, 10% canary
apiVersion: networking.istio.io/v1
kind: VirtualService
metadata: {name: orders}
spec:
  hosts: [orders]
  http:
    - timeout: 3s
      retries: {attempts: 2, perTryTimeout: 1s, retryOn: "5xx,connect-failure"}
      route:
        - destination: {host: orders, subset: v1}
          weight: 90
        - destination: {host: orders, subset: v2}
          weight: 10
```

A service mesh moves generic traffic policy (mTLS, retries, time-outs, traffic splitting, telemetry) out of services into proxies, which pays off at larger scale.

![Service meshes and other protocols](/content/15_Building_Microservices/05_Implementing_Microservice_Communication/diagrams/implementing-communication-16-service-meshes-and-other-protocols.png)

*Source: [`diagrams/implementing-communication.drawio`](/content/15_Building_Microservices/05_Implementing_Microservice_Communication/diagrams/implementing-communication.drawio), page 16.*

## Documenting services

Explicit schemas are the foundation of documentation: OpenAPI (3.1 aligns with JSON Schema) for HTTP APIs, `.proto` files for gRPC (with server reflection so tools can discover methods), and AsyncAPI for event-driven interfaces. Publish them in a known place, generate human-readable docs from them (Swagger UI, Redoc), and keep them in the same repository as the code so they change together.

A self-describing system goes further: a catalog that tells people what exists, who owns it and how it behaves right now. Backstage, an open-source developer portal from Spotify (now a CNCF project), is a common choice: each repository includes a `catalog-info.yaml` with owner, lifecycle, API definitions and dependencies, and the portal links to docs, dashboards, deployment status and on-call rotations. Do not forget the humans: a new engineer needs to know which team owns a service, how to reach them, where its runbook is and which SLOs it promises. In summary, this topic is about keeping interfaces explicit, compatible and simple to use: choose RPC, REST, GraphQL or brokers per need, evolve schemas safely, handle unavoidable breaks socially as well as technically, share infrastructure rather than domain code, and connect services through discovery, gateways and meshes that carry no business logic. In interviews, mention ownership metadata and live data (health, versions) as part of documentation, not only API schemas.

```yaml
# Illustrative Backstage catalog-info.yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: orders
  description: Creates and tracks customer orders
  annotations: {pagerduty.com/service-id: PXXXXXX}
spec:
  type: service
  lifecycle: production
  owner: team-checkout
  providesApis: [orders-api]
  dependsOn: [component:inventory, resource:orders-db]
```

Document services with explicit, published schemas and a self-describing catalog that shows owners, dependencies, runbooks and live status.

![Documenting services](/content/15_Building_Microservices/05_Implementing_Microservice_Communication/diagrams/implementing-communication-17-documenting-services.png)

*Source: [`diagrams/implementing-communication.drawio`](/content/15_Building_Microservices/05_Implementing_Microservice_Communication/diagrams/implementing-communication.drawio), page 17.*
