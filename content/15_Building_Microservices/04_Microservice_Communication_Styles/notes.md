# Microservice Communication Styles

What changes when calls cross process boundaries, and how to choose between synchronous and asynchronous communication, request-response, events and common data.

## Key points

- **Performance** — network calls are about a million times slower than local calls; coarse-grained interfaces, small payloads.
- **Changing interfaces** — callers are in other repos; changes must be additive or run side by side.
- **Error handling** — many failure modes, often unobservable; classify errors, use idempotency keys and time-outs.
- **Technology** — pick the style first, then the technology; keep the number of technologies small.
- **Styles** — synchronous blocking or asynchronous nonblocking; request-response, events or common data; mix per interaction.
- **Synchronous blocking** — simple and familiar; temporal coupling and cascading latency; short chains with time-outs.
- **Asynchronous nonblocking** — decouples in time and absorbs load; redelivery, ordering limits, idempotent consumers.
- **Common data** — files or data lakes; great for volume and legacy; slow and without acknowledgments.
- **Request-response** — commands and queries to a known service; async with reply-to and correlation IDs.
- **Events** — facts published without knowing listeners; thin versus fully detailed events.
- **Caution** — retry limits, dead-letter queues, lag monitoring and correlation IDs for every async flow.

## Example

Match async replies to requests with a correlation ID:

```python
import uuid

pending = {}
cid = str(uuid.uuid4())
pending[cid] = "transcode video v-31"
reply = {"correlation_id": cid, "status": "done"}
print(pending.pop(reply["correlation_id"]), "->", reply["status"], "| still pending:", len(pending))
# Output:
# transcode video v-31 -> done | still pending: 0
```

The requester keeps pending requests by ID and matches each reply when it arrives, even much later.

## Prerequisites

- [Topic 2](#15_Building_Microservices/02_How_to_Model_Microservices): coupling types, especially temporal coupling.
- Helpful: [point-to-point or pub-sub](#09_System_Design_Interview/11_Message_Queues_and_Async_Processing/concepts/point-to-point-or-pub-sub), [message delivery guarantees](#09_System_Design_Interview/11_Message_Queues_and_Async_Processing/concepts/message-delivery-guarantees) and [dead-letter queue](#09_System_Design_Interview/11_Message_Queues_and_Async_Processing/concepts/dead-letter-queue) in the system-design course.
