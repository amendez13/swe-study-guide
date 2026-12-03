# Splitting the Monolith

How to move from a monolith to services safely: set a goal, migrate in small steps, choose what to split first, decide between code-first and data-first, use the strangler fig pattern, parallel runs and toggles, and handle the data problems that follow.

## Key points

- **Goal** — a measurable outcome decides what to split, when to stop and whether a cheaper fix will do.
- **Incremental migration** — small, reversible steps that each reach production.
- **The monolith** — a working asset; parts may stay forever.
- **Premature decomposition** — early boundaries in a new domain are usually wrong and costly to move.
- **What first** — high benefit, low difficulty; learn the mechanics before the tangled core.
- **Code first** — quick wins, but the service stays coupled until data moves.
- **Data first** — tackles the hardest risks early.
- **Strangler fig** — a proxy routes extracted paths to new services; easy rollback.
- **Parallel run** — call both, serve the old answer, compare; no side effects in the candidate.
- **Feature toggles** — sticky percentage rollout, instant rollback, remove when done.
- **Performance** — joins become calls; batch, copy, cache or use a query store.
- **Integrity** — no cross-service foreign keys; soft deletes and deletion events.
- **Transactions** — sagas and outboxes, not two-phase commit; or keep data together.
- **Tooling** — versioned migrations and expand-and-contract.
- **Reporting** — a dedicated reporting store fed by services or CDC.

## Example

A sticky percentage rollout that decides per user whether to call the new service:

```python
import zlib

def on_new_path(user_id, percent):
    return zlib.crc32(user_id.encode()) % 100 < percent

print([on_new_path(u, 50) for u in ("u1", "u2", "u3", "u1")])
# Output:
# [True, False, True, True]
```

The same user always lands in the same bucket, so their experience does not flip between requests.

## Prerequisites

- [Topic 1](#15_Building_Microservices/01_What_Are_Microservices) and [topic 2](#15_Building_Microservices/02_How_to_Model_Microservices): what a good boundary is.
- Helpful: [when to decompose](#09_System_Design_Interview/12_Microservices_and_System_Decomposition/concepts/when-to-decompose) and [saga pattern](#09_System_Design_Interview/12_Microservices_and_System_Decomposition/concepts/saga-pattern) in the system-design course.
