# Transactions

## What a transaction is

A transaction groups several reads and writes into one logical unit: either all of its writes take effect (commit) or none do (abort, rollback). If anything fails partway, whether a constraint violation, a crash, a network drop or a deadlock, the application can retry the whole unit without worrying about half-applied changes. Transactions are an abstraction that removes whole classes of failure handling from application code; they are not a law of nature, and they have costs.

Almost every relational database offers transactions (Postgres, MySQL InnoDB, SQL Server, Oracle, SQLite). Many distributed NoSQL stores originally dropped them for scale and availability, and several later added them back: MongoDB has multi-document transactions since 4.0, DynamoDB has `TransactWriteItems`, and NewSQL systems such as Spanner, CockroachDB, TiDB and YugabyteDB offer serializable distributed transactions. The question is never "transactions or not" but which guarantees you need and what they cost. In interviews, show that you know what each guarantee means in your specific database. The words are used loosely, and the default settings are usually weaker than people assume.

```python
import sqlite3
db = sqlite3.connect(":memory:")
db.execute("create table stock(sku text primary key, qty int check (qty >= 0))")
db.execute("insert into stock values ('A', 5), ('B', 1)"); db.commit()
try:
    with db:                                            # one transaction
        db.execute("update stock set qty = qty - 2 where sku = 'A'")
        db.execute("update stock set qty = qty - 2 where sku = 'B'")   # violates the check
except sqlite3.IntegrityError:
    pass
print(db.execute("select * from stock").fetchall())
# Output:
# [('A', 5), ('B', 1)]
```

A transaction makes a group of operations commit or abort as one unit, so the application can retry safely instead of handling partial failures.

![What a transaction is](/content/14_Designing_Data_Intensive_Applications/08_Transactions/diagrams/transactions-1-what-a-transaction-is.png)

*Source: [`diagrams/transactions.drawio`](/content/14_Designing_Data_Intensive_Applications/08_Transactions/diagrams/transactions.drawio), page 1.*

## Atomicity and consistency

ACID names four guarantees, but they are loosely defined and vary between databases. Atomicity means abortability: if a transaction cannot finish, all of its writes are discarded, so the database never keeps half of it. It is not about concurrency (that is isolation). Atomicity is what makes retrying safe: without it, an error after the third of five writes would leave you guessing which writes landed.

Consistency, in the ACID sense, means that application invariants hold, such as "debits equal credits" or "stock is never negative". The database can enforce some invariants through constraints (foreign keys, `CHECK`, `UNIQUE`), but most invariants are the application's responsibility: if you write data that breaks your own rules, the database cannot know. So the C belongs to the application, which relies on atomicity and isolation to preserve it. Note that "consistency" means at least three other things in this course: replica consistency ([eventual consistency](#09_System_Design_Interview/09_Consistency_and_Replication/concepts/eventual-consistency)), consistent hashing, and linearizability in the CAP theorem. In interviews, define the word you are using before arguing about it.

```python
import sqlite3
db = sqlite3.connect(":memory:")
db.execute("create table ledger(account text, cents int)")
def transfer(src, dst, cents):
    with db:                                          # atomic: both rows or neither
        db.execute("insert into ledger values (?, ?)", (src, -cents))
        db.execute("insert into ledger values (?, ?)", (dst, cents))
transfer("cash", "revenue", 1500)
print(db.execute("select sum(cents) from ledger").fetchone())   # invariant: entries sum to zero
# Output:
# (0,)
```

Atomicity means a failed transaction leaves no trace, and ACID consistency means application invariants, which the application defines and the database helps preserve.

![Atomicity and consistency](/content/14_Designing_Data_Intensive_Applications/08_Transactions/diagrams/transactions-2-atomicity-and-consistency.png)

*Source: [`diagrams/transactions.drawio`](/content/14_Designing_Data_Intensive_Applications/08_Transactions/diagrams/transactions.drawio), page 2.*

## Isolation and durability

Isolation means concurrent transactions do not interfere with each other. The textbook ideal is serializability: the result is the same as if the transactions had run one at a time in some order. In practice, most databases default to weaker levels for performance. Postgres and SQL Server default to read committed, MySQL InnoDB to repeatable read, and Oracle's "serializable" is actually snapshot isolation. Only a few systems, such as CockroachDB, FoundationDB and SQLite, default to serializable. Weak isolation allows anomalies that cause real bugs, and the next cards go through them one by one.

Durability means that once a transaction commits, its data survives crashes. On one node this means writing to non-volatile storage, usually a write-ahead log flushed with `fsync`; in a replicated system it means copying to several nodes before acknowledging. Perfect durability does not exist. Disks lie about flushing, SSD firmware has bugs, `fsync` errors have been mishandled by databases (Postgres changed its behavior in 2018 to panic on fsync failure), correlated failures take out replicas together, and settings trade durability for speed: Postgres `synchronous_commit = off`, MySQL `innodb_flush_log_at_trx_commit = 2`. In interviews, state the durability level of your design: fsync on commit, replicated before acknowledgment, and backups for the rest.

```sql
-- postgres
SHOW default_transaction_isolation;
SHOW synchronous_commit;
-- Output:
-- read committed
-- on
```

Isolation keeps concurrent transactions from interfering, with most defaults weaker than serializable, and durability means committed data survives crashes within stated limits.

![Isolation and durability](/content/14_Designing_Data_Intensive_Applications/08_Transactions/diagrams/transactions-3-isolation-and-durability.png)

*Source: [`diagrams/transactions.drawio`](/content/14_Designing_Data_Intensive_Applications/08_Transactions/diagrams/transactions.drawio), page 3.*

## Single-object and multi-object operations

Storage engines almost always make single-object writes atomic and isolated. A 20 KB JSON document will not be half-written after a crash, because the log provides recovery, and readers will not see a half-updated value, because the object is locked or versioned. Many databases also offer single-object atomic operations such as increment and compare-and-set. These are useful, but they are not transactions in the full sense, which group operations on several objects.

Multi-object transactions are needed whenever several pieces of data must stay in step: a row and the foreign key that refers to it, a denormalized counter and the rows it counts, a record and its secondary index entries, or two accounts in a transfer. Without them, errors and concurrency leave inconsistent combinations that are hard to clean up. Handling aborts is part of the design. Retrying an aborted transaction is the point of atomicity, but naive retries can duplicate work if the commit actually succeeded and only the acknowledgment was lost, can amplify overload, should not repeat permanent errors (a constraint violation), and cannot undo side effects outside the database, such as an email that was already sent. In interviews, say you would retry only transient errors (serialization failures, deadlocks), with backoff and an idempotency key.

```python
import random
random.seed(1)
class SerializationFailure(Exception): pass
def run_tx(attempt):
    if random.random() < 0.5: raise SerializationFailure()
    return f"committed on attempt {attempt}"
def with_retries(max_attempts=5):
    for attempt in range(1, max_attempts + 1):
        try: return run_tx(attempt)
        except SerializationFailure: continue          # retry transient errors only, with backoff in real code
    return "gave up"
print(with_retries())
# Output:
# committed on attempt 2
```

Single-object writes are atomic almost everywhere, but keeping several objects in step needs multi-object transactions and a careful retry policy for aborts.

![Single-object and multi-object operations](/content/14_Designing_Data_Intensive_Applications/08_Transactions/diagrams/transactions-4-single-object-and-multi-object-operations.png)

*Source: [`diagrams/transactions.drawio`](/content/14_Designing_Data_Intensive_Applications/08_Transactions/diagrams/transactions.drawio), page 4.*

## Read committed

Read committed is the most basic useful isolation level and the default in Postgres, SQL Server and Oracle. It makes two guarantees. No dirty reads: a transaction sees only committed data, so it never acts on writes that might be rolled back, and it never sees a transaction's changes half-done. No dirty writes: a transaction cannot overwrite data that another uncommitted transaction has written; it waits until the other commits or aborts. Without the second rule, two concurrent multi-row updates could interleave, leaving rows that mix both transactions' values.

Databases prevent dirty writes with row-level locks held until commit. They prevent dirty reads without making readers wait: the database keeps the old committed value alongside the new uncommitted one and returns the old value to other readers until the writer commits. Postgres does this through MVCC tuple versions, and InnoDB through undo logs. Read committed still allows plenty of anomalies, including nonrepeatable reads (read skew), lost updates and write skew, which the next cards cover. In interviews, the key is that read committed is a per-statement guarantee: each statement sees the latest committed data, so two statements in one transaction may see different states.

```python
committed = {"balance": 100}
uncommitted = {}                                      # writer's pending changes
def write(tx, k, v): uncommitted[(tx, k)] = v
def read(tx, k): return uncommitted.get((tx, k), committed[k])   # own writes, else committed
write("T1", "balance", 40)
print("T1 sees", read("T1", "balance"), "| T2 sees", read("T2", "balance"))
committed["balance"] = uncommitted.pop(("T1", "balance"))          # T1 commits
print("after commit T2 sees", read("T2", "balance"))
# Output:
# T1 sees 40 | T2 sees 100
# after commit T2 sees 40
```

Read committed prevents dirty reads and dirty writes using row locks and old versions, but each statement can still see a different committed state.

![Read committed](/content/14_Designing_Data_Intensive_Applications/08_Transactions/diagrams/transactions-5-read-committed.png)

*Source: [`diagrams/transactions.drawio`](/content/14_Designing_Data_Intensive_Applications/08_Transactions/diagrams/transactions.drawio), page 5.*

## Snapshot isolation and MVCC

Under read committed, a long query can see different parts of the database at different times. A backup or a report summing account balances while a transfer commits mid-query can see money that has left one account but not yet arrived in the other, an anomaly called read skew or a nonrepeatable read. Snapshot isolation fixes this: each transaction reads from a consistent snapshot of the database as of when it started, and later commits are invisible to it.

Databases implement snapshots with multi-version concurrency control (MVCC). Each row version is tagged with the ID of the transaction that created it and, once replaced or deleted, the ID of the one that removed it. In Postgres these are the `xmin` and `xmax` columns. A version is visible to transaction T if its creator committed before T's snapshot was taken and its deleter had not, with in-progress and aborted transactions ignored. The key property is that readers never block writers and writers never block readers. Old versions accumulate, so a garbage collector removes those no snapshot can see: Postgres `VACUUM`, InnoDB's purge thread. A long-running transaction stops that cleanup and causes table bloat. In interviews, explain the visibility rule and mention the long-transaction trap.

```python
versions = [  # (value, created_by, deleted_by)
    (100, 1, 7), (60, 7, None)]                  # tx 7 changed the row from 100 to 60
committed = {1, 7}
def visible(snapshot_upto, active_at_start):
    def ok(tx): return tx in committed and tx <= snapshot_upto and tx not in active_at_start
    return [v for v, c, d in versions if ok(c) and not (d and ok(d))]
print(visible(snapshot_upto=6, active_at_start=set()), visible(snapshot_upto=9, active_at_start=set()))
print(visible(snapshot_upto=9, active_at_start={7}))          # tx 7 was still running when the snapshot began
# Output:
# [100] [60]
# [100]
```

Snapshot isolation gives each transaction a consistent view of the database as of its start, implemented with MVCC row versions so readers and writers never block each other.

![Snapshot isolation and MVCC](/content/14_Designing_Data_Intensive_Applications/08_Transactions/diagrams/transactions-6-snapshot-isolation-and-mvcc.png)

*Source: [`diagrams/transactions.drawio`](/content/14_Designing_Data_Intensive_Applications/08_Transactions/diagrams/transactions.drawio), page 6.*

## Snapshot isolation: names and indexes

Isolation level names are a mess. The SQL standard defines read uncommitted, read committed, repeatable read and serializable in terms of a few anomalies, and it was written before snapshot isolation was widely understood, so it fits poorly. Postgres implements snapshot isolation and calls it "repeatable read". MySQL InnoDB's "repeatable read" uses snapshots for plain reads but reads the latest committed data for locking reads and updates, so it behaves differently and does not prevent lost updates. Oracle calls snapshot isolation "serializable" even though it permits write skew. Never rely on the name: look up what the level prevents in your specific database. The Jepsen and Hermitage projects test this empirically.

MVCC also affects indexes. An index entry may point to several versions of a row, and queries must filter out versions invisible to their snapshot. Postgres creates new index entries for an updated row unless the update is HOT (heap-only tuple: no indexed column changed and there is room on the page). Other designs use copy-on-write B-trees in which every write creates a new tree root, so each root is a consistent snapshot; LMDB and CouchDB work this way. In interviews, a strong answer names the actual guarantee ("Postgres repeatable read is snapshot isolation; it prevents lost updates by aborting, but not write skew").

```text
level name (as labeled)    Postgres                 MySQL InnoDB                    Oracle
read committed             read committed (default) read committed                  read committed (default)
repeatable read            snapshot isolation       snapshot reads + locking writes —
serializable               SSI (true serializable)  2PL-style locking reads         snapshot isolation
```

Isolation level names differ between databases, so check what your database's level actually prevents, and remember that MVCC requires indexes to cope with many row versions.

![Snapshot isolation: names and indexes](/content/14_Designing_Data_Intensive_Applications/08_Transactions/diagrams/transactions-7-snapshot-isolation-names-and-indexes.png)

*Source: [`diagrams/transactions.drawio`](/content/14_Designing_Data_Intensive_Applications/08_Transactions/diagrams/transactions.drawio), page 7.*

## Preventing lost updates: atomic writes and explicit locks

A lost update happens when two transactions each read a value, modify it in application code and write it back: a read-modify-write cycle. The second write overwrites the first without including its change. Examples are incrementing a counter, adjusting stock, or editing a JSON document field. Read committed does not prevent this, and neither does snapshot isolation in every database.

The best fix is an atomic write operation that performs the read-modify-write inside the database: `UPDATE stock SET qty = qty - 1 WHERE sku = 'A' AND qty > 0`, Redis `INCR`, or MongoDB's `$inc`. The database takes an exclusive lock on the row for the duration, so concurrent increments serialize. When the logic is too complex for one statement, lock the rows explicitly: `SELECT ... FOR UPDATE` in Postgres and MySQL locks the rows read, and a second transaction trying the same waits until the first commits. This works but is easy to forget in one code path, and locks held across slow application logic hurt throughput. ORMs make the problem worse by encouraging load-modify-save patterns. In interviews, say "push the computation into one atomic `UPDATE`, or `SELECT FOR UPDATE` if you must".

```python
import sqlite3
db = sqlite3.connect(":memory:")
db.execute("create table stock(sku text primary key, qty int)")
db.execute("insert into stock values ('A', 10)")
# Lost update: both requests read 10, both write 9.
a = db.execute("select qty from stock").fetchone()[0]; b = db.execute("select qty from stock").fetchone()[0]
db.execute("update stock set qty = ?", (a - 1,)); db.execute("update stock set qty = ?", (b - 1,))
print("read-modify-write:", db.execute("select qty from stock").fetchone()[0])
db.execute("update stock set qty = 10")
for _ in range(2): db.execute("update stock set qty = qty - 1 where qty > 0")   # atomic
print("atomic update:", db.execute("select qty from stock").fetchone()[0])
# Output:
# read-modify-write: 9
# atomic update: 8
```

Prevent lost updates by doing the read-modify-write in one atomic statement, or by locking the rows you read with `SELECT FOR UPDATE`.

![Preventing lost updates: atomic writes and explicit locks](/content/14_Designing_Data_Intensive_Applications/08_Transactions/diagrams/transactions-8-preventing-lost-updates-atomic-writes-and.png)

*Source: [`diagrams/transactions.drawio`](/content/14_Designing_Data_Intensive_Applications/08_Transactions/diagrams/transactions.drawio), page 8.*

## Automatic lost-update detection and compare-and-set

Instead of locking, a database can let read-modify-write cycles run in parallel and abort a transaction if its write would overwrite a value that changed after it read it. Postgres repeatable read and SQL Server snapshot isolation do this: the second writer gets a serialization error ("could not serialize access due to concurrent update") and must retry. Oracle's serializable does it too. MySQL InnoDB's repeatable read does not, which surprises many teams. Automatic detection is attractive because application code does not need to remember any lock.

Conditional writes, or compare-and-set (CAS), are the version for databases without transactions: write only if the value is still what you read, for example `UPDATE docs SET body = ?, version = version + 1 WHERE id = ? AND version = ?`, then check that one row was affected. DynamoDB condition expressions, etcd transactions comparing `mod_revision`, and HTTP `If-Match` with ETags all work this way. Beware that the check must run against the latest data; under snapshot isolation a `WHERE` clause can be evaluated on an old snapshot. With multi-leader or leaderless replication, locks and CAS do not work across replicas, because each replica accepts writes, so you need commutative operations or CRDTs that merge concurrent updates (see [conflict resolution](#14_Designing_Data_Intensive_Applications/06_Replication/concepts/manual-automatic-and-crdt-conflict-resolution)).

```python
import sqlite3
db = sqlite3.connect(":memory:")
db.execute("create table docs(id int primary key, body text, version int)")
db.execute("insert into docs values (1, 'draft', 3)")
def save(body, read_version):
    cur = db.execute("update docs set body = ?, version = version + 1 where id = 1 and version = ?",
                     (body, read_version))
    return "saved" if cur.rowcount == 1 else "conflict: reload and retry"
print(save("edit by A", 3)); print(save("edit by B", 3))       # both read version 3
# Output:
# saved
# conflict: reload and retry
```

Automatic detection aborts a transaction whose write would lose a concurrent update, and compare-and-set achieves the same with a version check in the write.

![Automatic lost-update detection and compare-and-set](/content/14_Designing_Data_Intensive_Applications/08_Transactions/diagrams/transactions-9-automatic-lost-update-detection-and-compare-and.png)

*Source: [`diagrams/transactions.drawio`](/content/14_Designing_Data_Intensive_Applications/08_Transactions/diagrams/transactions.drawio), page 9.*

## Write skew and phantoms

Write skew is a generalization of lost updates. Two transactions read the same data, each decides something based on it, and each writes to different rows, so neither overwrites the other, yet together they break an invariant that each one checked. Example: a team's monthly expense budget is 10,000. Two approvals run concurrently; each sums approved expenses (8,000), sees room for its 1,500 claim, and inserts it. Both commit, and the total is 11,000. Snapshot isolation allows this, because the transactions wrote different rows.

The same pattern appears in "at most N active items" limits, booking a resource without overlap, claiming a unique username where no unique index exists, and preventing double-spending of credits. Often the check is for the absence of rows: "no booking overlaps this slot". A write in one transaction changes the result of a search query in another; this is called a phantom. `SELECT FOR UPDATE` cannot lock rows that do not exist yet. Fixes are serializable isolation, a constraint the database can enforce (a unique index, or a Postgres exclusion constraint on overlapping ranges), or materializing the conflict. In interviews, recognize the pattern: "check a condition with a query, then write based on it."

```python
expenses = [8_000]                                    # committed state, limit 10,000
def approve(snapshot, amount):
    return amount if sum(snapshot) + amount <= 10_000 else None
snap_a, snap_b = list(expenses), list(expenses)       # both transactions start from the same snapshot
for amount in (approve(snap_a, 1_500), approve(snap_b, 1_500)):
    if amount: expenses.append(amount)                # different rows inserted: no write conflict
print(sum(expenses), "> 10000:", sum(expenses) > 10_000)
# Output:
# 11000 > 10000: True
```

Write skew happens when concurrent transactions check the same condition and then write different rows, breaking an invariant; phantoms are new rows that change another transaction's check.

![Write skew and phantoms](/content/14_Designing_Data_Intensive_Applications/08_Transactions/diagrams/transactions-10-write-skew-and-phantoms.png)

*Source: [`diagrams/transactions.drawio`](/content/14_Designing_Data_Intensive_Applications/08_Transactions/diagrams/transactions.drawio), page 10.*

## Materializing conflicts

When write skew comes from checking for rows that do not exist, there is nothing to lock. Materializing conflicts turns the phantom into a real row you can lock. For example, create a row in a `budget_months(team_id, month)` table for every team and month in advance, and have every approval transaction run `SELECT ... FROM budget_months WHERE team_id = ? AND month = ? FOR UPDATE` before checking the sum. Two concurrent approvals for the same team and month now contend on that row, so the second waits and then sees the first one's insert.

This works with any isolation level that supports row locks, but it leaks concurrency control into the data model: the lock rows exist only for coordination, must be created ahead of time (all time slots for a resource, all months for a team), and every code path must remember to take the lock. It is a last resort. Better options, in order of preference: a declarative constraint (unique index, `EXCLUDE USING gist` for non-overlapping ranges in Postgres), serializable isolation, or keeping a running total in one row and updating it atomically with a `CHECK` constraint. In interviews, mention materializing conflicts as an option but recommend serializable isolation or a constraint first.

```sql
-- postgres
CREATE EXTENSION IF NOT EXISTS btree_gist;
CREATE TABLE bookings (dock int, during tstzrange,
  EXCLUDE USING gist (dock WITH =, during WITH &&));      -- no overlapping bookings per loading dock
INSERT INTO bookings VALUES (1, '[2024-05-01 09:00, 2024-05-01 10:00)');
INSERT INTO bookings VALUES (1, '[2024-05-01 09:30, 2024-05-01 11:00)')
  ON CONFLICT DO NOTHING;                                 -- rejected: overlaps the first booking
SELECT count(*) FROM bookings;
-- Output:
-- 1
```

Materializing conflicts creates lock rows so that phantom-based write skew becomes ordinary row contention, but a constraint or serializable isolation is usually cleaner.

![Materializing conflicts](/content/14_Designing_Data_Intensive_Applications/08_Transactions/diagrams/transactions-11-materializing-conflicts.png)

*Source: [`diagrams/transactions.drawio`](/content/14_Designing_Data_Intensive_Applications/08_Transactions/diagrams/transactions.drawio), page 11.*

## Actual serial execution

The simplest way to get serializability is to remove concurrency: run every transaction one at a time on a single thread. This became practical around 2007 because RAM is large enough to hold many working sets, so transactions never wait for disk, and because OLTP transactions are short. VoltDB/H-Store, Redis (one thread executes commands and Lua scripts) and Datomic's transactor use serial execution. A single CPU core can perform hundreds of thousands of short in-memory operations per second.

It requires discipline. Transactions cannot wait for user input or network calls, so the whole transaction is submitted at once as a stored procedure or script; interactive transactions would leave the single thread idle. Stored procedures have a poor reputation (vendor-specific languages, hard to version, test and debug, and a bad procedure can slow everything), though modern systems use general-purpose languages: Java in VoltDB, Lua in Redis, JavaScript in some document stores. Throughput is limited to one core per shard. Sharding helps if each transaction touches one shard, while cross-shard transactions need coordination and are orders of magnitude slower. In interviews, mention serial execution when transactions are short, data fits in memory, and the workload shards cleanly, as in Redis Lua scripts for atomic multi-key logic on one node.

```python
import queue, threading
q, stock, results = queue.Queue(), {"A": 1}, []
def executor():                                    # the only thread that touches 'stock'
    while (proc := q.get()) is not None:
        results.append(proc(stock))
def buy(sku):                                      # whole transaction submitted as one procedure
    return lambda db: (db.__setitem__(sku, db[sku] - 1), "ok")[1] if db[sku] > 0 else "sold out"
t = threading.Thread(target=executor); t.start()
for _ in range(3): q.put(buy("A"))
q.put(None); t.join()
print(results, stock)
# Output:
# ['ok', 'sold out', 'sold out'] {'A': 0}
```

Serial execution gets serializability by running short, in-memory, single-shard stored procedures one at a time on one thread.

![Actual serial execution](/content/14_Designing_Data_Intensive_Applications/08_Transactions/diagrams/transactions-12-actual-serial-execution.png)

*Source: [`diagrams/transactions.drawio`](/content/14_Designing_Data_Intensive_Applications/08_Transactions/diagrams/transactions.drawio), page 12.*

## Two-phase locking

Two-phase locking (2PL) was the main serializability algorithm for about 30 years. It is stricter than ordinary write locks: readers and writers block each other. A transaction takes a shared lock to read an object and an exclusive lock to write it. Several readers can hold shared locks together, but a writer must wait for all readers to finish, and readers must wait for a writer. Locks are held until commit or abort, which is the second phase, giving the name. MySQL InnoDB's serializable level and SQL Server's serializable level work this way.

The costs are throughput and latency: one slow transaction can block many others, and deadlocks are common, so the database detects cycles in the waits-for graph and aborts a victim, which must retry. To prevent phantoms, 2PL needs predicate locks that cover rows matching a condition, including rows not yet inserted, such as "every expense for team 7 in May". Checking predicates is expensive, so real systems approximate with index-range locks, also called next-key or gap locks in InnoDB, which lock a range in an index that covers the predicate. If no suitable index exists, the database may lock the whole table. In interviews, mention that 2PL is pessimistic: it blocks on potential conflicts, so latency under contention is unpredictable.

```python
from collections import defaultdict
waits_for = defaultdict(set)
def wait(t, holder): waits_for[t].add(holder)
def has_cycle(start):
    stack, seen = [start], set()
    while stack:
        for nxt in waits_for[stack.pop()]:
            if nxt == start: return True
            if nxt not in seen: seen.add(nxt); stack.append(nxt)
    return False
wait("T1", "T2"); wait("T2", "T3"); wait("T3", "T1")        # each waits for a lock the next one holds
print("deadlock, abort a victim:", has_cycle("T1"))
# Output:
# deadlock, abort a victim: True
```

Two-phase locking makes readers and writers block each other until commit and uses index-range locks against phantoms, giving serializability at the cost of contention and deadlocks.

![Two-phase locking](/content/14_Designing_Data_Intensive_Applications/08_Transactions/diagrams/transactions-13-two-phase-locking.png)

*Source: [`diagrams/transactions.drawio`](/content/14_Designing_Data_Intensive_Applications/08_Transactions/diagrams/transactions.drawio), page 13.*

## Serializable snapshot isolation

Serializable snapshot isolation (SSI), published in 2008, gives full serializability with only a small cost over snapshot isolation. It is optimistic: transactions run on snapshots without blocking each other, and the database checks at commit time whether the result could differ from some serial order. If so, it aborts one transaction, which retries. Postgres's serializable level uses SSI (since 9.1), and FoundationDB and CockroachDB use related optimistic techniques.

SSI looks for transactions that acted on an outdated premise: they read data that another concurrent transaction then changed before the reader committed. It detects this in two ways. First, it detects reads of stale MVCC versions: when a transaction ignored an uncommitted write because of its snapshot, and that write later commits, the reader may be acting on outdated data. Second, it detects writes that affect earlier reads: it tracks which transactions read which index ranges (Postgres's SIREAD locks, which block no one), and when a write touches a range another transaction read, it notifies that reader. When a dangerous pattern of such conflicts forms, one transaction is aborted. Optimistic control performs well when contention is low and degrades when many transactions conflict, because abort rates rise. Keep transactions short and use `READ ONLY DEFERRABLE` for long reports. In interviews, SSI is the modern default answer for "serializable without 2PL's blocking".

```python
# Two transactions read the same rows, then each writes something the other read.
reads = {"T1": {"expenses:team7"}, "T2": {"expenses:team7"}}
writes = {"T1": {"expenses:team7"}, "T2": {"expenses:team7"}}
def rw_conflict(a, b): return bool(reads[a] & writes[b])
cycle = rw_conflict("T1", "T2") and rw_conflict("T2", "T1")
print("commit T1; abort T2 and retry" if cycle else "both commit")
# Output:
# commit T1; abort T2 and retry
```

Serializable snapshot isolation runs transactions on snapshots without blocking and aborts one when it detects that a transaction acted on a premise another transaction changed.

![Serializable snapshot isolation](/content/14_Designing_Data_Intensive_Applications/08_Transactions/diagrams/transactions-14-serializable-snapshot-isolation.png)

*Source: [`diagrams/transactions.drawio`](/content/14_Designing_Data_Intensive_Applications/08_Transactions/diagrams/transactions.drawio), page 14.*

## Two-phase commit

When a transaction spans several nodes, such as shards or different databases, each node can commit or abort independently, so a single transaction could commit on some and abort on others. Two-phase commit (2PC) solves atomic commitment. A coordinator, also called the transaction manager, first sends prepare to every participant. A participant that votes yes promises that it can commit no matter what: it has written the data durably and checked constraints, and it gives up the right to abort. If all vote yes, the coordinator writes its commit decision to its own log, the commit point, and then tells everyone to commit, retrying forever until each confirms. If any votes no, everyone aborts.

The protocol is a system of promises: a participant's "yes" and the coordinator's logged decision are both irrevocable. The weakness is coordinator failure. A participant that voted yes and hears nothing is in doubt: it cannot commit or abort on its own, because the coordinator might have decided either way, so it must wait, holding its locks, until the coordinator recovers and reads its log. Three-phase commit (3PC) tries to avoid this blocking but assumes bounded network delays and reliable failure detection, which real networks do not provide, so it is rarely used. Modern systems make the coordinator fault tolerant by replicating its decision with [consensus](#14_Designing_Data_Intensive_Applications/10_Consistency_and_Consensus). In interviews, say exactly where 2PC blocks.

```python
def two_pc(votes, coordinator_crashes_after_prepare=False):
    if not all(votes.values()):
        return {p: "aborted" for p in votes}
    if coordinator_crashes_after_prepare:
        return {p: "in doubt (holding locks)" for p in votes}
    return {p: "committed" for p in votes}           # decision logged first: the commit point
print(two_pc({"orders-db": True, "payments-db": True}))
print(two_pc({"orders-db": True, "payments-db": True}, coordinator_crashes_after_prepare=True))
# Output:
# {'orders-db': 'committed', 'payments-db': 'committed'}
# {'orders-db': 'in doubt (holding locks)', 'payments-db': 'in doubt (holding locks)'}
```

Two-phase commit makes a multi-node transaction atomic through irrevocable prepare votes and a logged decision, but participants block in doubt if the coordinator fails.

![Two-phase commit](/content/14_Designing_Data_Intensive_Applications/08_Transactions/diagrams/transactions-15-two-phase-commit.png)

*Source: [`diagrams/transactions.drawio`](/content/14_Designing_Data_Intensive_Applications/08_Transactions/diagrams/transactions.drawio), page 15.*

## XA transactions across different systems

Heterogeneous distributed transactions span technologies from different vendors, such as a Postgres database and an ActiveMQ broker, so that consuming a message and writing its result commit atomically. X/Open XA is the standard C API for this. A transaction manager, typically a library inside the application process (Narayana, Atomikos, or historically a Java EE server through JTA), drives 2PC across XA-capable resources. Postgres supports it through `PREPARE TRANSACTION` and MySQL through `XA START`/`XA PREPARE`.

XA has serious operational problems. The coordinator usually runs inside the application server, so if that server dies, its log may be lost and participants stay in doubt indefinitely, holding row locks that block other transactions. Postgres keeps such orphaned prepared transactions until an administrator resolves them with `COMMIT PREPARED` or `ROLLBACK PREPARED`, and they also block `VACUUM`. Many databases offer heuristic decisions that unilaterally commit or abort an in-doubt transaction, which breaks atomicity. XA is a lowest common denominator: it cannot detect deadlocks across systems and does not work with SSI. Most modern architectures avoid it and use the [transactional outbox](#09_System_Design_Interview/11_Message_Queues_and_Async_Processing/concepts/transactional-outbox) or log-based integration instead. In interviews, know why XA fell out of favor.

```sql
-- postgres
-- needs max_prepared_transactions > 0 on a real server; here we only show the statements:
SELECT 'BEGIN; UPDATE accounts SET cents = cents - 500 WHERE id = 1; PREPARE TRANSACTION ''tx-42'';'
UNION ALL SELECT 'COMMIT PREPARED ''tx-42'';   -- or ROLLBACK PREPARED, decided by the coordinator';
-- Output:
-- BEGIN; UPDATE accounts SET cents = cents - 500 WHERE id = 1; PREPARE TRANSACTION 'tx-42';
-- COMMIT PREPARED 'tx-42';   -- or ROLLBACK PREPARED, decided by the coordinator
```

XA runs two-phase commit across systems from different vendors, but in-doubt transactions hold locks when the coordinator fails, so modern designs usually avoid it.

![XA transactions across different systems](/content/14_Designing_Data_Intensive_Applications/08_Transactions/diagrams/transactions-16-xa-transactions-across-different-systems.png)

*Source: [`diagrams/transactions.drawio`](/content/14_Designing_Data_Intensive_Applications/08_Transactions/diagrams/transactions.drawio), page 16.*

## Database-internal distributed transactions

Distributed transactions inside one database system, where all participants run the same software, work much better than XA. The system can replicate the coordinator so its decision survives a crash, detect deadlocks across shards, cooperate with its own concurrency control, and avoid heuristic decisions. Spanner, CockroachDB, TiDB, YugabyteDB, FoundationDB and Vitess (in a more limited form) all provide transactions across shards this way, usually with 2PC whose coordinator and participants are each replicated by Paxos or Raft.

They still cost something. A cross-shard commit needs extra round trips; each shard's write is itself a consensus round; contention across shards causes aborts and retries; and cross-region deployments pay wide-area latency on every commit. Spanner uses TrueTime and a commit wait of a few milliseconds to order transactions globally (see [clocks with confidence intervals](#14_Designing_Data_Intensive_Applications/09_The_Trouble_with_Distributed_Systems/concepts/relying-on-synchronized-clocks)). CockroachDB uses hybrid logical clocks and transaction records with parallel commits to cut latency. In interviews, design so that most transactions touch one shard, by choosing a key that co-locates related data (Spanner interleaved tables, a tenant ID prefix), and treat cross-shard transactions as the expensive exception they are.

```text
                        XA (heterogeneous)            internal (Spanner, CockroachDB)
coordinator             app-server library, one log   replicated with Raft/Paxos
in-doubt on crash       blocks until manual fix       new leader finishes the commit
deadlock detection      none across systems           yes
isolation               lowest common denominator     serializable / strict serializable
cost                    2 round trips + fsyncs        2PC + consensus per shard, cross-region latency
```

Distributed transactions inside one database replicate the coordinator and integrate with concurrency control, so they work well, though cross-shard commits remain expensive.

![Database-internal distributed transactions](/content/14_Designing_Data_Intensive_Applications/08_Transactions/diagrams/transactions-17-database-internal-distributed-transactions.png)

*Source: [`diagrams/transactions.drawio`](/content/14_Designing_Data_Intensive_Applications/08_Transactions/diagrams/transactions.drawio), page 17.*

## Exactly-once message processing

A common reason for distributed transactions is processing a message exactly once: consume it from a broker, update a database, and acknowledge it, all atomically. With 2PC across the broker and the database, either both happen or neither does, so a crash leads to redelivery and the database change is rolled back. In practice, the same effect is usually achieved more cheaply without cross-system transactions.

The common patterns are these. Idempotent processing: record each processed message ID in the database in the same local transaction as the side effect, and skip IDs already seen, so redeliveries are harmless (effectively-once). Storing consumer offsets in the same database as the results, which Kafka Connect sinks and Flink do. Kafka transactions, which atomically write output records and consumer offsets within Kafka (`isolation.level=read_committed` consumers, `transactional.id` producers). The [transactional outbox](#09_System_Design_Interview/11_Message_Queues_and_Async_Processing/concepts/transactional-outbox) pattern for the opposite direction, database to broker. Exactly-once is always "exactly once within a boundary": side effects outside it, such as an email or a call to a payment API, need their own idempotency keys. [Stream processing fault tolerance](#14_Designing_Data_Intensive_Applications/12_Stream_Processing/concepts/idempotence-and-rebuilding-state) and the [end-to-end argument](#14_Designing_Data_Intensive_Applications/13_A_Philosophy_of_Streaming_Systems/concepts/the-end-to-end-argument) return to this.

```python
import sqlite3
db = sqlite3.connect(":memory:")
db.executescript("create table processed(msg_id text primary key); create table totals(k text primary key, n int);"
                 "insert into totals values ('orders', 0);")
def handle(msg_id):
    try:
        with db:                                    # dedupe record and side effect in one local transaction
            db.execute("insert into processed values (?)", (msg_id,))
            db.execute("update totals set n = n + 1 where k = 'orders'")
    except sqlite3.IntegrityError:
        pass                                        # duplicate delivery: already applied
for m in ["m1", "m2", "m1", "m3", "m2"]: handle(m)  # broker redelivers m1 and m2
print(db.execute("select n from totals").fetchone())
# Output:
# (3,)
```

Exactly-once processing is usually built from at-least-once delivery plus idempotent, deduplicated writes committed with the offset or message ID in one local transaction.

![Exactly-once message processing](/content/14_Designing_Data_Intensive_Applications/08_Transactions/diagrams/transactions-18-exactly-once-message-processing.png)

*Source: [`diagrams/transactions.drawio`](/content/14_Designing_Data_Intensive_Applications/08_Transactions/diagrams/transactions.drawio), page 18.*

## Summary: choosing isolation and transaction scope

Transactions let applications pretend that failures and concurrency do not exist, within limits. Atomicity makes retries safe, isolation hides concurrency, and durability keeps committed data. Weak isolation levels allow specific anomalies: read committed prevents dirty reads and writes; snapshot isolation also prevents read skew; lost updates need atomic writes, locks or automatic detection; and write skew and phantoms need serializable isolation, a constraint, or materialized conflicts. Serializability comes in three implementations: serial execution, two-phase locking and serializable snapshot isolation.

Across nodes, two-phase commit makes commits atomic but blocks when the coordinator fails. XA across vendors is fragile, while database-internal distributed transactions with replicated coordinators work well but cost latency. Exactly-once processing is usually built from idempotence instead. In interviews, name the anomaly your feature is exposed to, the isolation level that prevents it in your database, and the cost. "We use Postgres serializable for the approval flow and retry on serialization failure" is a complete, senior answer.

```text
anomaly           read committed   snapshot (PG RR)   serializable (SSI/2PL)
dirty read/write  prevented        prevented          prevented
read skew         possible         prevented          prevented
lost update       possible         PG: aborts          prevented
write skew        possible         possible           prevented
phantom-based     possible         possible           prevented
```

Name the anomaly a feature risks, choose the weakest isolation level or constraint that prevents it in your database, and keep transactions on one shard where possible.

![Summary: choosing isolation and transaction scope](/content/14_Designing_Data_Intensive_Applications/08_Transactions/diagrams/transactions-19-summary-choosing-isolation-and-transaction-scope.png)

*Source: [`diagrams/transactions.drawio`](/content/14_Designing_Data_Intensive_Applications/08_Transactions/diagrams/transactions.drawio), page 19.*
