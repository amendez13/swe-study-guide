# Encoding and Evolution

## Encoding, decoding and the terminology clash

Programs hold data in memory as objects, structs, lists and hash maps full of pointers that only make sense inside one process. To write data to a file or send it over a network, you must turn it into a self-contained sequence of bytes. That translation is called encoding, also known as serialization or marshalling. The reverse is decoding (parsing, deserialization, unmarshalling). Note the terminology clash: "serializable" also names the strongest transaction isolation level in [topic 8](#14_Designing_Data_Intensive_Applications/08_Transactions), which has nothing to do with byte formats, so this course says "encoding" for the byte-format meaning.

Encoding matters for evolvability. In a live system, old and new code versions run at the same time during a rolling deploy, and mobile apps may never update. Data written by one version must be readable by another. Backward compatibility means newer code can read data written by older code, which is usually easy because you know the old format. Forward compatibility means older code can read data written by newer code, which is harder, because old code must ignore things it does not understand. Interviewers probe this with "you add a field; what happens to the service still running last week's build?"

```text
          writer version → reader version
backward  old data      → new code   (new code knows the old format)
forward   new data      → old code   (old code must skip unknown parts)
rolling deploy: both directions happen at once
```

Encoding turns in-memory objects into bytes, and every format choice is really a choice about backward and forward compatibility.

![Encoding, decoding and the terminology clash](/content/14_Designing_Data_Intensive_Applications/05_Encoding_and_Evolution/diagrams/encoding-1-encoding-decoding-and-the-terminology-clash.png)

*Source: [`diagrams/encoding.drawio`](/content/14_Designing_Data_Intensive_Applications/05_Encoding_and_Evolution/diagrams/encoding.drawio), page 1.*

## Language-specific formats

Most languages have built-in serialization: Java's `java.io.Serializable`, Python's `pickle`, Ruby's `Marshal`, and .NET's old `BinaryFormatter`. They are convenient because one call saves any object graph, but they have serious problems. The data is tied to one language, so a Go service cannot read a pickled Python object. Versioning is usually an afterthought, so a refactored class may fail to load old data. Performance and size are often poor; Java's built-in serialization is notoriously bloated.

The worst problem is security. Decoding can instantiate arbitrary classes and run their code, so decoding untrusted bytes can lead to remote code execution. This is the root cause of a long series of Java deserialization CVEs (Apache Commons Collections gadget chains), and the Python documentation warns never to unpickle data from an untrusted source. Microsoft has deprecated `BinaryFormatter` and removed it in .NET 9. In interviews, the right answer is to use language-specific formats only for short-lived, trusted, same-process data such as a local cache, and to use a language-neutral format with a schema for anything stored or sent between services.

```python
import pickle
class Evil:
    def __reduce__(self):               # tells pickle how to rebuild the object... by calling a function
        return (print, ("code ran during unpickling!",))
payload = pickle.dumps(Evil())
pickle.loads(payload)                    # never do this with untrusted bytes
# Output:
# code ran during unpickling!
```

Language-specific serialization is convenient but locks you to one language, versions poorly and can execute code on decode, so never use it across trust boundaries.

![Language-specific formats](/content/14_Designing_Data_Intensive_Applications/05_Encoding_and_Evolution/diagrams/encoding-2-language-specific-formats.png)

*Source: [`diagrams/encoding.drawio`](/content/14_Designing_Data_Intensive_Applications/05_Encoding_and_Evolution/diagrams/encoding.drawio), page 2.*

## JSON, XML and CSV pitfalls

JSON, XML and CSV are text formats that every language can read, which makes them the default for public APIs and data exchange. They are human-readable but have well-known pitfalls. JSON does not distinguish integers from floats, and JavaScript parses every number as a 64-bit float, so integers above 2^53 lose precision. That is why the Twitter API added string versions of its 64-bit tweet IDs. JSON and XML have no binary type, so bytes travel as Base64, which is about 33% larger.

CSV has no schema at all: the meaning of each column is an external agreement, quoting and escaping rules vary between tools, and a comma or newline inside a value breaks naive parsers. XML has optional schemas but is verbose and complex (namespaces, attributes versus elements). Text formats are also larger and slower to parse than binary ones. They remain good choices for interoperability between organizations, where agreeing on a format matters more than efficiency. In interviews, mention specific failure modes: large IDs, time zones in date strings, floating-point money, and the lack of a schema. The system-design [JSON and XML](#09_System_Design_Interview/14_Encoding_Serialization_and_Schema_Evolution/concepts/json-and-xml) card covers more.

```python
import json
big_id = 2**53 + 1
as_float = json.loads(json.dumps(big_id), parse_int=float)   # what a JavaScript client does
print(big_id, int(as_float), big_id == int(as_float))
# Output:
# 9007199254740993 9007199254740992 False
```

Text formats are universal but imprecise: JSON numbers lose precision above 2^53, binary needs Base64, and CSV has no schema.

![JSON, XML and CSV pitfalls](/content/14_Designing_Data_Intensive_Applications/05_Encoding_and_Evolution/diagrams/encoding-3-json-xml-and-csv-pitfalls.png)

*Source: [`diagrams/encoding.drawio`](/content/14_Designing_Data_Intensive_Applications/05_Encoding_and_Evolution/diagrams/encoding.drawio), page 3.*

## JSON Schema and binary JSON encodings

JSON Schema is a vocabulary for describing and validating JSON documents: types, required properties, enums, numeric ranges, string patterns and nested object shapes. OpenAPI uses it to describe HTTP API payloads, and Kafka schema registries support it alongside Avro and Protobuf. It is powerful but complicated, especially around `additionalProperties`. With an open content model (extra fields allowed), adding fields is forward compatible but typos go unnoticed. With a closed model (`additionalProperties: false`), validation is strict but any new field breaks old validators.

Binary JSON variants keep JSON's data model but encode it more compactly and add a few types. MessagePack, CBOR (used in WebAuthn and IoT), BSON (MongoDB's storage format, which adds dates and binary data) and Smile all work this way. Because they have no schema, every record still includes every field name, so savings are modest, often 10–30%. Formats with a schema can drop the names and do much better, as the [Protocol Buffers](#14_Designing_Data_Intensive_Applications/05_Encoding_and_Evolution/concepts/protocol-buffers-and-field-tags) card shows. In an interview, binary JSON is a reasonable answer for "same flexibility, a bit smaller and faster", but not for strong compatibility guarantees.

```python
import json
record = {"sensorId": "boiler-3", "temperatureC": 71, "alarms": ["low-pressure"]}
text = json.dumps(record, separators=(",", ":")).encode()
names = sum(len(k) for k in record)
print(len(text), "bytes as JSON;", names, "of them are field names")
# Output:
# 67 bytes as JSON; 26 of them are field names
```

JSON Schema adds validation to JSON with tricky open-versus-closed choices, and binary JSON variants save space only modestly because they still carry every field name.

![JSON Schema and binary JSON encodings](/content/14_Designing_Data_Intensive_Applications/05_Encoding_and_Evolution/diagrams/encoding-4-json-schema-and-binary-json-encodings.png)

*Source: [`diagrams/encoding.drawio`](/content/14_Designing_Data_Intensive_Applications/05_Encoding_and_Evolution/diagrams/encoding.drawio), page 4.*

## Protocol Buffers and field tags

Protocol Buffers (protobuf, from Google) needs a schema in a `.proto` file, from which code generators produce classes in many languages. Each field has a type and a field tag number, such as `string sku = 1;`. The binary encoding stores tags instead of names: each field is a varint key combining the tag number and a wire type, followed by the value. Integers use variable-length encoding, so small numbers take one byte. Apache Thrift, developed at Facebook, uses the same approach with its binary and compact protocols.

Because the bytes contain only tags, the encoding is much smaller than JSON, and field names can be renamed freely since they never appear on the wire. Tags are the contract: never change a field's tag number, and never reuse a deleted tag (mark it `reserved`). Proto3 has no `required` fields, and unset scalar fields decode as default values (0, empty string), so you cannot tell "unset" from "zero" unless you declare the field `optional`. gRPC uses protobuf as its message format, which is a common interview link. The [protobuf and Thrift](#09_System_Design_Interview/14_Encoding_Serialization_and_Schema_Evolution/concepts/protocol-buffers-and-thrift) system-design card has the API-level view.

```python
def varint(n):
    out = bytearray()
    while True:
        b = n & 0x7F; n >>= 7
        out.append(b | (0x80 if n else 0))
        if not n: return bytes(out)
def field_varint(tag, value): return varint(tag << 3 | 0) + varint(value)           # wire type 0
def field_bytes(tag, data): return varint(tag << 3 | 2) + varint(len(data)) + data   # wire type 2
msg = field_bytes(1, b"bolt") + field_varint(2, 1500)
print(msg.hex(" "), len(msg), "bytes")
# Output:
# 0a 04 62 6f 6c 74 10 dc 0b 9 bytes
```

Protocol Buffers encode fields by numeric tag and wire type with compact varints, so tags, not names, are the permanent contract.

![Protocol Buffers and field tags](/content/14_Designing_Data_Intensive_Applications/05_Encoding_and_Evolution/diagrams/encoding-5-protocol-buffers-and-field-tags.png)

*Source: [`diagrams/encoding.drawio`](/content/14_Designing_Data_Intensive_Applications/05_Encoding_and_Evolution/diagrams/encoding.drawio), page 5.*

## Schema evolution with field tags

Field tags make compatibility rules simple. To add a field, give it a new tag number. Old code reading new data sees an unknown tag; the wire type tells it how many bytes to skip, so forward compatibility holds. Modern protobuf runtimes even preserve unknown fields when re-encoding, so a message can pass through an old service without losing the new field. New code reading old data finds the field missing and uses the default value, so backward compatibility holds as long as the new field is optional or has a sensible default.

To remove a field, stop writing it and reserve its tag and name so nobody reuses them. Changing a field's type is risky. Some changes are wire-compatible: `int32` to `int64` works, but old readers truncate values that no longer fit in 32 bits. Changing a singular field to `repeated` is also compatible in proto3 for some types. Renaming is free. In interviews, list the rules confidently: add with new tags, never reuse tags, make new fields optional, and test compatibility automatically, for example with `buf breaking` in CI, which compares the schema with the last released version.

```python
def decode(buf):
    fields, i = {}, 0
    while i < len(buf):
        key = buf[i]; tag, wire = key >> 3, key & 7; i += 1
        if wire == 0: fields[tag] = buf[i]; i += 1            # (single-byte varints only, for brevity)
        else: n = buf[i]; fields[tag] = buf[i + 1:i + 1 + n]; i += 1 + n
    return fields
new_msg = bytes([0x0a, 4]) + b"bolt" + bytes([0x18, 7])        # tag 3 is new
old_reader = {1: "sku"}                                  # old code knows only tag 1
print({old_reader.get(t, f"unknown#{t}"): v for t, v in decode(new_msg).items()})
# Output:
# {'sku': b'bolt', 'unknown#3': 7}
```

Add fields with fresh optional tags, never reuse tags, and let old readers skip unknown tags by wire type to keep both directions of compatibility.

![Schema evolution with field tags](/content/14_Designing_Data_Intensive_Applications/05_Encoding_and_Evolution/diagrams/encoding-6-schema-evolution-with-field-tags.png)

*Source: [`diagrams/encoding.drawio`](/content/14_Designing_Data_Intensive_Applications/05_Encoding_and_Evolution/diagrams/encoding.drawio), page 6.*

## Avro: writer's and reader's schemas

Apache Avro, from the Hadoop ecosystem, also uses a schema but encodes no tags at all: the bytes are just the values, concatenated in schema order, so it is the most compact of the three. To decode, you need the exact schema the data was written with, the writer's schema. The application decoding it has its own reader's schema. The Avro library resolves the two by matching fields by name: fields in the writer's schema that the reader lacks are skipped, and fields the reader expects but the writer lacks are filled from the reader's default values.

That gives the evolution rules. You may add or remove a field only if it has a default value. Adding a field with a default keeps backward compatibility, because new readers fill the default for old data, and removing a field with a default keeps forward compatibility, because old readers fill the default for new data. Null is allowed only through a union type such as `["null", "string"]`, with `null` as the default. Renames need aliases in the reader's schema, which works backward but not forward. Changing types is allowed where Avro can convert, such as `int` to `long`. Interviewers like Avro because it shows schema resolution as an explicit step rather than an implicit tag match.

```python
writer = ["name", "count"]                                  # the field order used to encode
reader = {"name": None, "region": "unknown"}                # the reader's fields with defaults
record_bytes = ["bolt", 3]                                  # Avro stores only values, in writer order
decoded = dict(zip(writer, record_bytes))
resolved = {f: decoded.get(f, default) for f, default in reader.items()}   # match by name, fill defaults
print(resolved)
# Output:
# {'name': 'bolt', 'region': 'unknown'}
```

Avro stores bare values and resolves the writer's schema against the reader's by field name, so fields may be added or removed only when they have defaults.

![Avro: writer's and reader's schemas](/content/14_Designing_Data_Intensive_Applications/05_Encoding_and_Evolution/diagrams/encoding-7-avro-writer-s-and-reader-s-schemas.png)

*Source: [`diagrams/encoding.drawio`](/content/14_Designing_Data_Intensive_Applications/05_Encoding_and_Evolution/diagrams/encoding.drawio), page 7.*

## Finding the writer's schema and dynamically generated schemas

Since Avro data cannot be decoded without the writer's schema, the reader must find it, and the answer depends on context. A large file of many records (an Avro object container file, common in data lakes) stores the writer's schema once in its header. In a database where records were written over years with different schemas, each record carries a small version number pointing to a table of schemas. In Kafka, each message starts with a magic byte and a 4-byte schema ID, and consumers fetch the schema from a schema registry such as Confluent Schema Registry or Apicurio, which can also reject incompatible new versions. For a network connection, the two sides can negotiate the schema once when the connection opens.

Avro's tag-free design makes it a good fit for dynamically generated schemas. To dump a relational database to Avro, generate a schema from the table definitions: one record type per table and one field per column. If the database schema changes, generate a new Avro schema. Fields match by name, so no one has to assign tag numbers by hand. With protobuf, someone would have to keep the column-to-tag mapping stable forever. Debezium and many ETL tools generate Avro schemas from database schemas this way.

```python
import json, struct
registry = {17: {"type": "record", "name": "Order", "fields": [{"name": "id", "type": "long"}]}}
message = b"\x00" + struct.pack(">I", 17) + b"<avro bytes>"      # Confluent wire format
magic, schema_id = message[0], struct.unpack(">I", message[1:5])[0]
print(magic, schema_id, json.dumps(registry[schema_id]["fields"]))
# Output:
# 0 17 [{"name": "id", "type": "long"}]
```

Readers find Avro's writer's schema in a file header, a per-record version or a schema registry, and tag-free schemas can be generated automatically from database tables.

![Finding the writer's schema and dynamically generated schemas](/content/14_Designing_Data_Intensive_Applications/05_Encoding_and_Evolution/diagrams/encoding-8-finding-the-writer-s-schema-and-dynamically.png)

*Source: [`diagrams/encoding.drawio`](/content/14_Designing_Data_Intensive_Applications/05_Encoding_and_Evolution/diagrams/encoding.drawio), page 8.*

## The merits of schemas

Binary formats with schemas (Protocol Buffers, Avro, Thrift) have several advantages over schemaless JSON. They are much more compact because field names are omitted. The schema is documentation that is always up to date, because decoding depends on it. A registry of schemas lets you check forward and backward compatibility before deploying. In statically typed languages, code generation gives compile-time type checking of the data you produce and consume.

They also have costs: an extra build step for code generation, a less readable wire format that needs tools to inspect, and coordination around a shared schema repository. In practice, many organizations use Protobuf with gRPC for internal service-to-service calls, Avro or Protobuf with a registry for Kafka topics, Parquet for analytical files, and JSON for public HTTP APIs where readability and ubiquity matter most. The general lesson is that schema evolution can give the flexibility of schemaless JSON while still guaranteeing data quality. In interviews, a senior candidate proposes a schema registry with compatibility checks in CI when a design includes many producers and consumers of the same events.

```text
              size   self-describing   compat checks   codegen/types   human-readable
JSON          large  yes (names)       optional        optional        yes
MessagePack   med    yes (names)       no              no              no
Protobuf      small  no (tags)         yes (buf)       yes             no
Avro          small  no (schema id)    yes (registry)  optional        no
```

Schema-based binary formats give compactness, always-current documentation, compatibility checks and typed code, at the cost of tooling and a less readable wire format.

![The merits of schemas](/content/14_Designing_Data_Intensive_Applications/05_Encoding_and_Evolution/diagrams/encoding-9-the-merits-of-schemas.png)

*Source: [`diagrams/encoding.drawio`](/content/14_Designing_Data_Intensive_Applications/05_Encoding_and_Evolution/diagrams/encoding.drawio), page 9.*

## Dataflow through databases

Encoded data flows between processes in three main ways: through databases, through service calls, and through asynchronous messages. In a database, the process that writes a record encodes it and a future process decodes it. That future process may be a newer version of the same service, so you are in effect sending a message to your future self. Different values in the same table are written at different times by different code versions, because data outlives code. A table may hold rows written over five years while the current code is two days old.

Two problems follow. First, rewriting all old data into a new format on every schema change (a migration) is expensive on large tables, so databases support lazy changes: in Postgres and MySQL 8, adding a nullable column or a column with a constant default is a metadata change, and old rows return the default when read. Second, an old code version may read a row, ignore a column it does not know, and write the row back, silently deleting the new column's value. Code must preserve unknown fields. Archival storage, such as a nightly snapshot or a data dump to the warehouse, is written all at once and never modified, so encode it in one consistent current schema, ideally in Avro object container files or Parquet.

```python
row = {"id": 1, "name": "Ana", "nickname": "ana_b"}        # written by v2 code
OLD_FIELDS = {"id", "name"}
def old_update_bad(r):                                     # v1 code drops unknown fields
    return {k: v for k, v in r.items() if k in OLD_FIELDS} | {"name": "Ana B."}
def old_update_good(r):                                    # v1 code preserves them
    return r | {"name": "Ana B."}
print(old_update_bad(row)); print(old_update_good(row))
# Output:
# {'id': 1, 'name': 'Ana B.'}
# {'id': 1, 'name': 'Ana B.', 'nickname': 'ana_b'}
```

Database rows outlive the code that wrote them, so readers must handle old shapes, writers must preserve unknown fields, and archives should be written in one current schema.

![Dataflow through databases](/content/14_Designing_Data_Intensive_Applications/05_Encoding_and_Evolution/diagrams/encoding-10-dataflow-through-databases.png)

*Source: [`diagrams/encoding.drawio`](/content/14_Designing_Data_Intensive_Applications/05_Encoding_and_Evolution/diagrams/encoding.drawio), page 10.*

## Services: REST and RPC

In the second mode of dataflow, a client sends a request to a service over the network and waits for a response. Web services use HTTP. REST is a design style built on HTTP's own features: resources identified by URLs, standard methods (GET, PUT, POST, DELETE), status codes, cache headers and content negotiation, usually with JSON bodies described by OpenAPI. RPC frameworks such as gRPC (Protobuf over HTTP/2), Apache Thrift and Avro RPC instead present a remote call as if it were a local function call, generated from a service definition.

That illusion of a local call is the main problem with RPC. A local call either returns or throws, while a network request can also time out with no answer, leaving you unsure whether it ran. Retrying may run it twice unless the operation is [idempotent](#09_System_Design_Interview/10_Networking_and_Communication/concepts/idempotency). Latency is wildly variable, arguments must be encoded so pointers do not work, and the two sides may be written in different languages with different type systems. Modern frameworks are explicit about this: gRPC has deadlines, status codes, streaming and cancellation. In an interview, say how each call handles timeouts, retries and idempotency keys, and why you chose gRPC (internal, typed, efficient) or REST (public, cacheable, universal).

```python
import uuid
processed = {}
def charge(amount, idempotency_key):              # server side: de-duplicate retries by key
    if idempotency_key in processed:
        return processed[idempotency_key]
    processed[idempotency_key] = f"charged {amount}"
    return processed[idempotency_key]
key = str(uuid.uuid4())
print(charge(50, key), "|", charge(50, key), "|", len(processed))   # retry after a timeout
# Output:
# charged 50 | charged 50 | 1
```

REST uses HTTP's own semantics and RPC hides the network behind function calls, but every remote call needs timeouts, retries and idempotency because the network is not a function call.

![Services: REST and RPC](/content/14_Designing_Data_Intensive_Applications/05_Encoding_and_Evolution/diagrams/encoding-11-services-rest-and-rpc.png)

*Source: [`diagrams/encoding.drawio`](/content/14_Designing_Data_Intensive_Applications/05_Encoding_and_Evolution/diagrams/encoding.drawio), page 11.*

## Load balancers, service discovery and service meshes

Clients need to find a healthy instance of the service they call. Hardware or software load balancers (AWS ALB, HAProxy, Envoy, NGINX) spread requests over instances and remove unhealthy ones using health checks. DNS returns several addresses for a name, but caching makes changes propagate slowly. Service discovery systems such as Consul, etcd-backed registries, Kubernetes Services with CoreDNS, and Eureka track which instances are alive and where, so clients or proxies get an up-to-date list.

A service mesh (Istio, Linkerd, Envoy-based) runs a proxy next to every instance, either as a sidecar container or as a per-node component in newer ambient modes. All traffic passes through these proxies, which handle load balancing, retries, timeouts, mutual TLS, traffic splitting for canary deploys, and uniform metrics and tracing, without changing application code. The trade-offs are an extra network hop's latency, operational complexity and harder debugging. In interviews, mention client-side versus server-side load balancing: gRPC over HTTP/2 keeps long-lived connections, so a plain layer-4 load balancer pins all of a client's calls to one backend, and you need layer-7 or client-side balancing instead. See also [service discovery](#09_System_Design_Interview/12_Microservices_and_System_Decomposition/concepts/service-discovery).

```python
import itertools
healthy = {"10.0.0.4": True, "10.0.0.5": False, "10.0.0.6": True}    # from a registry + health checks
rr = itertools.cycle([ip for ip, ok in healthy.items() if ok])
print([next(rr) for _ in range(4)])
# Output:
# ['10.0.0.4', '10.0.0.6', '10.0.0.4', '10.0.0.6']
```

Load balancers, service discovery and service meshes route calls to healthy instances and add retries, TLS and telemetry, at the cost of latency and complexity.

![Load balancers, service discovery and service meshes](/content/14_Designing_Data_Intensive_Applications/05_Encoding_and_Evolution/diagrams/encoding-12-load-balancers-service-discovery-and-service.png)

*Source: [`diagrams/encoding.drawio`](/content/14_Designing_Data_Intensive_Applications/05_Encoding_and_Evolution/diagrams/encoding.drawio), page 12.*

## Evolving service APIs

For services, a reasonable assumption is that servers are updated before clients. Then you need backward compatibility on requests (a new server accepts old requests) and forward compatibility on responses (an old client tolerates new responses). The encoding's rules carry over: gRPC inherits protobuf's tag rules, and JSON APIs evolve by adding optional fields and never removing or renaming them while clients use them. Clients must ignore unknown fields.

Public APIs are harder because you do not control clients and cannot force upgrades. Breaking changes need a new version alongside the old one. Common approaches are a version in the URL (`/v2/orders`), a version header, or date-based versions per API key as Stripe does, with adapters translating between versions on the server. Deprecation needs a timeline, usage metrics to see who still calls the old version, and communication. Interviewers look for an evolution policy: additive changes without a version bump, breaking changes behind a new version, contract tests between consumer and provider (Pact), and automatic breaking-change detection on the schema.

```python
def handle_v1(req):   # old clients
    return {"id": req["id"], "amount": req["amount"]}
def handle_v2(req):   # new server logic adds currency; v1 requests default it
    return {"id": req["id"], "amount": req["amount"], "currency": req.get("currency", "USD")}
print(handle_v2({"id": 1, "amount": 500}), handle_v2({"id": 2, "amount": 9, "currency": "EUR"}))
# Output:
# {'id': 1, 'amount': 500, 'currency': 'USD'} {'id': 2, 'amount': 9, 'currency': 'EUR'}
```

Evolve service APIs additively, have clients ignore unknown fields, and introduce explicit versions with a deprecation plan only for breaking changes.

![Evolving service APIs](/content/14_Designing_Data_Intensive_Applications/05_Encoding_and_Evolution/diagrams/encoding-13-evolving-service-apis.png)

*Source: [`diagrams/encoding.drawio`](/content/14_Designing_Data_Intensive_Applications/05_Encoding_and_Evolution/diagrams/encoding.drawio), page 13.*

## Durable execution and workflows

Some business processes span many service calls: reserve inventory, charge a card, create a shipment, send an email. If the process crashes halfway, you need to resume without charging twice. Workflow engines provide durable execution. You write the workflow as ordinary code, and the engine persists every step's result in an event history. After a crash, the workflow is replayed from that history, and completed steps return their recorded results instead of running again. Temporal, Restate, AWS Step Functions, Azure Durable Functions and Apache Airflow (for batch DAGs) offer variants of this.

Workflow systems separate orchestration code from tasks, also called activities or functions, which are the units that touch the outside world. The orchestration code must be deterministic: no random numbers, no direct clock reads, no I/O outside activities, because replay must take the same path. Activities may run more than once after a failure, so they should be idempotent, for example by passing an idempotency key to the payment provider. Durable execution gives clear multi-step logic with retries and timeouts built in. The costs are a new critical piece of infrastructure, workflow versioning when code changes while long workflows are in flight, and extra latency per step. This is the orchestration alternative to a [saga](#09_System_Design_Interview/12_Microservices_and_System_Decomposition/concepts/saga-pattern) built from events.

```python
history = {}                                  # persisted by the engine
def activity(name, fn):
    if name in history: return history[name]  # replay: reuse the recorded result
    history[name] = fn(); return history[name]
calls = []
def workflow():
    activity("reserve", lambda: calls.append("reserve") or "r-1")
    activity("charge", lambda: calls.append("charge") or "ch-9")
workflow(); workflow()                        # second run = replay after a crash
print(calls, history)
# Output:
# ['reserve', 'charge'] {'reserve': 'r-1', 'charge': 'ch-9'}
```

Durable execution records each activity's result so a crashed workflow replays to where it stopped, which requires deterministic workflow code and idempotent activities.

![Durable execution and workflows](/content/14_Designing_Data_Intensive_Applications/05_Encoding_and_Evolution/diagrams/encoding-14-durable-execution-and-workflows.png)

*Source: [`diagrams/encoding.drawio`](/content/14_Designing_Data_Intensive_Applications/05_Encoding_and_Evolution/diagrams/encoding.drawio), page 14.*

## Event-driven architectures: brokers and actors

The third dataflow mode is asynchronous messaging. A process sends a message and does not wait for the result. Usually the message goes through a message broker: RabbitMQ, ActiveMQ or Amazon SQS (queues), or Kafka, Amazon Kinesis and Apache Pulsar (logs). The broker buffers messages if the consumer is slow or down, redelivers after crashes, decouples senders from the identity and number of receivers, and lets one message fan out to several consumers. The sender usually expects no reply, or receives one later on another channel. Messages need the same compatibility discipline as databases, because producers and consumers deploy independently. A consumer that republishes a message must preserve unknown fields.

Distributed actor frameworks such as Akka (now Apache Pekko for the open-source fork), Microsoft Orleans and Erlang/OTP take a different approach. They model a program as many actors, each with private state, communicating only by asynchronous messages, and the framework places actors across nodes transparently. Message delivery between nodes is not guaranteed, so actors must tolerate lost messages, and rolling upgrades need compatible message encodings. Interviewers usually expect broker trade-offs, queue versus log, which [topic 12](#14_Designing_Data_Intensive_Applications/12_Stream_Processing/concepts/log-based-message-brokers) covers. Mention actors only when the domain has many small stateful entities, such as game sessions or IoT devices.

```python
from collections import deque
broker = {"orders": deque()}
def publish(topic, msg): broker[topic].append(msg)            # sender does not wait for consumers
def consume(topic):
    return broker[topic].popleft() if broker[topic] else None
publish("orders", {"v": 2, "id": 7, "gift": True})             # v2 field 'gift'
msg = consume("orders")
print(msg["id"], msg.get("gift", False), consume("orders"))
# Output:
# 7 True None
```

Brokers decouple senders from receivers with buffering, redelivery and fan-out, and actor frameworks spread stateful message-driven entities across nodes, but both need compatible encodings.

![Event-driven architectures: brokers and actors](/content/14_Designing_Data_Intensive_Applications/05_Encoding_and_Evolution/diagrams/encoding-15-event-driven-architectures-brokers-and-actors.png)

*Source: [`diagrams/encoding.drawio`](/content/14_Designing_Data_Intensive_Applications/05_Encoding_and_Evolution/diagrams/encoding.drawio), page 15.*

## Summary: compatibility across dataflows

Encodings determine how cheaply a system can evolve. Language-specific formats are risky outside one process. JSON, XML and CSV are universal but vague about numbers, binary data and schemas. Protocol Buffers and Thrift use field tags, while Avro resolves a writer's schema against a reader's schema by name. Both give compact data and checkable compatibility when you follow their rules: add optional fields, never reuse tags, and give Avro fields defaults.

Data flows through databases (writer to future reader), services (REST and RPC, with timeouts, retries and versioned APIs), workflow engines (durable execution with replay), and brokers or actors (asynchronous messages). In every mode, old and new code coexist during rolling deploys, so you need backward compatibility (new reads old) and forward compatibility (old reads new). Unknown fields must be preserved, not dropped. In interviews, whenever you add a field or a service, say how the previous version copes with it.

```text
mode          writer → reader                 compatibility tool
database      past self → future self         defaults, preserve unknown fields, lazy migrations
REST / RPC    client ↔ server                 additive changes, API versions, deadlines, idempotency
workflow      engine history → replay         deterministic code, idempotent activities
messaging     producer → many consumers       schema registry, compat checks in CI
```

Pick an encoding with explicit evolution rules and make sure every dataflow tolerates old and new versions at the same time.

![Summary: compatibility across dataflows](/content/14_Designing_Data_Intensive_Applications/05_Encoding_and_Evolution/diagrams/encoding-16-summary-compatibility-across-dataflows.png)

*Source: [`diagrams/encoding.drawio`](/content/14_Designing_Data_Intensive_Applications/05_Encoding_and_Evolution/diagrams/encoding.drawio), page 16.*
