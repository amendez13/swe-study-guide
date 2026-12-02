# Transactions

What ACID really means, which anomalies each isolation level allows, how serializability is implemented, and how commits work across nodes and systems.

## Key points

- **Transactions** — commit or abort as one unit, so retries are safe.
- **ACID** — atomicity is abortability; consistency is the application's invariants; isolation hides concurrency; durability has limits.
- **Single versus multi-object** — single-object atomicity is common; multi-object keeps related data in step; retry only transient errors.
- **Read committed** — no dirty reads or writes; each statement sees the latest committed data.
- **Snapshot isolation and MVCC** — a consistent snapshot per transaction; readers and writers do not block; vacuum old versions.
- **Level names** — Postgres repeatable read is snapshot isolation; MySQL and Oracle differ; verify what is prevented.
- **Lost updates** — atomic `UPDATE`, `SELECT FOR UPDATE`, automatic detection, compare-and-set.
- **Write skew and phantoms** — check-then-write on different rows; fix with serializable, constraints or materialized locks.
- **Serial execution** — one thread, stored procedures, in-memory, single shard.
- **Two-phase locking** — shared and exclusive locks to commit; index-range locks; deadlocks.
- **SSI** — optimistic; abort transactions whose premise changed.
- **2PC** — prepare and commit; in doubt if the coordinator fails; 3PC is impractical.
- **XA** — heterogeneous 2PC; fragile; prefer outbox and idempotence.
- **Internal distributed transactions** — replicated coordinators; still costly across shards.
- **Exactly-once** — at-least-once delivery plus idempotent, deduplicated writes.

## Example

Prevent budget write skew with a running total and a constraint:

```python
import sqlite3
db = sqlite3.connect(":memory:")
db.execute("create table budget(team text primary key, spent int check (spent <= 10000))")
db.execute("insert into budget values ('t7', 8000)"); db.commit()
def approve(amount):
    try:
        with db: db.execute("update budget set spent = spent + ? where team = 't7'", (amount,))
        return "approved"
    except sqlite3.IntegrityError:
        return "rejected"
print(approve(1500), approve(1500), db.execute("select spent from budget").fetchone())
# Output:
# approved rejected (9500,)
```

Moving the invariant into one row turns write skew into an atomic update guarded by a `CHECK` constraint.

## Prerequisites

- [Topic 4](#14_Designing_Data_Intensive_Applications/04_Storage_and_Retrieval): WAL and B-trees.
- [Topic 7](#14_Designing_Data_Intensive_Applications/07_Sharding): why cross-shard work is expensive.
- Helpful: [isolation levels](#09_System_Design_Interview/16_Transactions_and_Concurrency_Control/concepts/isolation-levels) and [two-phase commit](#09_System_Design_Interview/16_Transactions_and_Concurrency_Control/concepts/two-phase-commit) in the system-design course.
