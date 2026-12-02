# Encoding and Evolution

How data is turned into bytes and how those bytes stay readable as code changes. Old and new versions always coexist, so every format and every dataflow needs backward and forward compatibility.

## Key points

- **Terminology** — encoding (serialization) versus serializable isolation; backward means new reads old, forward means old reads new.
- **Language-specific formats** — one language, poor versioning, remote-code-execution risk.
- **JSON, XML, CSV** — universal; number precision, Base64 binary, no schema in CSV.
- **JSON Schema and binary JSON** — validation with open versus closed models; MessagePack/BSON/CBOR save little.
- **Protocol Buffers and Thrift** — field tags and wire types; tags are forever; add optional fields.
- **Avro** — values only; writer's and reader's schemas resolved by name; defaults make changes safe.
- **Writer's schema** — file header, version per record, or schema registry; schemas can be generated from tables.
- **Schemas** — compact, documented, checkable, typed.
- **Databases** — data outlives code; lazy migrations; preserve unknown fields; archive in one schema.
- **REST and RPC** — the network is not a function call; timeouts, retries, idempotency keys.
- **Discovery and meshes** — health-checked routing, layer-7 balancing for gRPC, sidecar proxies.
- **API evolution** — additive changes, explicit versions, deprecation with usage data.
- **Durable execution** — replay from history; deterministic workflow code, idempotent activities.
- **Brokers and actors** — asynchronous, buffered, decoupled; same compatibility rules.

## Example

Compare encoded sizes of the same record:

```python
import json, struct
rec = {"id": 42, "temp": 21, "site": "lab"}
as_json = json.dumps(rec, separators=(",", ":")).encode()
as_tagged = bytes([0x08, 42, 0x10, 21, 0x1a, 3]) + b"lab"     # protobuf-style: tag+type, value
as_avro_like = struct.pack("BB", 42 * 2, 21 * 2) + bytes([3 * 2]) + b"lab"   # zigzag ints, len-prefixed str
print(len(as_json), len(as_tagged), len(as_avro_like))
# Output:
# 32 9 6
```

## Prerequisites

- [Topic 4](#14_Designing_Data_Intensive_Applications/04_Storage_and_Retrieval): how records reach disk.
- JSON and HTTP basics; rolling deployments.
- Helpful: [schema evolution](#09_System_Design_Interview/14_Encoding_Serialization_and_Schema_Evolution/concepts/schema-evolution) and [schema registry](#09_System_Design_Interview/14_Encoding_Serialization_and_Schema_Evolution/concepts/schema-registry) in the system-design course.
