# Implementing Microservice Communication — Drills

Answer each drill before reading its answer.

## Pick the protocol

Choose a protocol for each interface and justify it in one line: (a) a public API for partners in many languages; (b) a high-volume internal call between two Go services that need streaming; (c) a mobile app home screen that needs data from five services; (d) `OrderPlaced` facts for six consuming services, one of which joins next quarter and needs history.

**Answer**

(a) REST over HTTP with an OpenAPI document: universal tooling, HTTP caching, easy to try. (b) gRPC: compact binary encoding, streaming and deadlines, and both sides are internal. (c) GraphQL (or a backend for frontend) at the edge: one round trip, client-selected fields. (d) Kafka with a schema registry: retained, replayable topic so the new consumer can read history. See [remote procedure calls and gRPC](#15_Building_Microservices/05_Implementing_Microservice_Communication/concepts/remote-procedure-calls-and-grpc), [REST over HTTP](#15_Building_Microservices/05_Implementing_Microservice_Communication/concepts/rest-over-http), [GraphQL](#15_Building_Microservices/05_Implementing_Microservice_Communication/concepts/graphql) and [broker choices and Kafka](#15_Building_Microservices/05_Implementing_Microservice_Communication/concepts/broker-choices-and-kafka).

## Structural or semantic?

Classify each change and say whether a schema check would catch it: (a) `amount` changes from integer cents to a decimal string; (b) `shipped_at` is now in UTC instead of local time, same format; (c) the `discount` field is removed; (d) `status = "cancelled"` now also covers fraud holds.

**Answer**

(a) Structural (type change): caught. (b) Semantic: same shape, different meaning, not caught. (c) Structural (removal): caught. (d) Semantic: not caught. Semantic changes need consumer-driven contract tests that check behavior, plus clear communication and, often, a new field or event type instead of a redefined one. See [schemas and contract breakages](#15_Building_Microservices/05_Implementing_Microservice_Communication/concepts/schemas-and-contract-breakages).

## Make the reader tolerant

This consumer crashes when the producer adds a new `channel` value `"kiosk"`. Fix it.

```python
KNOWN = {"web", "mobile"}
def channel_label(event):
    if "channel" not in event:
        return "unknown"
    return event["channel"] if event["channel"] in KNOWN else "other"

print([channel_label(e) for e in ({"channel": "web"}, {"channel": "kiosk"}, {})])
# Output:
# ['web', 'other', 'unknown']
```

**Answer**

The original code probably did `LABELS[event["channel"]]`, which raises `KeyError` on unknown values and on missing fields. A tolerant reader maps unknown enum values to a fallback and treats a missing field as unknown, so producers can add values without breaking it. See [avoiding breaking changes: expansion and tolerant readers](#15_Building_Microservices/05_Implementing_Microservice_Communication/concepts/avoiding-breaking-changes-expansion-and-tolerant-readers).

## Choose how to ship a breaking change

The `customers` service must split `name` into `given_name` and `family_name`. Eight consumers are owned by five teams. Compare lockstep deployment, coexisting versions and emulation, and choose.

**Answer**

Lockstep would need eight coordinated releases across five teams: not realistic. Coexisting `customers-v1` and `customers-v2` deployments would need fixes in both and shared data handling. Emulation is best: add `/v2/customers` with the new fields, keep `/v1/customers` as an adapter that joins the names, track v1 usage per consumer, and retire v1 after the agreed deprecation period with `Deprecation` and `Sunset` headers. See [managing breaking changes](#15_Building_Microservices/05_Implementing_Microservice_Communication/concepts/managing-breaking-changes) and [the social contract, usage tracking and extreme measures](#15_Building_Microservices/05_Implementing_Microservice_Communication/concepts/the-social-contract-usage-tracking-and-extreme-measures).

## Spot the shared-library trap

Twelve services depend on `company-domain` version 4, which contains `Order`, `Customer` and a `calculateTax()` method. The tax team needs to change `calculateTax()` for a new law effective in 30 days. What problem do they face, and what should change?

**Answer**

Every service that calculates tax must upgrade the library and redeploy before the deadline, or different services will compute different tax for the same order. The shared domain library has created lockstep deployment. Move tax calculation into a tax service (or one owning service) that others call, and stop sharing domain models; keep shared libraries for generic infrastructure only. See [DRY and code reuse across services](#15_Building_Microservices/05_Implementing_Microservice_Communication/concepts/dry-and-code-reuse-across-services).

## Explain the stale address

After an autoscaling event, a Java service keeps sending requests to an IP that no longer exists, even though DNS shows the new IPs. What are likely causes and fixes?

**Answer**

The client is caching the DNS answer longer than the record's TTL (JVM `networkaddress.cache.ttl`, or a connection pool holding connections to the old IP), so it never re-resolves. Fixes: set a short JVM DNS cache TTL, recycle pooled connections periodically, or point the name at a stable load balancer or Kubernetes Service virtual IP so instance changes do not require client re-resolution. See [service discovery](#15_Building_Microservices/05_Implementing_Microservice_Communication/concepts/service-discovery).

## Gateway or mesh?

Assign each requirement to an API gateway, a service mesh, or neither: (a) per-partner API keys and quotas; (b) mutual TLS between all internal services; (c) 5% of internal traffic to `pricing` v2; (d) "orders over 1,000 EUR need manager approval".

**Answer**

(a) API gateway: north-south edge concern. (b) Service mesh: uniform east-west policy. (c) Service mesh (or the gateway, if the traffic comes from outside): traffic splitting. (d) Neither: it is a business rule and belongs in the orders service or a workflow. Putting business logic in gateways or meshes recreates a central bottleneck. See [API gateways](#15_Building_Microservices/05_Implementing_Microservice_Communication/concepts/api-gateways) and [service meshes and other protocols](#15_Building_Microservices/05_Implementing_Microservice_Communication/concepts/service-meshes-and-other-protocols).

## Make "durable" precise

A team says their Kafka topic is "durable" but they lost messages when a broker disk failed. Their producer uses `acks=1` and the topic has replication factor 1. What settings would you recommend?

**Answer**

With one replica, a disk failure loses data; with `acks=1`, the producer is acknowledged before followers copy the message. Use replication factor 3, `min.insync.replicas=2` and producer `acks=all` (the default in Kafka 3.0 and later), with idempotence enabled, so a write is acknowledged only once two replicas have it. Consumers should still tolerate duplicates. See [message brokers: queues, topics, delivery and trust](#15_Building_Microservices/05_Implementing_Microservice_Communication/concepts/message-brokers-queues-topics-delivery-and-trust).

## Fail the build on a breaking change

Write the pipeline check you would add for a service that publishes a `.proto` API and an OpenAPI document.

```sh
# Illustrative CI steps (need buf and oasdiff installed; not run here)
buf breaking proto/ --against '.git#branch=main,subdir=proto'
oasdiff breaking openapi-main.yaml openapi.yaml --fail-on ERR
```

**Answer**

Compare each changed contract with the version on `main` (or the last released version) and fail the build on any breaking difference: `buf breaking` for Protobuf, oasdiff for OpenAPI. Add consumer-driven contract tests for behavior that schemas cannot express. See [catching breaking changes early](#15_Building_Microservices/05_Implementing_Microservice_Communication/concepts/catching-breaking-changes-early).
