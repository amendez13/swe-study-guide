# Transactions — Drills

Answer each drill before reading its answer.

## Name the anomaly

Name the anomaly in each case: (a) a report reads `warehouse_a` stock, then a transfer of 50 units commits, then the report reads `warehouse_b`, and the total is off by 50; (b) two API calls both read a JSON settings document, each changes a different key, and one change disappears; (c) two approvals each see that a team has room under its budget and both insert expenses.

**Answer**

(a) Read skew (a nonrepeatable read), prevented by snapshot isolation. (b) A lost update in a read-modify-write cycle, prevented by an atomic update (`jsonb_set` in one `UPDATE`), `SELECT FOR UPDATE`, or compare-and-set on a version column. (c) Write skew, prevented by serializable isolation, a lock on a materialized budget row, or a running total with a `CHECK` constraint. See [snapshot isolation and MVCC](#14_Designing_Data_Intensive_Applications/08_Transactions/concepts/snapshot-isolation-and-mvcc), [preventing lost updates](#14_Designing_Data_Intensive_Applications/08_Transactions/concepts/preventing-lost-updates-atomic-writes-and-explicit-locks) and [write skew and phantoms](#14_Designing_Data_Intensive_Applications/08_Transactions/concepts/write-skew-and-phantoms).

## Fix the coupon bug

Each coupon may be redeemed at most 100 times. Under load, coupons are redeemed 104 times. Fix this code without changing the isolation level.

```python
import sqlite3
db = sqlite3.connect(":memory:")
db.execute("create table coupons(code text primary key, used int, max_uses int)")
db.execute("insert into coupons values ('SPRING', 99, 100)"); db.commit()
def redeem_buggy(code):
    used, mx = db.execute("select used, max_uses from coupons where code = ?", (code,)).fetchone()
    if used < mx:
        db.execute("update coupons set used = ? where code = ?", (used + 1, code))
def redeem(code):
    cur = db.execute("update coupons set used = used + 1 where code = ? and used < max_uses", (code,))
    return cur.rowcount == 1
print(redeem("SPRING"), redeem("SPRING"))
# Output:
# True False
```

**Answer**

The buggy version checks and writes in separate statements, so concurrent requests all pass the check with the same stale value. The fixed version does the check and the increment in one atomic `UPDATE` and uses the affected-row count to learn whether it succeeded. See [preventing lost updates](#14_Designing_Data_Intensive_Applications/08_Transactions/concepts/preventing-lost-updates-atomic-writes-and-explicit-locks).

## Predict the Postgres outcome

In Postgres at repeatable read, T1 and T2 both start, both read `qty = 10` for one SKU, T1 runs `UPDATE stock SET qty = 9` and commits, then T2 runs `UPDATE stock SET qty = 9`. What happens to T2? What would happen in MySQL InnoDB at repeatable read?

**Answer**

Postgres aborts T2 with "could not serialize access due to concurrent update", because the row it is updating changed after its snapshot; the application retries and sees 9. MySQL InnoDB's repeatable read performs the update against the latest committed row and commits, so the stock is 9 and one decrement is lost. See [automatic lost-update detection and compare-and-set](#14_Designing_Data_Intensive_Applications/08_Transactions/concepts/automatic-lost-update-detection-and-compare-and-set).

## Prevent overlapping maintenance windows

A table `maintenance(host, start_at, end_at)` must never contain overlapping windows for the same host. Two engineers schedule overlapping windows at the same moment, and both inserts succeed under read committed. Give two fixes.

**Answer**

(1) A declarative constraint: in Postgres, store a `tstzrange` and add `EXCLUDE USING gist (host WITH =, during WITH &&)`, so the second insert fails regardless of isolation level. (2) Run the check-then-insert at `SERIALIZABLE` and retry on serialization failure. A third option is to lock a per-host row with `SELECT ... FOR UPDATE` before checking (materializing the conflict). See [materializing conflicts](#14_Designing_Data_Intensive_Applications/08_Transactions/concepts/materializing-conflicts).

## Diagnose the VACUUM problem

A Postgres table that receives many updates has grown from 20 GB to 140 GB, although row count is stable. `pg_stat_activity` shows a session `idle in transaction` for 9 hours. Explain and fix.

**Answer**

MVCC keeps old row versions until no snapshot can see them. The 9-hour-old open transaction holds back the xmin horizon, so `VACUUM` cannot remove dead versions and the table bloats. Terminate the session, set `idle_in_transaction_session_timeout`, fix the code path that leaves transactions open, then reclaim space (`VACUUM` frees it for reuse; `pg_repack` or `VACUUM FULL` returns it to the OS). See [snapshot isolation and MVCC](#14_Designing_Data_Intensive_Applications/08_Transactions/concepts/snapshot-isolation-and-mvcc).

## 2PL or SSI?

A workload has many short transactions with rare conflicts, plus a 20-minute nightly report. Another workload has a hot inventory row that every transaction updates. For each, which serializable implementation behaves better?

**Answer**

The first suits SSI: optimistic execution means almost no aborts, and the report can run as `SERIALIZABLE READ ONLY DEFERRABLE`, which waits for a safe snapshot and then never aborts. Under 2PL the report's shared locks would block writers for 20 minutes. For the hot row, both struggle; SSI would abort most transactions, and blocking (2PL or `SELECT FOR UPDATE`) at least serializes them without wasted work. The better fix is to shrink the critical section with one atomic `UPDATE`, or to spread the count over several rows. See [two-phase locking](#14_Designing_Data_Intensive_Applications/08_Transactions/concepts/two-phase-locking) and [serializable snapshot isolation](#14_Designing_Data_Intensive_Applications/08_Transactions/concepts/serializable-snapshot-isolation).

## The stuck prepared transaction

After an application server crash, Postgres shows a row in `pg_prepared_xacts` that is a day old, and updates to some `accounts` rows hang. What is happening and what do you do?

**Answer**

An XA/2PC transaction was prepared, and its coordinator, inside the crashed app server, never sent the decision, so the transaction is in doubt and still holds its row locks. Find the coordinator's log to learn the decision and run `COMMIT PREPARED 'gid'` or `ROLLBACK PREPARED 'gid'`. If no log exists, a human must decide, which risks breaking atomicity with the other participant. Longer term, move off XA or use a coordinator with a durable, replicated log. See [XA transactions across different systems](#14_Designing_Data_Intensive_Applications/08_Transactions/concepts/xa-transactions-across-different-systems).

## Make the consumer exactly-once

A consumer reads `payment-captured` events from Kafka and inserts a row into `invoices`. After rebalances, some invoices appear twice. Fix it without XA.

**Answer**

Make processing idempotent: give `invoices` a unique constraint on the event's ID (or `payment_id`) and insert with `ON CONFLICT DO NOTHING`, or store processed event IDs in the same transaction as the invoice. Commit Kafka offsets only after the database commit. Redeliveries then become no-ops. See [exactly-once message processing](#14_Designing_Data_Intensive_Applications/08_Transactions/concepts/exactly-once-message-processing).

## Keep it on one shard

A CockroachDB schema stores `orders` keyed by `order_id` and `order_items` keyed by `item_id`. Every checkout writes one order and about 5 items in one transaction, and p99 commit latency is high. What would you change?

**Answer**

Random keys spread one checkout's rows over several ranges, so each commit is a distributed transaction. Key both tables by the same prefix, for example `order_items` primary key `(order_id, item_id)`, and consider a `customer_id` or region prefix, so the order and its items usually live in one range and commit with a single-range fast path. See [database-internal distributed transactions](#14_Designing_Data_Intensive_Applications/08_Transactions/concepts/database-internal-distributed-transactions).
