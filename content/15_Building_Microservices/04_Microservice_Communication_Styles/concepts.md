# Microservice Communication Styles

## From in-process to inter-process: performance

A method call inside one process costs nanoseconds and passes a pointer. A call to another service costs a serialization step, a trip through the network stack, possibly TLS, a proxy or two, and deserialization on the other side. A round trip within one data center is typically around half a millisecond; across regions it is tens of milliseconds. That is roughly a million times slower than a local call, so designs that were fine inside a monolith become slow when split naively.

Two habits follow. First, design coarse-grained interfaces: one call that returns everything a use case needs, not ten calls that each return one field. Second, watch payload size. Objects that were passed by reference now have to be copied; returning a list of 1,000 full records "because it was free before" costs bandwidth and CPU on both sides. Interviewers often ask why a split made a system slower. A good answer names chatty calls, large payloads and serialization cost, and proposes batching, pagination, or moving the data closer to its user.

```python
import json

records = [{"id": i, "name": f"product-{i}", "description": "x" * 200, "price_cents": 999} for i in range(1000)]
full = json.dumps(records).encode()
slim = json.dumps([{"id": r["id"], "price_cents": r["price_cents"]} for r in records]).encode()
print(f"full: {len(full) / 1024:.0f} KiB, slim: {len(slim) / 1024:.0f} KiB")
# Output:
# full: 268 KiB, slim: 32 KiB
```

Inter-process calls are about a million times slower than local calls, so interfaces must be coarse-grained and payloads deliberate.

![From in-process to inter-process: performance](/content/15_Building_Microservices/04_Microservice_Communication_Styles/diagrams/communication-styles-1-from-in-process-to-inter-process-performance.png)

*Source: [`diagrams/communication-styles.drawio`](/content/15_Building_Microservices/04_Microservice_Communication_Styles/diagrams/communication-styles.drawio), page 1.*

## From in-process to inter-process: changing interfaces

Inside one codebase, changing a method signature is a refactoring: the compiler or IDE finds every caller and you fix them in one commit. Between services, the callers live in other repositories, owned by other teams, deployed on other schedules. A changed interface either breaks them or forces a coordinated release, which is exactly what microservices try to avoid.

So interface changes across services must be planned. Prefer additive changes: new optional fields, new endpoints, new event types. When a break is unavoidable, run old and new versions side by side and give consumers time to move. Write consumers as tolerant readers that ignore fields they do not know about. These techniques are covered in topic 5. In interviews, the key insight is that an interface between services is a published contract with unknown callers, not an internal detail, and that versioning strategy is part of the service design from day one.

```python
def consumer_v1(event):
    return event.get("customer_id"), event.get("total_cents")      # ignores unknown fields

old = {"customer_id": 7, "total_cents": 1200}
added = {"customer_id": 7, "total_cents": 1200, "currency": "EUR"}  # additive: safe
renamed = {"customerId": 7, "total_cents": 1200}                    # rename: breaks silently
print(consumer_v1(old), consumer_v1(added), consumer_v1(renamed))
# Output:
# (7, 1200) (7, 1200) (None, 1200)
```

Changing a service interface affects callers you cannot refactor, so changes must be additive or run side by side with the old version.

![From in-process to inter-process: changing interfaces](/content/15_Building_Microservices/04_Microservice_Communication_Styles/diagrams/communication-styles-2-from-in-process-to-inter-process-changing.png)

*Source: [`diagrams/communication-styles.drawio`](/content/15_Building_Microservices/04_Microservice_Communication_Styles/diagrams/communication-styles.drawio), page 2.*

## From in-process to inter-process: error handling

Inside a process, a call either returns or throws. Across the network there are more ways to fail: the request may never arrive, the server may crash halfway, the response may be lost, the server may be very slow, or it may answer with garbage. Crucially, the caller often cannot tell which happened. A time-out does not tell you whether the order was created.

Good inter-service error handling starts with clear signals. HTTP status codes separate client errors (4xx: the request is wrong, retrying will not help) from server errors (5xx: maybe transient, maybe worth a retry). gRPC has its own codes, such as `INVALID_ARGUMENT`, `UNAVAILABLE` and `DEADLINE_EXCEEDED`. Give errors enough detail to act on, for example RFC 9457 problem details in JSON. Then make retries safe with idempotency keys, and bound waiting with time-outs. Interviewers like to ask "the call timed out; was the payment taken?" The answer: you do not know, so the operation must be idempotent and queryable.

```python
def should_retry(status):
    if status in (408, 429) or 500 <= status <= 599:
        return True          # time-out, throttled or server-side: maybe transient
    return False             # 4xx: the request itself is wrong

for code in (200, 400, 404, 409, 429, 500, 503):
    print(code, "retry" if should_retry(code) else "no retry")
# Output:
# 200 no retry
# 400 no retry
# 404 no retry
# 409 no retry
# 429 retry
# 500 retry
# 503 retry
```

Network calls fail in ways a caller cannot fully observe, so errors must be classified clearly and operations made safe to retry.

![From in-process to inter-process: error handling](/content/15_Building_Microservices/04_Microservice_Communication_Styles/diagrams/communication-styles-3-from-in-process-to-inter-process-error-handling.png)

*Source: [`diagrams/communication-styles.drawio`](/content/15_Building_Microservices/04_Microservice_Communication_Styles/diagrams/communication-styles.drawio), page 3.*

## Technology for inter-process communication

There are many ways for services to talk: REST over HTTP, gRPC with Protocol Buffers, GraphQL, message brokers such as RabbitMQ, Kafka, Amazon SQS or Google Pub/Sub, WebSockets, server-sent events, and file drops in object storage. Teams often start by picking a technology because it is fashionable or familiar, and then bend their design to fit it.

Pick the communication style first, then the technology. Ask: does the caller need an answer before it can continue? Is this a command to one service or a fact many services may care about? Must the data arrive within milliseconds, or is an hour fine? Once you know the style (for example asynchronous events, or synchronous request-response), choosing between candidate technologies is easier and less risky. Most organizations end up with two or three: HTTP or gRPC for request-response, and a broker for events. In an interview, explain the style you need and why before naming a product, and avoid introducing a new technology for a single use.

```text
style needed                         typical technology
-----------------------------------  ------------------------------------------
sync request-response, public API    REST/HTTP + JSON, OpenAPI
sync request-response, internal      gRPC (HTTP/2, Protocol Buffers, deadlines)
async commands to one consumer       RabbitMQ, Amazon SQS
async events to many consumers       Kafka, Google Pub/Sub, Amazon SNS + SQS
large data handed over in batches    files in S3/GCS with a manifest
```

Choose the communication style that fits the interaction first, and only then the technology that implements it well.

![Technology for inter-process communication](/content/15_Building_Microservices/04_Microservice_Communication_Styles/diagrams/communication-styles-4-technology-for-inter-process-communication.png)

*Source: [`diagrams/communication-styles.drawio`](/content/15_Building_Microservices/04_Microservice_Communication_Styles/diagrams/communication-styles.drawio), page 4.*

## Styles of communication and mixing them

A useful taxonomy separates two axes. Synchronous blocking: the caller sends a request and waits for the response. Asynchronous nonblocking: the caller does not wait; it continues and handles the outcome later, or never. Within those, there are three common patterns. Request-response: the caller asks a specific service to do something and expects a reply, synchronously or asynchronously. Event-driven: a service announces that something happened, and any interested services react; the emitter does not know who listens. Common data: services communicate through a shared data source such as a file store or data lake.

Real systems mix them. A checkout might call pricing synchronously because it needs the price now, send a command to fulfilment asynchronously, and publish an `OrderPlaced` event that analytics and loyalty consume. The design question for each interaction is which style fits, not which style the whole system uses. In interviews, name the style for each arrow you draw, and justify the synchronous ones, because each synchronous call adds latency and temporal coupling.

```text
communication styles
├── synchronous blocking
│   └── request-response (HTTP, gRPC)
└── asynchronous nonblocking
    ├── request-response (command + reply queue)
    ├── event-driven (publish facts, many subscribers)
    └── common data (shared files, data lake)
```

Services communicate synchronously or asynchronously, through request-response, events or common data, and one system usually mixes all of them.

![Styles of communication and mixing them](/content/15_Building_Microservices/04_Microservice_Communication_Styles/diagrams/communication-styles-5-styles-of-communication-and-mixing-them.png)

*Source: [`diagrams/communication-styles.drawio`](/content/15_Building_Microservices/04_Microservice_Communication_Styles/diagrams/communication-styles.drawio), page 5.*

## Synchronous blocking: how it works and advantages

In synchronous blocking communication, the caller sends a request and waits for the reply before continuing. An HTTP call with `requests.get` or a gRPC unary call are typical. The calling thread is held while it waits, or, in async frameworks, the request handler is suspended until the reply arrives.

The main advantage is familiarity. It looks like a function call, it is easy to reason about, and error handling is direct: you get a status code or an exception at the point of the call. Debugging is simple because cause and effect are adjacent in time and in the logs. Tooling is mature: OpenAPI for HTTP, protobuf code generation for gRPC, and load balancers, proxies and tracing all understand it. For many interactions, especially where a user is waiting for an answer, synchronous calls are the simplest correct choice. In interviews, do not apologize for using them; justify them by the need for an immediate answer, and pair them with time-outs.

```python
import http.server, json, threading, urllib.request

class Pricing(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        body = json.dumps({"sku": self.path.rsplit("/", 1)[-1], "cents": 1299}).encode()
        self.send_response(200); self.send_header("Content-Type", "application/json")
        self.end_headers(); self.wfile.write(body)
    def log_message(self, *args): pass

server = http.server.HTTPServer(("127.0.0.1", 0), Pricing)
threading.Thread(target=server.serve_forever, daemon=True).start()
url = f"http://127.0.0.1:{server.server_port}/prices/A1"
with urllib.request.urlopen(url, timeout=2) as resp:            # caller blocks here
    print(resp.status, json.loads(resp.read()))
server.shutdown()
# Output:
# 200 {'sku': 'A1', 'cents': 1299}
```

Synchronous blocking calls are simple, familiar and easy to debug, which makes them the default when the caller needs an answer now.

![Synchronous blocking: how it works and advantages](/content/15_Building_Microservices/04_Microservice_Communication_Styles/diagrams/communication-styles-6-synchronous-blocking-how-it-works-and-advantages.png)

*Source: [`diagrams/communication-styles.drawio`](/content/15_Building_Microservices/04_Microservice_Communication_Styles/diagrams/communication-styles.drawio), page 6.*

## Synchronous blocking: disadvantages and where to use it

The caller and the callee must both be available at the same moment (temporal coupling), and the caller's latency includes the callee's. Chains make it worse: if A calls B, B calls C and C calls D, the request fails if any of them fails and is as slow as their sum. A slow downstream also holds the caller's threads or connections; without time-outs, one degraded service can exhaust the pools of every service above it and cause a cascading failure.

Use synchronous calls when the caller genuinely needs the answer to continue (fetching a price to show a user, validating a token), and keep chains short, ideally one hop from the service that serves the user. Set a time-out on every call, propagate deadlines down the chain (gRPC does this natively), and have a fallback when the answer is optional. If a chain of three or more synchronous calls appears, ask whether some of it can become asynchronous or whether the data can be cached closer to the caller. Interviewers will probe the failure mode, so describe what happens when the third hop is slow.

```python
hops = {"gateway": 5, "orders": 20, "inventory": 15, "warehouse": 900}    # ms; warehouse degraded
up = {"gateway": True, "orders": True, "inventory": True, "warehouse": True}
print("latency:", sum(hops.values()), "ms")
up["warehouse"] = False
print("request succeeds:", all(up.values()))
# Output:
# latency: 940 ms
# request succeeds: False
```

Synchronous calls couple availability and latency along the chain, so keep chains short, set time-outs and use them only when an answer is needed now.

![Synchronous blocking: disadvantages and where to use it](/content/15_Building_Microservices/04_Microservice_Communication_Styles/diagrams/communication-styles-7-synchronous-blocking-disadvantages-and-where-to.png)

*Source: [`diagrams/communication-styles.drawio`](/content/15_Building_Microservices/04_Microservice_Communication_Styles/diagrams/communication-styles.drawio), page 7.*

## Asynchronous nonblocking: how it works and advantages

With asynchronous nonblocking communication, the caller sends a message and carries on without waiting. The message usually goes through a broker (RabbitMQ, Amazon SQS, Kafka), which stores it until a consumer processes it. The caller may get a reply later through another message, or it may never need one.

The advantages are temporal decoupling and better resource use. The consumer does not have to be up when the message is sent; if it is down for ten minutes, messages queue and are processed when it returns. The producer is not slowed by the consumer's processing time, so a user-facing request can return in 50 ms while a five-second PDF generation happens in the background. Brokers also smooth load: a burst of 10,000 messages is absorbed by the queue and worked through at a steady rate. Long-running work, such as video transcoding or nightly reconciliation, fits naturally. In interviews, use async when the caller does not need the result immediately, and mention the queue as a buffer against spikes.

```python
import asyncio, time

async def call(service, seconds):
    await asyncio.sleep(seconds)                 # stands in for a slow downstream
    return service

async def main():
    start = time.perf_counter()
    done = await asyncio.gather(call("tax", 0.2), call("stock", 0.2), call("fraud", 0.2))
    print(done, f"{time.perf_counter() - start:.1f} s, not 0.6 s")

asyncio.run(main())
# Output:
# ['tax', 'stock', 'fraud'] 0.2 s, not 0.6 s
```

Asynchronous communication frees the caller from waiting and lets producers and consumers run at different times and speeds.

![Asynchronous nonblocking: how it works and advantages](/content/15_Building_Microservices/04_Microservice_Communication_Styles/diagrams/communication-styles-8-asynchronous-nonblocking-how-it-works-and.png)

*Source: [`diagrams/communication-styles.drawio`](/content/15_Building_Microservices/04_Microservice_Communication_Styles/diagrams/communication-styles.drawio), page 8.*

## Asynchronous nonblocking: disadvantages and where to use it

Asynchronous designs are harder to reason about. The outcome of an operation arrives later, possibly much later, so the user interface must show pending states. Messages can be delivered more than once (most brokers guarantee at-least-once delivery), so consumers must be idempotent. Ordering is only guaranteed in limited scopes, such as a single Kafka partition or an SQS FIFO message group. Debugging needs correlation IDs and tracing across the broker, and a failed message needs somewhere to go: a dead-letter queue and someone who looks at it.

Use async communication for long-running work, for work the user does not need to wait for (emails, thumbnails, search indexing), for spreading load over time, and for notifying many services about a change. Stay synchronous when the user needs an immediate, definite answer and the operation is quick. In interviews, show that you know the extra machinery async requires: idempotent consumers, retry policies, dead-letter queues, monitoring of queue depth and consumer lag, and a story for what the user sees while work is pending.

```python
processed, balance = set(), 0
deliveries = [("msg-1", 50), ("msg-2", 20), ("msg-1", 50)]     # broker redelivers msg-1
for msg_id, amount in deliveries:
    if msg_id in processed:
        continue                                               # idempotent consumer
    processed.add(msg_id)
    balance += amount
print(balance)
# Output:
# 70
```

Asynchronous messaging brings redelivery, ordering limits and delayed outcomes, so use it where waiting is unnecessary and build idempotent consumers.

![Asynchronous nonblocking: disadvantages and where to use it](/content/15_Building_Microservices/04_Microservice_Communication_Styles/diagrams/communication-styles-9-asynchronous-nonblocking-disadvantages-and.png)

*Source: [`diagrams/communication-styles.drawio`](/content/15_Building_Microservices/04_Microservice_Communication_Styles/diagrams/communication-styles.drawio), page 9.*

## Communication through common data: implementation

Services can also communicate through shared data: one service writes data to a known location, and others read it. Typical forms are files dropped into an object store such as Amazon S3 or Google Cloud Storage, a shared network file system, a data lake where producers write Parquet files and many consumers read them, or a data warehouse that one team loads and others query. It is how many batch integrations work, especially with external partners and legacy systems that can produce files but not call APIs.

To make it reliable, the producer should write atomically (write to a temporary name, then rename, or write a manifest file last), so readers never see half-written data. Consumers usually poll for new files or receive a notification, such as an S3 event to SQS. The format of the files is the contract and needs the same care as an API: a schema, versioning and documentation. This is different from the shared-database anti-pattern because the data is published deliberately in a stable format, and the producer's internal storage remains private.

```python
import json, os, tempfile

drop = tempfile.mkdtemp()
def publish(batch, name):                                   # producer: write, then rename
    tmp = os.path.join(drop, f".{name}.tmp")
    with open(tmp, "w") as f:
        json.dump(batch, f)
    os.rename(tmp, os.path.join(drop, name))                # readers never see partial files

publish([{"sku": "A1", "qty": 4}], "stock-2026-12-03.json")
ready = [n for n in os.listdir(drop) if not n.startswith(".")]
print(ready, json.load(open(os.path.join(drop, ready[0]))))
# Output:
# ['stock-2026-12-03.json'] [{'sku': 'A1', 'qty': 4}]
```

Common-data communication publishes files or tables to a shared location in a stable format, written atomically so readers never see partial data.

![Communication through common data: implementation](/content/15_Building_Microservices/04_Microservice_Communication_Styles/diagrams/communication-styles-10-communication-through-common-data-implementation.png)

*Source: [`diagrams/communication-styles.drawio`](/content/15_Building_Microservices/04_Microservice_Communication_Styles/diagrams/communication-styles.drawio), page 10.*

## Communication through common data: trade-offs and where to use it

Its advantages are simplicity and reach. Almost any technology can read and write files, so it works with legacy systems, partners and analytics tools. It handles large volumes well; moving 50 GB as files is far more efficient than 50 million API calls. Producers and consumers are fully decoupled in time.

The disadvantages are latency and weak signalling. Consumers find out about new data by polling or by a separate notification, so freshness is measured in minutes or hours. There is no built-in acknowledgment that a consumer processed the data, so failures can go unnoticed. And if the "common data" is a mutable database that several services write to, you are back to common coupling with no owner. Use it for batch integration, large data sets, partner feeds and analytics pipelines, where minutes of delay are acceptable. Avoid it for interactive flows. In interviews, say who owns the published format, how consumers learn about new data, and how you detect a consumer that silently stopped reading.

```text
aspect                 common data (files)       API / messages
---------------------  ------------------------  ------------------------
volume                 very high, cheap          moderate
latency                minutes to hours          milliseconds to seconds
works with legacy      yes, almost anything      needs a client
delivery confirmation  none built in             status codes / acks
best for               batch, partners, data     interactive flows
```

Common data is excellent for large, batch-oriented and partner integrations, but its latency and lack of acknowledgments rule it out for interactive work.

![Communication through common data: trade-offs and where to use it](/content/15_Building_Microservices/04_Microservice_Communication_Styles/diagrams/communication-styles-11-communication-through-common-data-trade-offs.png)

*Source: [`diagrams/communication-styles.drawio`](/content/15_Building_Microservices/04_Microservice_Communication_Styles/diagrams/communication-styles.drawio), page 11.*

## Request-response: synchronous versus asynchronous

In request-response, a service asks a specific other service to do something or return something, and expects a response. The synchronous form is an HTTP or gRPC call. The asynchronous form uses messages: the requester sends a request to the callee's queue and includes a reply-to address and a correlation ID; the callee processes it and sends the response to the reply queue; the requester matches the response to its original request by the correlation ID. RabbitMQ and other AMQP brokers have `reply_to` and `correlation_id` message properties for exactly this.

The asynchronous form survives callee downtime, since the request waits in the queue, and lets the requester handle responses whenever they arrive, even after a restart, if it persists its pending requests. The cost is complexity: correlation, time-outs for responses that never come, and state the requester must keep. In interviews, mention that request-response can be asynchronous; many candidates assume only events are async. Explain correlation IDs and what the requester does if no response arrives within, say, 30 seconds.

```python
import queue, uuid

requests_q, replies_q, pending = queue.Queue(), queue.Queue(), {}
cid = str(uuid.uuid4())
pending[cid] = "reserve 2 x SKU A1"
requests_q.put({"correlation_id": cid, "reply_to": "replies", "sku": "A1", "qty": 2})

req = requests_q.get()                                            # inventory service
replies_q.put({"correlation_id": req["correlation_id"], "ok": True})

reply = replies_q.get()                                           # back in the requester
print(pending.pop(reply["correlation_id"]), "->", "reserved" if reply["ok"] else "failed")
# Output:
# reserve 2 x SKU A1 -> reserved
```

Request-response can be synchronous over HTTP or gRPC, or asynchronous over queues with a reply-to address and a correlation ID.

![Request-response: synchronous versus asynchronous](/content/15_Building_Microservices/04_Microservice_Communication_Styles/diagrams/communication-styles-12-request-response-synchronous-versus-asynchronous.png)

*Source: [`diagrams/communication-styles.drawio`](/content/15_Building_Microservices/04_Microservice_Communication_Styles/diagrams/communication-styles.drawio), page 12.*

## Request-response: where to use it

Request-response fits when the caller needs a specific service to do a specific thing and needs to know the result: reserve stock, authorize a payment, fetch a price, validate an address. The caller knows who it is talking to and what it wants, so the interaction reads like a command or a query. The caller must also handle failure: if the reservation fails, checkout must stop or try another warehouse.

Choose the synchronous form when the work is fast and the caller cannot continue without the result, typically within a user request. Choose the asynchronous form when the work is slow, when the callee may be unavailable, or when the caller can continue and pick up the result later. A useful rule for interviews: commands and queries go to a named recipient (request-response); facts about what already happened go to whoever cares (events). Mixing those up leads to designs where a publisher secretly depends on a particular consumer, or where a caller waits on work it did not need to wait for.

```text
interaction                          style
-----------------------------------  ------------------------------------------
"what is the price of A1?"           sync request-response (query, fast)
"authorize 49.99 on this card"       sync request-response (caller must know)
"transcode this 2 GB video"          async request-response (slow, reply later)
"an order was placed"                event (fact, unknown listeners)
```

Use request-response for commands and queries aimed at one known service whose result the caller needs, synchronously if fast and asynchronously if slow.

![Request-response: where to use it](/content/15_Building_Microservices/04_Microservice_Communication_Styles/diagrams/communication-styles-13-request-response-where-to-use-it.png)

*Source: [`diagrams/communication-styles.drawio`](/content/15_Building_Microservices/04_Microservice_Communication_Styles/diagrams/communication-styles.drawio), page 13.*

## Event-driven communication: implementation

In event-driven communication, a service publishes an event, a statement that something happened ("OrderPlaced", "SubscriptionCanceled"), and does not know or care who receives it. Interested services subscribe and react. Responsibility inverts compared with request-response: the emitter does not tell anyone what to do; consumers decide what an event means to them.

Implementations use a broker. In Kafka, events go to a topic, often partitioned by an entity key so that events for one order stay in order, and each consuming service uses its own consumer group to read the full stream at its own pace, with retained history it can replay. In RabbitMQ, a fanout or topic exchange copies each event into each subscriber's queue. Cloud equivalents include Amazon SNS with SQS, EventBridge, and Google Pub/Sub. Events should be named in the past tense, have a schema, an ID for deduplication, a timestamp and the entity key. Interviewers often ask how a new consumer gets historical data; with Kafka retention or compaction it replays the topic, while with a queue-based broker it needs a separate backfill.

```python
subscribers = {}
def subscribe(event_type, handler): subscribers.setdefault(event_type, []).append(handler)
def publish(event):
    for handler in subscribers.get(event["type"], []):
        handler(event)

subscribe("OrderPlaced", lambda e: print("loyalty: +", e["total_cents"] // 100, "points"))
subscribe("OrderPlaced", lambda e: print("email: confirmation for", e["order_id"]))
publish({"type": "OrderPlaced", "event_id": "e-1", "order_id": "o-9", "total_cents": 4200})
# Output:
# loyalty: + 42 points
# email: confirmation for o-9
```

Event-driven services publish facts to a broker without knowing who listens, and each subscriber decides how to react.

![Event-driven communication: implementation](/content/15_Building_Microservices/04_Microservice_Communication_Styles/diagrams/communication-styles-14-event-driven-communication-implementation.png)

*Source: [`diagrams/communication-styles.drawio`](/content/15_Building_Microservices/04_Microservice_Communication_Styles/diagrams/communication-styles.drawio), page 14.*

## What's in an event

An event can carry just an ID ("order o-9 changed") or the full details (every field of the order). Thin events, sometimes called event notifications, are small and leak little data, but every consumer that needs details must call back to the publisher, which adds load and recreates synchronous coupling. Worse, by the time the consumer calls back the data may have changed again, so it sees a later state than the event described.

Fully detailed events, sometimes called event-carried state transfer, let consumers act without calling back and keep a local copy of the data they need. They make the event schema a larger contract to maintain, may expose data that some consumers should not see (personal data, prices), and are bigger on the wire. A common middle ground is to include what most consumers need plus the ID, and keep sensitive fields out. Kafka's default maximum message size is about 1 MB, so very large payloads go to object storage with a reference in the event. In interviews, state what you would include and why, and mention schema evolution and data protection.

```python
import json

thin = {"type": "CustomerUpdated", "customer_id": "c-17", "version": 8}
fat = {"type": "CustomerUpdated", "customer_id": "c-17", "version": 8, "name": "Kite GmbH",
       "country": "DE", "vat_id": "DE123", "billing_email": "ap@example.com", "tier": "gold"}
print(len(json.dumps(thin)), "bytes vs", len(json.dumps(fat)), "bytes")
consumers_needing_details = 5
print("extra calls per thin event:", consumers_needing_details)    # each consumer calls back
# Output:
# 64 bytes vs 172 bytes
# extra calls per thin event: 5
```

Thin events are small but force callbacks, while detailed events let consumers act alone at the cost of a larger contract and more data exposure.

![What's in an event](/content/15_Building_Microservices/04_Microservice_Communication_Styles/diagrams/communication-styles-15-what-s-in-an-event.png)

*Source: [`diagrams/communication-styles.drawio`](/content/15_Building_Microservices/04_Microservice_Communication_Styles/diagrams/communication-styles.drawio), page 15.*

## Event-driven communication: where to use it

Events fit when something happened that several parts of the system may care about, now or in the future. Adding a new consumer requires no change to the publisher: a fraud-scoring service can start listening to `OrderPlaced` without the orders team doing anything. That makes events a strong tool for loose coupling and for keeping read-only copies of data in other services.

They fit poorly when the publisher needs to know the outcome. If orders must know that payment succeeded before confirming, a "PaymentRequested" event that the publisher then waits on is really a request in disguise; model it as a command or use a workflow engine. Event-driven systems can also become hard to follow: when ten services react to each other's events, nobody can see the whole business process in one place. Mitigate that with distributed tracing, an event catalog (AsyncAPI documents or a schema registry), and clear ownership of each event type. In interviews, use events for facts with many or unknown listeners and say how you keep the overall flow visible.

```python
subscribers = {"OrderPlaced": ["email", "loyalty"]}
subscribers["OrderPlaced"].append("fraud-scoring")     # new consumer; publisher unchanged
publisher_changes = 0
print(subscribers["OrderPlaced"], "publisher changes:", publisher_changes)
# Output:
# ['email', 'loyalty', 'fraud-scoring'] publisher changes: 0
```

Use events for facts that many or future services may care about, and switch to commands or workflows when the publisher needs the outcome.

![Event-driven communication: where to use it](/content/15_Building_Microservices/04_Microservice_Communication_Styles/diagrams/communication-styles-16-event-driven-communication-where-to-use-it.png)

*Source: [`diagrams/communication-styles.drawio`](/content/15_Building_Microservices/04_Microservice_Communication_Styles/diagrams/communication-styles.drawio), page 16.*

## Proceed with caution

Asynchronous and event-driven designs are powerful, but they bring operational complexity that teams often underestimate. Messages that crash the consumer every time (poison messages) will be redelivered forever unless you cap retries and move them to a dead-letter queue. Queues can grow silently when a consumer falls behind, so alert on queue depth and consumer lag. Correlation IDs must flow through every message so that a single business transaction can be traced across services and brokers.

Start simple and add machinery as needed: one broker technology, a standard message envelope (ID, type, time, correlation ID, schema version), a retry policy with back-off, a dead-letter queue with an owner, and dashboards for lag. To summarize this topic: moving from in-process to inter-process changes performance, interface evolution and error handling; choose a style per interaction among synchronous and asynchronous request-response, events and common data; and invest in tooling for the async parts. In interviews, mention failure handling for every asynchronous arrow you draw.

```python
MAX_ATTEMPTS = 3
dead_letter, attempts = [], {}
def handle(msg):
    if msg["body"] == "not-json":
        raise ValueError("cannot parse")

for msg in [{"id": "m1", "body": "{}"}, {"id": "m2", "body": "not-json"}]:
    while True:
        try:
            handle(msg); break
        except ValueError:
            attempts[msg["id"]] = attempts.get(msg["id"], 0) + 1
            if attempts[msg["id"]] >= MAX_ATTEMPTS:
                dead_letter.append(msg["id"]); break
print("dead-lettered:", dead_letter, "after", attempts["m2"], "attempts")
# Output:
# dead-lettered: ['m2'] after 3 attempts
```

Asynchronous communication needs retry limits, dead-letter queues, lag monitoring and correlation IDs, so adopt it deliberately and add the tooling with it.

![Proceed with caution](/content/15_Building_Microservices/04_Microservice_Communication_Styles/diagrams/communication-styles-17-proceed-with-caution.png)

*Source: [`diagrams/communication-styles.drawio`](/content/15_Building_Microservices/04_Microservice_Communication_Styles/diagrams/communication-styles.drawio), page 17.*
