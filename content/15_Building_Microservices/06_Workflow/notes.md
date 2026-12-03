# Workflow

How to coordinate a business operation that spans several services: local transactions, why two-phase commit does not fit, and how sagas, compensations, orchestration, choreography and workflow engines replace it.

## Key points

- **Local ACID transactions** — use them inside a service; keep data that must change atomically together.
- **Lacking atomicity** — each service is ACID, but cross-service operations can be left half done.
- **Two-phase commit** — prepare, then commit; coordinator failure leaves participants in doubt and holding locks.
- **Avoid 2PC between services** — temporal coupling, locks across the network, broken encapsulation.
- **Sagas** — local transactions plus compensations; no isolation; explicit intermediate states.
- **Compensations** — semantic undo; idempotent; some steps can only be mitigated.
- **Ordering** — likely failures early, irreversible steps late; reserve then confirm.
- **Fail backward or forward** — compensate before the pivot, retry or escalate after it.
- **Orchestration** — one coordinator; clear visibility; risk of central logic.
- **Choreography** — services react to events; loose coupling; needs correlation IDs to see progress.
- **Workflow engines** — Temporal, Step Functions, Camunda; durable state, retries and timers.

## Example

A saga that compensates completed steps in reverse order:

```python
def saga(steps, fail_at):
    done = []
    for step in steps:
        if step == fail_at:
            return [f"undo {s}" for s in reversed(done)]
        done.append(step)
    return ["ok"]

print(saga(["reserve stock", "authorize card", "book courier"], fail_at="book courier"))
# Output:
# ['undo authorize card', 'undo reserve stock']
```

Each completed step gets a matching compensation, run in reverse order.

## Prerequisites

- [Topic 3](#15_Building_Microservices/03_Splitting_the_Monolith/concepts/data-decomposition-transactions): why splitting data breaks transactions.
- [Topic 4](#15_Building_Microservices/04_Microservice_Communication_Styles): events and request-response.
- Helpful: [two-phase commit](#14_Designing_Data_Intensive_Applications/08_Transactions/concepts/two-phase-commit) and [transactional outbox](#09_System_Design_Interview/11_Message_Queues_and_Async_Processing/concepts/transactional-outbox) in other courses.
