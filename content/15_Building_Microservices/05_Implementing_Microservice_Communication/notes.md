# Implementing Microservice Communication

The technologies behind service communication (gRPC, REST, GraphQL, brokers), how data is encoded and described by schemas, how to change interfaces without breaking consumers, and the infrastructure that connects services: discovery, gateways, meshes and documentation.

## Key points

- **Goals** — backward compatibility, explicit interfaces, technology agnosticism, simplicity for consumers, hidden internals.
- **gRPC** — Protobuf over HTTP/2, codegen, streaming, deadlines; best for internal calls.
- **REST** — resources, HTTP methods, status codes, caching, optional hypermedia; best for public and most internal APIs.
- **GraphQL** — client-selected fields in one request; control query cost and batch resolvers; best at the edge.
- **Brokers** — queues share work, topics fan out; durability depends on replication and acks; at-least-once delivery.
- **Kafka** — partitioned, retained logs; ordering per key; consumer groups and replay; KRaft since 4.0.
- **Formats** — JSON for readability, Protobuf or Avro for compactness and explicit evolution.
- **Schemas** — catch structural breaks; semantic breaks need behavioral tests.
- **Avoiding breaks** — expand only; tolerant readers; check compatibility in CI.
- **Managing breaks** — emulate the old interface; coexist briefly; lockstep only for tiny cases.
- **Social contract** — deprecation policy, `Deprecation` and `Sunset` headers, usage tracking, brownouts.
- **Code reuse** — share infrastructure, not domain models; keep client libraries thin.
- **Discovery** — DNS with caching care, Consul, Kubernetes Services.
- **Gateways and meshes** — gateway for north-south edge concerns; mesh for east-west policy; no business logic in either.
- **Documentation** — OpenAPI, AsyncAPI, `.proto`, and a catalog such as Backstage with owners and runbooks.

## Example

Detect breaking field changes between two schema versions:

```python
old = {"id": "int", "email": "str", "name": "str"}
new = {"id": "int", "email": "str", "given_name": "str", "family_name": "str"}
print([f for f in old if f not in new or old[f] != new[f]])
# Output:
# ['name']
```

Removing `name` breaks old consumers, so ship the new fields alongside it and remove it later.

## Prerequisites

- [Topic 4](#15_Building_Microservices/04_Microservice_Communication_Styles): communication styles.
- Helpful: [protocol buffers and field tags](#14_Designing_Data_Intensive_Applications/05_Encoding_and_Evolution/concepts/protocol-buffers-and-field-tags), [schema registry](#09_System_Design_Interview/14_Encoding_Serialization_and_Schema_Evolution/concepts/schema-registry), [rest or rpc](#09_System_Design_Interview/10_Networking_and_Communication/concepts/rest-or-rpc) and [service discovery](#09_System_Design_Interview/12_Microservices_and_System_Decomposition/concepts/service-discovery) in other courses.
