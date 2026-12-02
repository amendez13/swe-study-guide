# A Philosophy of Streaming Systems

How to build whole systems around dataflow: one ordered log as the backbone, specialized stores derived from it, application code as derivation logic, and correctness guaranteed end to end rather than by any one component.

## Key points

- **Data integration** — one system of record per fact; derive every other store from its log.
- **Derived data versus distributed transactions** — decoupled and asynchronous versus atomic and coupled.
- **Ordering** — total order does not scale; capture causal dependencies and partition related events together.
- **Derived state** — batch and stream jobs as deterministic functions of the log.
- **Reprocessing** — build new views alongside old ones and switch gradually.
- **Unifying batch and stream** — one engine, replay for history; lambda is legacy.
- **Unbundling** — the log, indexes and views of a database as separate systems.
- **Integrated versus unbundled** — start integrated; unbundle the access pattern that outgrows it.
- **Application code** — derivation logic outside the database; state separate from code.
- **Dataflow services** — subscribe to changes and keep local views instead of calling synchronously.
- **Observing state** — write path versus read path; push changes to client replicas.
- **Reads as events** — auditability and multi-shard queries.
- **Exactly-once** — operation IDs from the origin, deduplicated everywhere.
- **End-to-end argument** — components cannot guarantee end-to-end correctness alone.
- **Constraints** — partitioned logs with deterministic processors; multi-partition requests as idempotent steps.
- **Timeliness versus integrity** — integrity always; timeliness where needed; compensate where allowed.
- **Verification** — recompute, reconcile, hash chains.

## Example

A partitioned log decides coupon redemptions deterministically, and a replay after a crash reaches the same decisions:

```python
log = [("req1", "SPRING"), ("req2", "SUMMER"), ("req3", "SPRING")]
def decide(entries):
    used, out = set(), []
    for rid, code in entries:
        out.append((rid, "ok" if code not in used else "already used")); used.add(code)
    return out
print(decide(log) == decide(list(log)), decide(log))
# Output:
# True [('req1', 'ok'), ('req2', 'ok'), ('req3', 'already used')]
```

## Prerequisites

- [Topic 12](#14_Designing_Data_Intensive_Applications/12_Stream_Processing): logs, CDC, stream processors.
- [Topic 10](#14_Designing_Data_Intensive_Applications/10_Consistency_and_Consensus): consensus and ordering.
- Helpful: [event sourcing](#09_System_Design_Interview/13_Storage_and_Data_Processing_at_Scale/concepts/event-sourcing) and [idempotency in payments](#09_System_Design_Interview/23_Payment_and_Financial_Systems/concepts/idempotency-in-payments) in the system-design course.
