# Replication

## Single-leader replication

Replication keeps a copy of the same data on several machines, called replicas, to tolerate machine failure, put data closer to users and spread read load. The hard part is keeping copies in sync as data changes. The most common approach is single-leader replication, also called primary-replica or active-passive. One replica is the leader and accepts all writes. It records each change in a replication log and streams it to followers (read replicas), which apply the changes in the same order. Clients may read from the leader or from any follower.

Postgres streaming replication, MySQL replication, SQL Server Always On, MongoDB replica sets, Kafka partition replicas and etcd's Raft log all follow this pattern. It is simple to reason about because there is one order of writes and no write conflicts. The costs are that every write goes through one node, which limits write throughput and adds latency for distant clients, and that the leader is a single point of failure until a failover promotes a follower. Interviewers expect you to discuss the replication mode, lag, and what happens when the leader dies; the following cards cover each.

```python
leader_log, followers = [], {"f1": [], "f2": []}
def write(op):
    leader_log.append(op)                    # the leader orders every write
def replicate():
    for log in followers.values():
        log.extend(leader_log[len(log):])    # each follower applies what it is missing, in order
write("set x=1"); write("set y=2"); replicate(); write("set x=3")
print(followers["f1"], len(leader_log))
# Output:
# ['set x=1', 'set y=2'] 3
```

Single-leader replication sends every write through one leader that streams an ordered change log to followers, which keeps things simple but caps writes at one node.

![Single-leader replication](/content/14_Designing_Data_Intensive_Applications/06_Replication/diagrams/replication-1-single-leader-replication.png)

*Source: [`diagrams/replication.drawio`](/content/14_Designing_Data_Intensive_Applications/06_Replication/diagrams/replication.drawio), page 1.*

## Synchronous versus asynchronous replication

With synchronous replication, the leader waits until a follower confirms it has received a write before acknowledging the client. The write is then on at least two machines, so a leader crash loses nothing. But if that follower is slow or down, every write blocks. With asynchronous replication, the leader acknowledges immediately and ships the change in the background, which keeps writes fast but means a leader crash can lose the last few acknowledged writes.

Real systems pick a middle ground. "Semi-synchronous" setups wait for one follower and replicate asynchronously to the rest; if the synchronous follower fails, another is promoted to synchronous. Postgres controls this with `synchronous_standby_names` (for example `ANY 1 (s1, s2)`) and `synchronous_commit` (`on`, `remote_write`, `remote_apply`). MySQL has a semi-sync plugin; MongoDB uses write concern `w: "majority"`; Kafka uses `acks=all` with `min.insync.replicas`. Fully asynchronous replication is common when there are many followers or they are far away. In interviews, connect the choice to RPO: synchronous to one standby gives RPO zero for single failures at the cost of write latency.

```text
mode              ack after                          leader crash loses   slow follower
synchronous       ≥1 follower has it                 nothing              blocks writes
semi-sync         1 follower (others async)          nothing (usually)    swap sync follower
asynchronous      leader's local write               last ms–s of writes  no effect on writes
```

Synchronous replication trades write latency and availability for no data loss; asynchronous trades possible loss of recent writes for speed.

![Synchronous versus asynchronous replication](/content/14_Designing_Data_Intensive_Applications/06_Replication/diagrams/replication-2-synchronous-versus-asynchronous-replication.png)

*Source: [`diagrams/replication.drawio`](/content/14_Designing_Data_Intensive_Applications/06_Replication/diagrams/replication.drawio), page 2.*

## Setting up new followers

You often need a new follower, to replace a failed node or add read capacity, and you cannot simply copy the leader's data files while writes continue, because the copy would be inconsistent. The standard procedure is to take a consistent snapshot of the leader without locking it, copy the snapshot to the new node, then have the follower request every change since the snapshot's exact position in the replication log and apply them until it has caught up.

Concrete tools: Postgres uses `pg_basebackup`, which streams a consistent base backup and records the starting WAL position (LSN); the new standby then streams WAL from there. MySQL uses Percona XtraBackup or the clone plugin and starts from the recorded binlog position or GTID set. In managed services, creating a read replica does the same thing from storage snapshots. Snapshots of large databases take hours, so the leader must keep the WAL needed by the new follower; Postgres replication slots do this, but an abandoned slot can retain WAL until the leader's disk fills up. Interviewers like candidates who mention that last operational trap.

```sh
# Postgres: clone a standby from the primary, recording where to start streaming.
pg_basebackup -h primary.internal -U replicator -D /var/lib/postgresql/17/main \
  --wal-method=stream --write-recovery-conf --slot=standby3 --create-slot
# Then start Postgres: it streams WAL from the slot's LSN until caught up.
```

Add a follower by copying a consistent snapshot tagged with a log position, then streaming every change after that position.

![Setting up new followers](/content/14_Designing_Data_Intensive_Applications/06_Replication/diagrams/replication-3-setting-up-new-followers.png)

*Source: [`diagrams/replication.drawio`](/content/14_Designing_Data_Intensive_Applications/06_Replication/diagrams/replication.drawio), page 3.*

## Follower failure: catch-up recovery

Each follower records on disk the position in the leader's log up to which it has applied changes: the LSN in Postgres, a GTID set or binlog coordinates in MySQL, an offset in Kafka. If a follower crashes or is cut off, it restarts, reads its last applied position, and asks the leader for everything after it. Once it has applied the backlog, it is back in sync. This is catch-up recovery, and it needs no human intervention as long as the leader still has the log from that position.

The risk is the gap growing too large. If the follower is down long enough, the leader may have discarded the needed log segments (Postgres `max_wal_size` without a slot, MySQL binlog expiry), and the follower must be rebuilt from a new snapshot. If the leader keeps the log for the follower (a replication slot), the leader's disk can fill instead. Followers that rejoin Kafka's in-sync replica set only after catching up illustrate the same idea. In interviews, mention monitoring replication lag in bytes and seconds, and alerting before the retention limit is reached.

```python
leader = [f"op{i}" for i in range(1, 11)]          # log positions 1..10
retained_from = 4                                   # older segments already recycled
def catch_up(applied_upto):
    if applied_upto + 1 < retained_from:
        return "too far behind: rebuild from snapshot"
    return leader[applied_upto:]                    # stream the missing suffix
print(catch_up(7)); print(catch_up(1))
# Output:
# ['op8', 'op9', 'op10']
# too far behind: rebuild from snapshot
```

A recovering follower resumes from its last applied log position, unless the leader has already discarded that part of the log.

![Follower failure: catch-up recovery](/content/14_Designing_Data_Intensive_Applications/06_Replication/diagrams/replication-4-follower-failure-catch-up-recovery.png)

*Source: [`diagrams/replication.drawio`](/content/14_Designing_Data_Intensive_Applications/06_Replication/diagrams/replication.drawio), page 4.*

## Leader failure: failover

When the leader fails, a follower must be promoted, clients must send writes to the new leader, and the other followers must replicate from it. This is failover. Automatic failover has three steps: detect the failure, usually by a timeout on heartbeats; choose the new leader, ideally the most up-to-date follower and agreed through [consensus](#14_Designing_Data_Intensive_Applications/10_Consistency_and_Consensus/concepts/consensus-and-its-equivalent-problems); and reconfigure clients and the old leader so that, if it returns, it becomes a follower. Tools include Patroni (Postgres with etcd), Orchestrator (MySQL), MongoDB's built-in elections and managed services such as RDS Multi-AZ.

Failover is full of hazards. With asynchronous replication, the new leader may lack the old leader's last writes; discarding them can break consistency with other systems. Discarded writes are especially dangerous when other systems already saw them: if the new leader hands out an auto-increment ID again, a cache, search index or payment provider may still hold the old record under that same ID. Two nodes may both believe they are leader (split brain) unless the old one is fenced. The timeout is a trade-off: too short causes needless failovers during load spikes, too long prolongs outages. In interviews, walk through detection, election, reconfiguration, fencing and what happens to unreplicated writes.

```python
followers = {"f1": 9_812, "f2": 9_840, "f3": 9_790}   # last applied log position (LSN)
leader_last = 9_845                                    # leader crashed here; async replication
new_leader = max(followers, key=followers.get)
print(new_leader, "promoted; writes lost:", leader_last - followers[new_leader])
# Output:
# f2 promoted; writes lost: 5
```

Failover detects a dead leader, promotes the most up-to-date follower and redirects clients, but risks lost writes, split brain and badly tuned timeouts.

![Leader failure: failover](/content/14_Designing_Data_Intensive_Applications/06_Replication/diagrams/replication-5-leader-failure-failover.png)

*Source: [`diagrams/replication.drawio`](/content/14_Designing_Data_Intensive_Applications/06_Replication/diagrams/replication.drawio), page 5.*

## Implementing replication logs

There are several ways for a leader to describe changes to followers. Statement-based replication sends the SQL statements themselves. It is compact but breaks with nondeterminism: `NOW()`, `RAND()`, auto-increment values that depend on execution order, triggers and stored procedures can produce different results on each replica. MySQL used it before 5.1 and still supports it, but its default since 5.7.7 is row-based.

Write-ahead log shipping sends the storage engine's own log, the exact bytes changed in data pages. Postgres streaming replication works this way. It is exact, but it couples replicas to the leader's storage format and usually its version, so mixed-version clusters and zero-downtime major upgrades are hard. Logical (row-based) replication sends a description of each row change: inserted row values, the key and new values of an updated row, the key of a deleted row. It is independent of storage format, so replicas can run different versions, and external systems can consume it; this is the basis of [change data capture](#14_Designing_Data_Intensive_Applications/12_Stream_Processing/concepts/change-data-capture). Examples are MySQL's row-based binlog and Postgres logical decoding with publications and subscriptions. In interviews, mention that Postgres major-version upgrades often use logical replication to avoid downtime.

```python
import random
random.seed(3)
statement = "UPDATE coupons SET code = random_code()"
def apply_statement(): return random.randint(1000, 9999)    # re-executed on each replica
leader_val, follower_val = apply_statement(), apply_statement()
row_change = {"table": "coupons", "id": 5, "code": leader_val}  # logical: ship the result
print(leader_val == follower_val, row_change["code"] == leader_val)
# Output:
# False True
```

Statement-based replication breaks on nondeterminism, WAL shipping ties replicas to one storage format, and logical row-based logs are exact and version-independent.

![Implementing replication logs](/content/14_Designing_Data_Intensive_Applications/06_Replication/diagrams/replication-6-implementing-replication-logs.png)

*Source: [`diagrams/replication.drawio`](/content/14_Designing_Data_Intensive_Applications/06_Replication/diagrams/replication.drawio), page 6.*

## Reading your own writes

With asynchronous followers, reads from a follower may see stale data, a problem called replication lag. Lag is usually milliseconds but can grow to seconds or minutes under load or network trouble. The most visible symptom: a user submits a change, the page reloads from a lagging follower, and their change appears to have vanished. Read-after-write consistency, also called read-your-writes, guarantees that a user always sees their own updates. It promises nothing about other users' updates.

Ways to provide it: read data the user may have modified from the leader, for example their own profile; for a short window after any write (such as one minute) route that user's reads to the leader; or have the client remember the log position (LSN or timestamp) of its last write and only read from a follower that has applied at least that position, waiting or redirecting otherwise. Cross-device consistency is harder, because the phone does not know what the laptop wrote, so the position must be stored server-side and requests from one user routed consistently. Postgres exposes `pg_last_wal_replay_lsn()` on standbys, and MongoDB causal consistency sessions automate the token approach. See also [read-after-write consistency](#09_System_Design_Interview/09_Consistency_and_Replication/concepts/read-after-write-consistency).

```python
replicas = {"leader": 120, "r1": 118, "r2": 121}       # applied log position on each node
def read_after(my_last_write_lsn):
    ok = [n for n, lsn in replicas.items() if n != "leader" and lsn >= my_last_write_lsn]
    return ok[0] if ok else "leader"
print(read_after(119), read_after(125))
# Output:
# r2 leader
```

Read-your-writes guarantees users see their own updates, by reading from the leader or from a replica that has applied the user's last write position.

![Reading your own writes](/content/14_Designing_Data_Intensive_Applications/06_Replication/diagrams/replication-7-reading-your-own-writes.png)

*Source: [`diagrams/replication.drawio`](/content/14_Designing_Data_Intensive_Applications/06_Replication/diagrams/replication.drawio), page 7.*

## Monotonic reads and consistent prefix reads

Monotonic reads prevent time from going backwards for one user. If a user's first query hits an up-to-date replica and the next hits a lagging one, they can see an order's status change to "shipped" and then revert to "processing". The guarantee is weaker than strong consistency but stronger than eventual consistency: once you have seen some data, later reads will not show an older state. The simple implementation is to route each user to the same replica, for example by hashing the user ID, and to fail over to another replica only if it is at least as far ahead.

Consistent prefix reads guarantee that if writes happen in a certain order, readers see them in that order: never a refund before the payment it reverses. This mainly breaks in sharded databases, where different shards replicate independently, so causally related writes on two shards can become visible out of order. Fixes include keeping causally related writes in one shard, or tracking causal dependencies explicitly (see [detecting concurrent writes](#14_Designing_Data_Intensive_Applications/06_Replication/concepts/detecting-concurrent-writes-and-version-vectors)). The general lesson for replication lag is to decide what guarantee the application needs and not pretend asynchronous replication is synchronous. Transactions and [linearizability](#14_Designing_Data_Intensive_Applications/10_Consistency_and_Consensus/concepts/linearizability) remove these anomalies at a cost.

```python
import zlib
replicas = ["r1", "r2", "r3"]
def replica_for(user):                              # sticky routing gives monotonic reads
    return replicas[zlib.crc32(user.encode()) % len(replicas)]
print([replica_for("user-17") for _ in range(3)], replica_for("user-18"))
# Output:
# ['r2', 'r2', 'r2'] r3
```

Monotonic reads stop a user from seeing data go backwards, consistent prefix reads keep causally ordered writes in order, and both are cheap fixes for specific lag anomalies.

![Monotonic reads and consistent prefix reads](/content/14_Designing_Data_Intensive_Applications/06_Replication/diagrams/replication-8-monotonic-reads-and-consistent-prefix-reads.png)

*Source: [`diagrams/replication.drawio`](/content/14_Designing_Data_Intensive_Applications/06_Replication/diagrams/replication.drawio), page 8.*

## Multi-leader replication and geographic distribution

Multi-leader (active-active) replication allows more than one node to accept writes. Each leader replicates its writes to the others asynchronously. The main use is multi-region operation: one leader per region, so writes are acknowledged locally with low latency, and a region can keep accepting writes if inter-region links fail. Examples include MySQL group replication in multi-primary mode or Tungsten, BDR/pgEdge for Postgres, Cassandra-like systems across data centers, and DynamoDB global tables.

The big cost is write conflicts: two regions can modify the same record concurrently, and neither knows until replication delivers the other change (see [conflicting writes](#14_Designing_Data_Intensive_Applications/06_Replication/concepts/conflict-avoidance-and-last-write-wins)). Topology also matters. In a circular or star topology, each write passes through intermediate nodes, tagged with the IDs of nodes it has visited to prevent loops, and one failed node can break the flow. All-to-all topology is more robust, but messages can arrive out of order, so an update may reach a node before the insert it depends on; version vectors are needed to order them. Many teams avoid multi-leader inside one region because auto-increment keys, triggers and integrity constraints become fragile. In interviews, justify multi-leader by latency or regional autonomy, and explain how conflicts are resolved.

```text
circular:   A → B → C → A        one dead node breaks the ring
star:       B ← A → C (hub A)    hub is a bottleneck / SPOF
all-to-all: A ↔ B ↔ C ↔ A        robust, but updates can overtake inserts
```

Multi-leader replication gives local writes in each region and tolerance of inter-region outages, at the price of write conflicts and topology hazards.

![Multi-leader replication and geographic distribution](/content/14_Designing_Data_Intensive_Applications/06_Replication/diagrams/replication-9-multi-leader-replication-and-geographic.png)

*Source: [`diagrams/replication.drawio`](/content/14_Designing_Data_Intensive_Applications/06_Replication/diagrams/replication.drawio), page 9.*

## Sync engines and local-first software

A phone app or browser tab that keeps working offline is, in effect, a leader with its own local database. It accepts writes while disconnected and syncs them later, which makes it multi-leader replication with very long lag. Real-time collaborative editors (Google Docs, Figma, Notion) are the same problem with lag measured in milliseconds: every user edits a local copy and changes are merged. Sync engines package this: Firebase/Firestore offline persistence, CouchDB/PouchDB replication, Replicache and Zero, ElectricSQL (Postgres to SQLite), and the CRDT libraries Automerge and Yjs.

Local-first software goes further: the local copy is the primary copy, the app works without the server, and the cloud is a sync and backup service. The benefits are instant UI response (no spinner per action), offline support, and users owning their data. The costs are conflict resolution on every data type, schema migrations on millions of client databases you do not control, storage limits in browsers, and authorization that is harder to enforce when clients hold data. In interviews, recognize "offline mode" or "collaborative editing" as a multi-leader replication problem, and name CRDTs or operational transformation as the merge strategy.

```python
server = {"title": "Plan"}
phone_pending = [("title", "Plan v2")]              # edits made while offline
laptop_pending = [("owner", "ops-team")]
for k, v in phone_pending + laptop_pending:         # both sync when they reconnect
    server[k] = v
print(server)
# Output:
# {'title': 'Plan v2', 'owner': 'ops-team'}
```

Offline-capable and collaborative apps are multi-leader replication with each device as a leader, and sync engines handle storage, sync and merging for them.

![Sync engines and local-first software](/content/14_Designing_Data_Intensive_Applications/06_Replication/diagrams/replication-10-sync-engines-and-local-first-software.png)

*Source: [`diagrams/replication.drawio`](/content/14_Designing_Data_Intensive_Applications/06_Replication/diagrams/replication.drawio), page 10.*

## Conflict avoidance and last write wins

The simplest way to handle write conflicts is to avoid them: route all writes for a given record to the same leader, such as a user's home region. For that record the system behaves like single-leader replication. It breaks when the home leader fails or the user moves and the routing changes, so conflicts can still occur during the switch.

When conflicts do happen, the replicas must converge to the same final value. Last write wins (LWW) attaches a timestamp to each write and keeps the one with the highest timestamp, discarding the rest. Cassandra and ScyllaDB use LWW per column, DynamoDB global tables use it per item, and Redis Enterprise CRDB uses it for plain strings. LWW is easy, but it silently loses data: concurrent writes that were all acknowledged are dropped except one. With clock skew (see [unreliable clocks](#14_Designing_Data_Intensive_Applications/09_The_Trouble_with_Distributed_Systems/concepts/time-of-day-versus-monotonic-clocks)), a write that happened later can lose to an earlier one stamped by a fast clock. LWW is acceptable only when losing concurrent updates is fine, for example a cache, or when every key is written once (use a UUID key and never update). In interviews, say exactly what LWW drops.

```python
def lww(*writes):                                   # (timestamp_ms, node, value)
    return max(writes)[2]
a = (1_700_000_000_500, "eu", "shipped")            # EU node clock is 2 s fast
b = (1_700_000_000_480, "us", "cancelled")          # actually happened 1.98 s later
print(lww(a, b))
# Output:
# shipped
```

Avoid conflicts by routing each record's writes to one leader; if you use last write wins, accept that it silently discards concurrent writes and is skewed by clocks.

![Conflict avoidance and last write wins](/content/14_Designing_Data_Intensive_Applications/06_Replication/diagrams/replication-11-conflict-avoidance-and-last-write-wins.png)

*Source: [`diagrams/replication.drawio`](/content/14_Designing_Data_Intensive_Applications/06_Replication/diagrams/replication.drawio), page 11.*

## Manual, automatic and CRDT conflict resolution

Instead of discarding writes, a system can keep all conflicting versions, called siblings, and let someone merge them. With manual resolution, the database returns every version on read and the application or user decides: CouchDB stores conflicting revisions and lets the app pick, and Git asks you to resolve merge conflicts. This loses nothing but pushes complexity onto every reader.

Automatic resolution merges by rules. Domain-specific rules handle simple cases: a shopping cart takes the union of items, and a counter adds increments. Conflict-free replicated data types (CRDTs) generalize this. They are data structures (counters, sets, maps, lists, text) with a merge function that is commutative, associative and idempotent, so replicas converge regardless of the order in which they receive updates. Riak, Redis Enterprise, Automerge, Yjs and Azure Cosmos DB use them. Operational transformation (OT), used by Google Docs, transforms concurrent edit operations against each other through a central server. CRDTs need metadata, such as tombstones for removed elements and per-replica counters, which can grow. In an interview, name a specific CRDT: a G-counter for likes, an OR-set for a cart, or a sequence CRDT for text.

```python
def merge_gcounter(a, b):                           # G-counter: per-replica counts, merge = max
    return {r: max(a.get(r, 0), b.get(r, 0)) for r in a.keys() | b.keys()}
eu = {"eu": 5, "us": 2}
us = {"eu": 3, "us": 4}
merged = merge_gcounter(eu, us)
print(sum(merged.values()), merge_gcounter(merged, eu) == merged)   # converges; idempotent
# Output:
# 9 True
```

Keep conflicting versions for manual merge, or use domain rules and CRDTs whose merge functions guarantee convergence without losing concurrent updates.

![Manual, automatic and CRDT conflict resolution](/content/14_Designing_Data_Intensive_Applications/06_Replication/diagrams/replication-12-manual-automatic-and-crdt-conflict-resolution.png)

*Source: [`diagrams/replication.drawio`](/content/14_Designing_Data_Intensive_Applications/06_Replication/diagrams/replication.drawio), page 12.*

## Leaderless replication

In leaderless replication, any replica accepts writes, and the client (or a coordinator node acting for it) sends each write to several replicas in parallel. Amazon's Dynamo paper popularized the design, and Cassandra, ScyllaDB and Riak follow it; DynamoDB, despite the name, uses leader-based replication internally. With n replicas, a write succeeds once w replicas acknowledge it, so a node being down does not block writes and there is no failover.

A replica that was down misses writes, so leaderless systems have repair mechanisms. Read repair: a client reading from several replicas notices stale responses and writes the newer value back. Hinted handoff: when a target replica is unreachable, another node stores the write as a "hint" and forwards it when the replica returns. Anti-entropy: a background process compares replicas, using Merkle trees to find differing ranges cheaply, and copies missing data; Cassandra runs this as `nodetool repair`. Read repair only fixes data that is read, so anti-entropy is essential for rarely read keys, and Cassandra requires running repair within `gc_grace_seconds` (10 days by default), or deleted data can reappear. In interviews, list all three mechanisms and the deleted-data resurrection risk.

```python
replicas = {"A": ("v2", 2), "B": ("v1", 1), "C": ("v2", 2)}   # B missed a write while down
def read_with_repair(keys):
    answers = {k: replicas[k] for k in keys}
    newest = max(answers.values(), key=lambda v: v[1])
    for k, v in answers.items():
        if v != newest: replicas[k] = newest                   # read repair
    return newest[0]
print(read_with_repair(["A", "B"]), replicas["B"])
# Output:
# v2 ('v2', 2)
```

Leaderless replication writes to several replicas directly and relies on read repair, hinted handoff and anti-entropy to bring missed writes to every replica.

![Leaderless replication](/content/14_Designing_Data_Intensive_Applications/06_Replication/diagrams/replication-13-leaderless-replication.png)

*Source: [`diagrams/replication.drawio`](/content/14_Designing_Data_Intensive_Applications/06_Replication/diagrams/replication.drawio), page 13.*

## Quorums for reading and writing

With n replicas, a write must be acknowledged by w replicas and a read must query r replicas. If w + r > n, the set of replicas written and the set read must overlap in at least one node, so a read sees at least one copy of the latest successful write and picks it by version number. A common configuration is n = 3, w = 2, r = 2. Such reads and writes are quorum operations. Cassandra's `QUORUM` consistency level, or `LOCAL_QUORUM` within one data center, does this; `ONE` gives r = 1 or w = 1 for lower latency without the overlap.

The parameters trade latency and availability against freshness. With n = 3 and w = r = 2, the system tolerates one unavailable node for both reads and writes. With n = 5 and w = r = 3, it tolerates two. Setting w = n makes writes fragile, since one down node blocks them; setting r = 1 makes reads fast but possibly stale. Requests go to all n replicas in parallel and complete as soon as w or r respond, so a slow node does not slow the operation. In interviews, state the overlap formula and what it does not guarantee, which the [next card](#14_Designing_Data_Intensive_Applications/06_Replication/concepts/limits-of-quorum-consistency) covers.

```python
import itertools
def always_overlaps(n, w, r):
    nodes = range(n)
    return all(set(W) & set(R) for W in itertools.combinations(nodes, w) for R in itertools.combinations(nodes, r))
for n, w, r in [(3, 2, 2), (3, 1, 2), (5, 3, 3), (5, 2, 3)]:
    print(f"n={n} w={w} r={r}: w+r>n={w + r > n}, overlap guaranteed={always_overlaps(n, w, r)}")
# Output:
# n=3 w=2 r=2: w+r>n=True, overlap guaranteed=True
# n=3 w=1 r=2: w+r>n=False, overlap guaranteed=False
# n=5 w=3 r=3: w+r>n=True, overlap guaranteed=True
# n=5 w=2 r=3: w+r>n=False, overlap guaranteed=False
```

Quorums with w + r > n make read and write sets overlap, so a read normally sees the latest write while tolerating n − w and n − r unavailable nodes.

![Quorums for reading and writing](/content/14_Designing_Data_Intensive_Applications/06_Replication/diagrams/replication-14-quorums-for-reading-and-writing.png)

*Source: [`diagrams/replication.drawio`](/content/14_Designing_Data_Intensive_Applications/06_Replication/diagrams/replication.drawio), page 14.*

## Limits of quorum consistency

Even with w + r > n, leaderless systems can return stale values. Edge cases include sloppy quorums, where writes land on substitute nodes outside the key's home replicas, so overlap is not guaranteed (Riak supports them; Cassandra does not use them for consistency levels). Concurrent writes resolved by last write wins can lose one of them. A write that is concurrent with a read may be visible on some replicas but not others. A write that succeeded on fewer than w nodes is reported as failed but is not rolled back, so later reads may or may not see it. A node holding a new value may fail and be restored from an older replica, dropping below w copies. Clock skew can also reorder timestamped writes.

So quorums are not linearizable by default: one reader can see a new value and a later reader the old one. Stronger guarantees need extra work, such as synchronous read repair before returning, or consensus (Cassandra's lightweight transactions use Paxos). Monitoring staleness is also harder than with a leader. There is no single log position to compare, so you measure indirectly: rates of read repair and hinted handoff, pending hints, and repair progress; probabilistically bounded staleness (PBS) models estimate staleness from these. In interviews, call quorum reads "usually fresh" and name two cases where they are not.

```python
# w + r > n, yet a reader sees an old value: the write is still in flight to replica C.
n, w, r = 3, 2, 2
replica = {"A": 1, "B": 1, "C": 1}
replica["A"] = 2                                  # write v2 reached A only so far
read_1 = max(replica["A"], replica["B"])          # reader 1 asks A, B → 2
read_2 = max(replica["B"], replica["C"])          # reader 2, later, asks B, C → 1
print(read_1, read_2)
# Output:
# 2 1
```

Quorum overlap does not give linearizability: in-flight writes, partial failures, sloppy quorums and last write wins can all expose stale or inconsistent reads.

![Limits of quorum consistency](/content/14_Designing_Data_Intensive_Applications/06_Replication/diagrams/replication-15-limits-of-quorum-consistency.png)

*Source: [`diagrams/replication.drawio`](/content/14_Designing_Data_Intensive_Applications/06_Replication/diagrams/replication.drawio), page 15.*

## Leaderless performance and multi-region operation

Leaderless systems handle slow or failed nodes gracefully. A request completes when the fastest w or r of n replicas respond, so one slow node, a GC pause or a disk hiccup, hides behind the others, and no failover is needed when a node dies. Single-leader systems are vulnerable to a slow leader, since every write waits for it, and failover takes seconds to minutes. On the other hand, single-leader systems can offer strong guarantees and simple ordering cheaply, while leaderless systems need conflict resolution and repair. Under a network partition, leaderless clients can keep writing to whatever replicas they reach if the quorum rules allow it.

Leaderless designs extend naturally to several regions. Cassandra lets you set a replication factor per data center (`NetworkTopologyStrategy`, for example `{'us-east': 3, 'eu-west': 3}`) and use `LOCAL_QUORUM`, so a write waits only for nearby replicas and travels to other regions asynchronously. That gives low latency and regional fault tolerance, at the cost of cross-region staleness and conflicts resolved by last write wins. `EACH_QUORUM` waits for a quorum in every region and is correspondingly slower. In interviews, show that you know where the latency goes: a cross-region round trip is 70–150 ms, so anything that waits for another continent on every write will feel slow.

```text
consistency level   waits for                            latency     survives
LOCAL_ONE           1 replica in local DC                lowest      2 of 3 local replicas down
LOCAL_QUORUM        2 of 3 in local DC                   low         1 local replica down
EACH_QUORUM         2 of 3 in every DC                   cross-region  1 replica per DC down
ALL                 every replica everywhere             highest     nothing down
```

Leaderless replication tolerates slow and failed nodes without failover and spans regions with local quorums, but gives up the simple ordering a leader provides.

![Leaderless performance and multi-region operation](/content/14_Designing_Data_Intensive_Applications/06_Replication/diagrams/replication-16-leaderless-performance-and-multi-region.png)

*Source: [`diagrams/replication.drawio`](/content/14_Designing_Data_Intensive_Applications/06_Replication/diagrams/replication.drawio), page 16.*

## Detecting concurrent writes and version vectors

Two operations are concurrent if neither knew about the other when it happened; otherwise one happened before the other, because it saw the other's result or followed from it. Concurrency is about knowledge, not clock time. A system must keep both values of truly concurrent writes, or merge them, but may simply overwrite when one write happened before the other. To tell the difference, a single-replica store can keep a version number per key: a client reads a value with its version, and when it writes it sends back the version it based the write on. The server overwrites everything at or below that version and keeps higher versions as siblings.

With several replicas, each replica keeps its own counter, and the collection of counters is a version vector. Version vectors are passed to clients on read and returned on write. Comparing two vectors tells you whether one dominates the other, meaning every entry is greater than or equal, so it happened after, or whether they are concurrent, meaning each has an entry larger than the other's. Riak uses dotted version vectors for this. Version vectors are related to, but not the same as, [vector clocks](#14_Designing_Data_Intensive_Applications/10_Consistency_and_Consensus/concepts/logical-clocks-lamport-and-hybrid) used for ordering events. In interviews, the useful sentence is: "a version vector lets the database distinguish an overwrite from a concurrent update, so it can keep siblings instead of losing data."

```python
def compare(a, b):
    keys = a.keys() | b.keys()
    ge = all(a.get(k, 0) >= b.get(k, 0) for k in keys)
    le = all(a.get(k, 0) <= b.get(k, 0) for k in keys)
    return "equal" if ge and le else "a after b" if ge else "b after a" if le else "concurrent"
print(compare({"n1": 2, "n2": 1}, {"n1": 1, "n2": 1}))
print(compare({"n1": 2, "n2": 0}, {"n1": 1, "n2": 1}))
merged = {k: max(v) for k, v in {"n1": (2, 1), "n2": (0, 1)}.items()}
print(merged)
# Output:
# a after b
# concurrent
# {'n1': 2, 'n2': 1}
```

Concurrency means neither write knew of the other, and version vectors detect it by comparing per-replica counters so replicas keep siblings instead of overwriting.

![Detecting concurrent writes and version vectors](/content/14_Designing_Data_Intensive_Applications/06_Replication/diagrams/replication-17-detecting-concurrent-writes-and-version-vectors.png)

*Source: [`diagrams/replication.drawio`](/content/14_Designing_Data_Intensive_Applications/06_Replication/diagrams/replication.drawio), page 17.*

## Summary: choosing a replication approach

Replication serves fault tolerance, read scaling and lower latency. Single-leader replication is simplest: one write order, no conflicts, followers that may lag. Choose synchronous or asynchronous replication based on how much data loss is acceptable, and plan failover carefully, because detection, promotion, fencing and unreplicated writes are where outages become incidents. Logical replication logs decouple replicas from storage formats and feed CDC. Replication lag needs explicit guarantees: read-your-writes, monotonic reads and consistent prefix reads.

Multi-leader replication gives local writes in many regions and offline clients, and leaderless replication tolerates failures without failover. Both must handle concurrent writes. Last write wins is simple but loses data, version vectors detect concurrency, and CRDTs merge it automatically. Quorums with w + r > n give fresh reads in normal operation but not linearizability. In an interview, pick the approach from requirements: write location, acceptable staleness, acceptable data loss and how conflicts will be resolved. [Sharding](#14_Designing_Data_Intensive_Applications/07_Sharding) is the next layer, usually combined with replication.

```text
need                                         approach
simple, strong-ish, one region               single leader + sync standby + async replicas
writes in several regions / offline clients  multi-leader + CRDT/merge rules
high availability, tolerate slow nodes       leaderless quorums + repair
no lost writes on leader crash               synchronous (or semi-sync) replication
```

Choose single-leader, multi-leader or leaderless replication from where writes happen and how much staleness, loss and conflict handling you can accept.

![Summary: choosing a replication approach](/content/14_Designing_Data_Intensive_Applications/06_Replication/diagrams/replication-18-summary-choosing-a-replication-approach.png)

*Source: [`diagrams/replication.drawio`](/content/14_Designing_Data_Intensive_Applications/06_Replication/diagrams/replication.drawio), page 18.*
