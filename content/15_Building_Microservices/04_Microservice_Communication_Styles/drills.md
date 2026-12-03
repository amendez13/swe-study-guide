# Microservice Communication Styles — Drills

Answer each drill before reading its answer.

## Choose the style per arrow

For each interaction, choose synchronous request-response, asynchronous request-response, event, or common data: (a) the checkout page needs the shipping cost for an address; (b) a nightly 30 GB product feed goes to a price-comparison partner; (c) a customer changed their email and three services keep a copy; (d) a 40-minute video must be transcoded and the uploader told when it is done.

**Answer**

(a) Synchronous request-response: a fast query whose answer the user is waiting for. (b) Common data: a file drop in object storage with a documented format. (c) Event: `CustomerEmailChanged`, consumed by whoever keeps a copy. (d) Asynchronous request-response: a command to the transcoder with a correlation ID and a reply (or a completion event) when done. See [styles of communication and mixing them](#15_Building_Microservices/04_Microservice_Communication_Styles/concepts/styles-of-communication-and-mixing-them).

## Predict the chain

The product page calls `catalog`, which calls `pricing`, which calls `tax`, all synchronously with no time-outs. `tax` starts taking 30 seconds per request because its database is overloaded. What happens to the product page and to `catalog`, and what two changes would contain it?

**Answer**

Requests pile up: threads or connections in `pricing` and then `catalog` are held waiting for `tax`, pools are exhausted, and the product page fails or hangs even for products that would not need tax. That is a cascading failure. Set time-outs on every call (and propagate a deadline), and add a fallback or circuit breaker so `pricing` can return a cached tax rate or fail fast. Shorter chains, for example by caching tax rates in `pricing`, also help. See [synchronous blocking: disadvantages and where to use it](#15_Building_Microservices/04_Microservice_Communication_Styles/concepts/synchronous-blocking-disadvantages-and-where-to-use-it).

## Fix the double charge

A consumer of `PaymentCaptured` events credits loyalty points. After a broker failover, some customers got points twice. Fix the consumer.

```python
seen, points = set(), {}
def on_payment_captured(event):
    if event["event_id"] in seen:
        return
    seen.add(event["event_id"])
    points[event["customer"]] = points.get(event["customer"], 0) + event["cents"] // 100

for e in [{"event_id": "p1", "customer": "c1", "cents": 5000}] * 2:
    on_payment_captured(e)
print(points)
# Output:
# {'c1': 50}
```

**Answer**

Brokers deliver at least once, so a failover can redeliver events. Make the consumer idempotent by recording processed event IDs (in production, in the same database transaction as the points update, or with a unique constraint on the event ID). The snippet shows the in-memory version. See [asynchronous nonblocking: disadvantages and where to use it](#15_Building_Microservices/04_Microservice_Communication_Styles/concepts/asynchronous-nonblocking-disadvantages-and-where-to-use-it).

## Thin or fat?

An `EmployeeUpdated` event goes to payroll, the directory and the badge system. The employee record includes salary and home address. Which fields would you put in the event, and why?

**Answer**

Include the employee ID, a version and the non-sensitive fields most consumers need (name, department, status), and leave out salary and home address. Payroll, which needs salary, calls the HR service's authorized API or receives a separate restricted event. A fully detailed event would spread sensitive data to every subscriber, including future ones you have not reviewed. See [what's in an event](#15_Building_Microservices/04_Microservice_Communication_Styles/concepts/what-s-in-an-event).

## Spot the disguised request

The orders service publishes `PaymentRequested` and then blocks the user's request, polling its database until a `PaymentCompleted` event arrives or 10 seconds pass. What is wrong with this design?

**Answer**

It is request-response pretending to be event-driven. The publisher depends on one specific consumer (payments) and waits for the outcome, so it has the coupling of a synchronous call plus the complexity of messaging. Either call payments synchronously with a time-out (if the user must wait), or make the flow truly asynchronous: accept the order as "pending payment", return immediately, and update the order when `PaymentCompleted` arrives. See [event-driven communication: where to use it](#15_Building_Microservices/04_Microservice_Communication_Styles/concepts/event-driven-communication-where-to-use-it).

## Handle the poison message

One malformed message makes the invoice consumer throw on every delivery. The queue has 20,000 messages behind it and nothing is moving. What configuration was missing?

**Answer**

A maximum delivery count with a dead-letter queue. After a few failed attempts (for example 3 to 5, with back-off), the broker or consumer should move the message to a DLQ so the rest of the queue keeps flowing. Amazon SQS does this with a redrive policy (`maxReceiveCount`); RabbitMQ with a dead-letter exchange and, on quorum queues, a delivery limit. Add an alert on DLQ depth and on queue age so someone investigates. See [proceed with caution](#15_Building_Microservices/04_Microservice_Communication_Styles/concepts/proceed-with-caution).

## Classify the errors

A client calls `POST /payments` and gets, in turn: 422 (invalid card number), 503, a connection reset with no response, and 409 (idempotency key reused with a different body). Which should it retry, and what makes the retries safe?

**Answer**

Retry the 503 and the connection reset (with back-off), but not 422 or 409, which say the request itself is wrong. The connection reset is the dangerous one: the payment may or may not have happened. Retries are safe only if the request carries an idempotency key, so the server returns the original result instead of charging twice. See [from in-process to inter-process: error handling](#15_Building_Microservices/04_Microservice_Communication_Styles/concepts/from-in-process-to-inter-process-error-handling).

## Shrink the chatty interface

A new `orders` service fetches an order's lines with `GET /orders/{id}/lines`, then calls `GET /products/{sku}` once per line to get names, then `GET /prices/{sku}` once per line. A 40-line order takes 81 calls. Propose a better interface.

**Answer**

Make the interfaces coarse-grained for the use case: batch endpoints such as `GET /products?skus=...` and `GET /prices?skus=...` (3 calls total), or have `orders` store the product name and price at order time, which is also the correct business behavior since an order should keep the price that was charged. Return only the fields the caller needs. See [from in-process to inter-process: performance](#15_Building_Microservices/04_Microservice_Communication_Styles/concepts/from-in-process-to-inter-process-performance).
