# Consistency and Consensus

## Linearizability

Linearizability, also called atomic consistency, strong consistency or external consistency, makes a replicated system behave as if there were a single copy of the data and every operation took effect atomically at one instant between its start and its end. As soon as any client's read returns a new value, every later read by any client must return that value or a newer one; the value can never flip back. It is a recency guarantee on single objects (one key or register) and is what people usually mean by "strongly consistent".

You can check a history of operations for linearizability: each operation must appear to take effect at a single point within its real-time interval, and those points must form a valid sequential history (each read returns the latest preceding write). If client A's read returns the new value and finishes before client B's read starts, B must also see the new value. Tools such as Jepsen's Knossos and Porcupine check recorded histories this way. Linearizability is easy to state and expensive to provide, which the following cards explain. In interviews, define it as "behaves like one copy, and once a new value is visible to anyone it is visible to everyone".

```python
# Two readers on different replicas, one write of x from 0 to 1 that takes effect at t=5.
history = [("A", "read", 0, 4), ("A", "read", 1, 6), ("B", "read", 0, 7)]   # (client, op, value, end time)
latest_seen = 0
for client, op, value, t in sorted(history, key=lambda h: h[3]):
    if value < latest_seen:
        print(f"not linearizable: {client} read {value} at t={t} after someone saw {latest_seen}")
    latest_seen = max(latest_seen, value)
# Output:
# not linearizable: B read 0 at t=7 after someone saw 1
```

Linearizability makes a replicated object behave like a single copy whose operations take effect atomically in real-time order, so no reader ever sees an older value after a newer one is visible.

![Linearizability](/content/14_Designing_Data_Intensive_Applications/10_Consistency_and_Consensus/diagrams/consensus-1-linearizability.png)

*Source: [`diagrams/consensus.drawio`](/content/14_Designing_Data_Intensive_Applications/10_Consistency_and_Consensus/diagrams/consensus.drawio), page 1.*

## Linearizability versus serializability

The two words sound alike and are often confused, but they are different guarantees. Serializability is an isolation property of transactions that touch several objects: concurrent transactions behave as if executed in some serial order, but that order need not match real time. A transaction that committed earlier may appear later in the serial order. Linearizability is a recency guarantee on reads and writes of a single object, with no notion of grouping several operations into transactions.

A system can provide both, which is called strict serializability or strong one-copy serializability: transactions appear in a serial order consistent with real time. Spanner, FoundationDB, and CockroachDB for single-key operations, approximately, provide it. Two-phase locking and actual serial execution are typically strictly serializable. Serializable snapshot isolation is not linearizable by design, because reads come from a consistent snapshot that may miss writes that committed after the snapshot was taken. In interviews, use precise words: "serializable" is about transactions and anomalies, "linearizable" is about recency of a single object across replicas.

```text
                  scope                 real-time order?   typical implementation
serializable      multi-object tx       no                 SSI, 2PL, serial execution
linearizable      single object         yes                single leader reads, consensus
strict serializ.  multi-object tx       yes                Spanner (TrueTime), 2PL on one node
```

Serializability orders transactions in some serial order, linearizability guarantees real-time recency for single objects, and strict serializability provides both.

![Linearizability versus serializability](/content/14_Designing_Data_Intensive_Applications/10_Consistency_and_Consensus/diagrams/consensus-2-linearizability-versus-serializability.png)

*Source: [`diagrams/consensus.drawio`](/content/14_Designing_Data_Intensive_Applications/10_Consistency_and_Consensus/diagrams/consensus.drawio), page 2.*

## Relying on linearizability: locks, leaders and uniqueness

Some problems need linearizability. Leader election is one: the leader lock must be linearizable, so all nodes agree who holds it; otherwise two nodes may each think they won. That is why lock services such as ZooKeeper and etcd use consensus. etcd's linearizable reads go through the Raft leader, while serializable reads may return stale data from any member. Distributed locks for coordinating work, and the leader leases of databases such as Kafka's controller, rely on the same property.

Uniqueness constraints are another: a username or email must be unique, an account balance must not go negative, a seat or a stock unit must not be sold twice. Enforcing such constraints as data arrives requires a single up-to-date view, effectively a linearizable compare-and-set on "is this value taken?". A relational database's unique index provides it on a single node; in distributed databases it requires consensus or a single leader for that key. Constraints that can be checked late, such as allowing overbooking and then apologizing, do not need it. In interviews, identify which operations truly need linearizability, because it is costly, and say how they get it, for example "username claims go through a conditional put on a strongly consistent key".

```python
import threading
taken, lock = set(), threading.Lock()                  # one linearizable register per name
def claim(name):
    with lock:                                          # compare-and-set: check and write atomically
        if name in taken: return False
        taken.add(name); return True
results = []
threads = [threading.Thread(target=lambda: results.append(claim("orbit"))) for _ in range(5)]
for t in threads: t.start()
for t in threads: t.join()
print(sorted(results))
# Output:
# [False, False, False, False, True]
```

Leader election, locks and uniqueness constraints need linearizable compare-and-set, because all nodes must agree on a single, current answer.

![Relying on linearizability: locks, leaders and uniqueness](/content/14_Designing_Data_Intensive_Applications/10_Consistency_and_Consensus/diagrams/consensus-3-relying-on-linearizability-locks-leaders-and.png)

*Source: [`diagrams/consensus.drawio`](/content/14_Designing_Data_Intensive_Applications/10_Consistency_and_Consensus/diagrams/consensus.drawio), page 3.*

## Cross-channel timing dependencies

Linearizability also matters when two communication channels race. Suppose a checkout service writes `order 812 = paid` to the database leader and then publishes "order 812 ready to ship" to a queue. A fulfillment worker consumes the message and reads the order from a database follower that has not yet applied the write, sees "unpaid", and rejects the shipment. The message channel overtook the replication channel. With a linearizable store, the read after the message would be guaranteed to see the write, because the write completed before the message was sent.

Without linearizability, you must close the gap yourself. You can put the needed data in the message itself, include the write's position (LSN, version or timestamp) in the message and have the reader wait until its replica has caught up to it, read from the leader for this case, or use a transactional outbox so the message is derived from the database's own change log and cannot overtake it. Similar races happen between a user's two devices, or between a webhook and an API read. In interviews, watch for any design where one component writes to storage and then notifies another, and ask which replica the receiver reads from.

```python
leader, follower = {"order:812": "unpaid"}, {"order:812": "unpaid"}
leader["order:812"] = "paid"                               # write committed on the leader
queue = [{"order": 812, "lsn": 1}]                         # message sent right after
follower_lsn = 0                                           # follower has not applied it yet
msg = queue.pop()
naive = follower["order:812"]
safe = leader["order:812"] if follower_lsn < msg["lsn"] else follower["order:812"]   # wait or read leader
print("naive read:", naive, "| position-aware read:", safe)
# Output:
# naive read: unpaid | position-aware read: paid
```

When a write and a notification travel on different channels, the notification can overtake replication, so either use linearizable reads or carry a log position with the message.

![Cross-channel timing dependencies](/content/14_Designing_Data_Intensive_Applications/10_Consistency_and_Consensus/diagrams/consensus-4-cross-channel-timing-dependencies.png)

*Source: [`diagrams/consensus.drawio`](/content/14_Designing_Data_Intensive_Applications/10_Consistency_and_Consensus/diagrams/consensus.drawio), page 4.*

## Implementing linearizable systems

Which replication methods can be linearizable? Single-leader replication can be, if reads go to the leader or to followers that are synchronously up to date, and if the leader really is the leader (a node that wrongly believes it is the leader breaks it, so leadership needs leases or consensus). Consensus algorithms such as Raft and Paxos are linearizable when implemented carefully, including for reads: Raft serves linearizable reads by confirming leadership with a quorum (ReadIndex) or by relying on a time-based lease. Multi-leader replication is generally not linearizable, because concurrent writes on different nodes are merged asynchronously.

Leaderless replication with quorums is usually not linearizable either. Clock-based last write wins breaks it, as do sloppy quorums, and even strict quorums with w + r > n allow a reader to see a new value and a later reader the old value while a write is in flight. Read repair performed synchronously before returning (the reader writes the newest value back to a quorum) can make reads and writes linearizable in the absence of failures, at a performance cost, but compare-and-set still needs consensus. Cassandra's lightweight transactions use Paxos for this. In interviews, match the replication method to the guarantee rather than assuming "replicated" means "strongly consistent".

```text
replication method                 linearizable?
single leader, reads from leader   yes (if leadership is fenced / leased)
single leader, async follower reads no
consensus (Raft, Paxos, ZAB)       yes (with quorum/lease reads)
multi-leader                       no
leaderless quorums                 not in general; sync read repair helps; CAS needs Paxos
```

Single-leader replication with leader reads and consensus protocols can be linearizable, while multi-leader and leaderless quorum systems generally are not.

![Implementing linearizable systems](/content/14_Designing_Data_Intensive_Applications/10_Consistency_and_Consensus/diagrams/consensus-5-implementing-linearizable-systems.png)

*Source: [`diagrams/consensus.drawio`](/content/14_Designing_Data_Intensive_Applications/10_Consistency_and_Consensus/diagrams/consensus.drawio), page 5.*

## The CAP theorem and the cost of linearizability

If replicas are linearizable and the network between them is cut, a replica that cannot reach the others (or the leader) must refuse requests, because serving them could return stale data or accept conflicting writes. If instead each replica keeps serving on its own, it remains available but is not linearizable. This is the CAP theorem, stated formally by Gilbert and Lynch in 2002 after Eric Brewer's 2000 conjecture: when a network partition occurs, a system must choose between linearizability (C) and availability for every request (A). It is better read as "either Consistent or Available when Partitioned", because partitions are not optional.

CAP is narrow. It considers one consistency model and one kind of fault, and its "availability" means every non-failing node answers, which few real systems promise. It says nothing about latency, which matters every day, not only during partitions. That is the bigger cost: linearizable operations must wait for round trips to a leader or quorum, and research shows that the response time of linearizable reads and writes is at least proportional to network delay uncertainty. That is why many systems choose weaker models even without partitions; the PACELC framing captures this ("else, Latency versus Consistency"). In interviews, mention CAP briefly, then talk about latency and the specific operations that need strong guarantees. See also [CAP](#09_System_Design_Interview/09_Consistency_and_Replication/concepts/cap-theorem) and [PACELC](#09_System_Design_Interview/09_Consistency_and_Replication/concepts/pacelc-theorem).

```python
def handle(write, can_reach_majority, mode):
    if can_reach_majority: return "ok"
    return "error: unavailable during partition" if mode == "CP" else "ok (may diverge, reconcile later)"
for mode in ("CP", "AP"):
    print(mode, "->", handle("x=1", can_reach_majority=False, mode=mode))
# Output:
# CP -> error: unavailable during partition
# AP -> ok (may diverge, reconcile later)
```

During a partition a system must choose linearizability or availability, and even without partitions linearizability costs latency proportional to network delays.

![The CAP theorem and the cost of linearizability](/content/14_Designing_Data_Intensive_Applications/10_Consistency_and_Consensus/diagrams/consensus-6-the-cap-theorem-and-the-cost-of-linearizability.png)

*Source: [`diagrams/consensus.drawio`](/content/14_Designing_Data_Intensive_Applications/10_Consistency_and_Consensus/diagrams/consensus.drawio), page 6.*

## ID generators

Many systems need unique IDs for rows, events or requests, and ideally IDs that sort in creation order. On one database, an auto-increment sequence gives unique, increasing IDs. With several nodes generating IDs independently, the options trade uniqueness, ordering and coordination. Random UUIDs (version 4, 122 random bits) need no coordination and are practically unique, but carry no order and index poorly in B-trees. Time-prefixed IDs such as Twitter's Snowflake (41-bit milliseconds, 10-bit machine ID, 12-bit sequence), ULID and UUIDv7 (RFC 9562, 2024) sort roughly by creation time and are B-tree friendly.

Roughly is the problem. Each node stamps IDs with its own clock, so with clock skew an ID generated later on one node can sort before an ID generated earlier on another, and a clock that steps backwards can even produce duplicates unless the generator refuses to move backwards. Preallocating blocks of IDs per node (node A gets 1–1000, node B 1001–2000) guarantees uniqueness but not cross-node order. So none of these give a total order matching real time without coordination. When order truly matters, use logical clocks or a [linearizable ID generator](#14_Designing_Data_Intensive_Applications/10_Consistency_and_Consensus/concepts/linearizable-id-generators). The system-design [ID generation](#09_System_Design_Interview/19_Unique_ID_Generation/concepts/snowflake-id) cards cover formats in depth.

```python
def snowflake(ms, machine, seq):
    return (ms << 22) | (machine << 12) | seq
a = snowflake(1_700_000_000_005, machine=1, seq=0)     # node 1, clock 5 ms fast
b = snowflake(1_700_000_000_002, machine=2, seq=0)     # node 2, generated 1 ms LATER in real time
print(a > b, "-> the later event sorts first")
# Output:
# True -> the later event sorts first
```

Distributed ID schemes such as UUIDs and Snowflake are unique without coordination, but none orders IDs consistently with real time across nodes.

![ID generators](/content/14_Designing_Data_Intensive_Applications/10_Consistency_and_Consensus/diagrams/consensus-7-id-generators.png)

*Source: [`diagrams/consensus.drawio`](/content/14_Designing_Data_Intensive_Applications/10_Consistency_and_Consensus/diagrams/consensus.drawio), page 7.*

## Logical clocks: Lamport and hybrid

A logical clock counts events instead of measuring time, giving an ordering consistent with causality: if event A could have influenced event B, A gets a smaller timestamp. A Lamport timestamp is a pair (counter, node ID). Each node increments its counter on every event and attaches it to messages; on receiving a message, a node sets its counter to max(local, received) + 1. Comparing by counter, then by node ID as a tie-break, gives a total order that respects causality. It is compact and needs no synchronized clocks.

Lamport timestamps have no relation to real time, which makes them awkward for "show events from the last hour". A hybrid logical clock (HLC) combines the two: the timestamp is roughly the physical time in milliseconds, but if a node receives a message with a timestamp ahead of its own clock, it advances its HLC to stay causally ordered, using a logical counter to break ties within the same millisecond. HLC values stay close to wall-clock time while never going backwards and always respecting causality. CockroachDB and YugabyteDB use HLCs for transaction timestamps, and MongoDB uses a similar cluster time. In interviews, explain the receive rule, max of local and received plus one, because that is what makes the order causal.

```python
class Lamport:
    def __init__(self, node): self.c, self.node = 0, node
    def tick(self): self.c += 1; return (self.c, self.node)
    def recv(self, ts): self.c = max(self.c, ts[0]) + 1; return (self.c, self.node)
a, b = Lamport("A"), Lamport("B")
for _ in range(5): a.tick()                              # A is busy: counter 5
m = a.tick()                                             # A sends a message stamped (6, 'A')
b.tick()                                                 # B's own event (1, 'B')
print(m, b.recv(m), b.recv(m) > m)                       # B's reply is ordered after A's message
# Output:
# (6, 'A') (7, 'B') True
```

Lamport clocks give a causality-respecting total order by taking the maximum of local and received counters, and hybrid logical clocks keep that property while staying close to wall-clock time.

![Logical clocks: Lamport and hybrid](/content/14_Designing_Data_Intensive_Applications/10_Consistency_and_Consensus/diagrams/consensus-8-logical-clocks-lamport-and-hybrid.png)

*Source: [`diagrams/consensus.drawio`](/content/14_Designing_Data_Intensive_Applications/10_Consistency_and_Consensus/diagrams/consensus.drawio), page 8.*

## Lamport and hybrid clocks versus vector clocks

Lamport and hybrid timestamps produce a total order consistent with causality, but they cannot tell you whether two events were concurrent. If A's timestamp is smaller than B's, either A happened before B or they were concurrent and the tie-break chose an order. For many purposes, such as ordering writes or choosing snapshot timestamps, that is enough. For detecting conflicts, it is not.

A vector clock keeps one counter per node, so its size grows with the number of nodes. Each node increments its own entry on every event, sends the whole vector with messages, and merges received vectors by element-wise maximum. Comparing two vectors tells you exactly whether one happened before the other (every entry less than or equal) or whether they are concurrent (each has some larger entry). That is the information needed to keep both concurrent versions instead of discarding one, as with the [version vectors](#14_Designing_Data_Intensive_Applications/06_Replication/concepts/detecting-concurrent-writes-and-version-vectors) used by leaderless stores. The trade-off is size and bookkeeping: vectors grow with the number of participants, so systems with many clients use variants such as dotted version vectors or prune old entries. In interviews, the crisp distinction is "Lamport and HLC order events; vector clocks detect concurrency".

```python
def lamport_order(a, b): return "a<b" if a < b else "b<a"
def vector_order(a, b):
    le = all(x <= y for x, y in zip(a, b)); ge = all(x >= y for x, y in zip(a, b))
    return "a->b" if le and not ge else "b->a" if ge and not le else "concurrent"
print(lamport_order((3, "n1"), (4, "n2")), vector_order([2, 0, 1], [1, 3, 1]))
# Output:
# a<b concurrent
```

Lamport and hybrid clocks give a causal total order but cannot detect concurrency, while vector clocks detect it at the cost of one counter per node.

![Lamport and hybrid clocks versus vector clocks](/content/14_Designing_Data_Intensive_Applications/10_Consistency_and_Consensus/diagrams/consensus-9-lamport-and-hybrid-clocks-versus-vector-clocks.png)

*Source: [`diagrams/consensus.drawio`](/content/14_Designing_Data_Intensive_Applications/10_Consistency_and_Consensus/diagrams/consensus.drawio), page 9.*

## Linearizable ID generators

Sometimes you need IDs that are not just causally ordered but linearizable: if ID A was issued before ID B was requested, in real time, then A < B, even across different clients that never communicated. The simplest implementation is a single node with a counter, for example a database sequence or a "ticket server" such as Flickr's MySQL-based design. To be fault tolerant, the counter must be replicated with consensus, and to be fast, the node can reserve batches: persist "next block starts at 1,000,000" through consensus, then hand out IDs from memory. etcd's revision number and ZooKeeper's `zxid` are linearizable counters of this kind. TiDB's placement driver (the timestamp oracle) issues linearizable timestamps for transactions in the same way.

Batching makes IDs not strictly sequential (unused IDs in a batch are lost on crash) but keeps them increasing in real-time order as long as all IDs come from the same leader. Spanner achieves linearizable timestamps without a central counter by using TrueTime and commit wait. Logical clocks alone cannot enforce constraints such as uniqueness: knowing that one username claim has a smaller Lamport timestamp than another does not tell a node, at the moment it must answer, whether some other node has already issued a smaller claim it has not yet heard of. That requires collecting knowledge from everyone, which is consensus. In interviews, say "a linearizable counter is a consensus-backed single counter, with batches for throughput".

```python
class TimestampOracle:                         # the leader's counter; blocks persisted via consensus
    def __init__(self, batch=1000): self.next, self.limit, self.batch = 0, 0, batch
    def get(self):
        if self.next >= self.limit:
            self.limit = self.next + self.batch    # persist "limit" through Raft before handing out
        self.next += 1
        return self.next
tso = TimestampOracle()
print([tso.get() for _ in range(3)], tso.limit)
# Output:
# [1, 2, 3] 1000
```

A linearizable ID generator is a single consensus-backed counter, often handing out persisted batches, because logical clocks alone cannot enforce real-time order or uniqueness.

![Linearizable ID generators](/content/14_Designing_Data_Intensive_Applications/10_Consistency_and_Consensus/diagrams/consensus-10-linearizable-id-generators.png)

*Source: [`diagrams/consensus.drawio`](/content/14_Designing_Data_Intensive_Applications/10_Consistency_and_Consensus/diagrams/consensus.drawio), page 10.*

## Consensus and its equivalent problems

Consensus means getting several nodes to agree on something in a way that tolerates faults. In single-value consensus, one or more nodes propose values and the algorithm decides one. The properties: uniform agreement (no two nodes decide differently), integrity (once decided, a node cannot change its decision), validity (the decided value was proposed by someone), and termination (every node that does not crash eventually decides). The first three are safety; termination is liveness, and it requires a majority of nodes to be working. The FLP result shows that no deterministic algorithm can guarantee termination in a fully asynchronous model with even one crash, which is why real algorithms use timeouts and partial synchrony.

Many problems turn out to be equivalent to consensus: solve one and you can solve the others. A linearizable compare-and-set register lets nodes race to set an undecided value. A shared log (total order broadcast) delivers the same messages in the same order to all nodes, and the first entry decides the value. A linearizable fetch-and-add counter lets processes take turns. Atomic commitment, all participants committing or aborting a transaction together, is consensus on the commit decision, which is why fault-tolerant 2PC replicates the coordinator with Raft or Paxos. Leader election and uniqueness constraints reduce to consensus as well. In interviews, the useful sentence is "a lock service, a sequencer and an atomic commit are all consensus in disguise".

```python
register = {"value": None}
def cas(expected, new):                    # linearizable compare-and-set (assume it is atomic)
    if register["value"] == expected:
        register["value"] = new; return True
    return False
proposals = {"n1": "blue", "n2": "green", "n3": "red"}
for node, v in proposals.items():
    cas(None, v)                           # each node tries to decide its own value
print("decided:", register["value"], "| every node reads the same decision")
# Output:
# decided: blue | every node reads the same decision
```

Consensus makes nodes agree on a value despite faults, and compare-and-set, shared logs, fetch-and-add, leader election and atomic commitment are all equivalent to it.

![Consensus and its equivalent problems](/content/14_Designing_Data_Intensive_Applications/10_Consistency_and_Consensus/diagrams/consensus-11-consensus-and-its-equivalent-problems.png)

*Source: [`diagrams/consensus.drawio`](/content/14_Designing_Data_Intensive_Applications/10_Consistency_and_Consensus/diagrams/consensus.drawio), page 11.*

## Consensus in practice: shared logs and Raft

Most production systems use consensus in the form of a replicated shared log. Raft (used by etcd, Consul, CockroachDB, TiKV, MongoDB's replication protocol variant, and Kafka KRaft), Multi-Paxos (Spanner, Chubby), ZAB (ZooKeeper) and Viewstamped Replication all work alike. A leader is elected for a term (an epoch); clients send commands to the leader; the leader appends each command to its log and replicates it to followers; once a majority has stored the entry durably, it is committed and every node applies it to its state machine in log order. This is state machine replication: same log, same order, same state.

This looks like single-leader replication with automatic failover, and the difference is in the details that make it safe. A leader is elected only with votes from a majority, and in Raft a node votes only for a candidate whose log is at least as up to date as its own, so a new leader always has every committed entry. Each term has at most one leader, and messages from older terms are rejected, which is fencing built into the protocol. An entry is committed only when a majority of the current term stores it. Two majorities always overlap, so a committed entry can never be lost or overwritten. In interviews, describe the term, majority vote, up-to-date check, majority commit and the overlap argument.

```python
def elect(candidate_log_len, voters_log_len):
    votes = 1 + sum(1 for v in voters_log_len if candidate_log_len >= v)   # vote only for up-to-date logs
    return votes > (len(voters_log_len) + 1) // 2
committed_index, cluster = 7, {"n1": 7, "n2": 7, "n3": 5, "n4": 5, "n5": 7}   # entry 7 is on a majority
for node, length in cluster.items():
    others = [l for n, l in cluster.items() if n != node]
    print(node, "can win:", elect(length, others))
# Output:
# n1 can win: True
# n2 can win: True
# n3 can win: False
# n4 can win: False
# n5 can win: True
```

Raft-style consensus is a replicated log with majority-elected leaders per term, majority commits and an up-to-date vote check, so committed entries survive any leader change.

![Consensus in practice: shared logs and Raft](/content/14_Designing_Data_Intensive_Applications/10_Consistency_and_Consensus/diagrams/consensus-12-consensus-in-practice-shared-logs-and-raft.png)

*Source: [`diagrams/consensus.drawio`](/content/14_Designing_Data_Intensive_Applications/10_Consistency_and_Consensus/diagrams/consensus.drawio), page 12.*

## Subtleties of consensus

Real consensus implementations have to handle details that simple descriptions skip. Membership changes (adding or replacing nodes) must avoid a moment where two disjoint majorities exist; Raft handles this with joint consensus or one-at-a-time changes. Logs grow forever unless the state machine is snapshotted and the log prefix truncated, and a far-behind follower must install a snapshot. Linearizable reads cannot simply be served by the leader from memory, because it might have been deposed without knowing it; Raft confirms leadership with a heartbeat round (ReadIndex) or relies on a clock-bounded lease. Client retries can apply a command twice unless commands carry unique IDs that the state machine deduplicates.

Liveness problems are common too. With unlucky timing, elections can repeatedly split votes; Raft uses randomized election timeouts to make this rare. A node with an asymmetric network fault can keep starting elections and disrupt a healthy leader; the PreVote and CheckQuorum extensions prevent it. Disk latency directly adds to commit latency, because every entry must be fsynced on a majority. Correct consensus code is hard enough that teams use proven libraries (etcd/raft, hashicorp/raft, openraft, Apache Ratis) instead of writing their own. In interviews, naming two of these subtleties shows you have looked beyond the paper.

```python
import random
random.seed(9)
timeouts = {n: random.uniform(150, 300) for n in ("n1", "n2", "n3")}   # randomized election timeouts (ms)
first = min(timeouts, key=timeouts.get)
print(first, "times out first and asks for votes;", {k: round(v) for k, v in timeouts.items()})
# Output:
# n3 times out first and asks for votes; {'n1': 219, 'n2': 206, 'n3': 171}
```

Production consensus must handle membership changes, log compaction, linearizable reads, duplicate commands and election storms, which is why teams reuse proven libraries.

![Subtleties of consensus](/content/14_Designing_Data_Intensive_Applications/10_Consistency_and_Consensus/diagrams/consensus-13-subtleties-of-consensus.png)

*Source: [`diagrams/consensus.drawio`](/content/14_Designing_Data_Intensive_Applications/10_Consistency_and_Consensus/diagrams/consensus.drawio), page 13.*

## Pros and cons of consensus

Consensus brings real guarantees to an unreliable world: linearizable operations, total ordering, atomic commits and automatic, safe failover with no data loss as long as a majority survives. It is how etcd keeps Kubernetes' state, how Kafka's KRaft controller manages metadata, and how Spanner and CockroachDB keep every shard consistent.

The costs: every write waits for a majority round trip and fsync, so latency is bounded below by the network and disks; cross-region clusters pay tens to hundreds of milliseconds per commit. A minority partition cannot make progress at all. Clusters have a fixed membership that is awkward to change, and adding nodes does not add write throughput, since each entry still goes to a majority (scaling requires sharding into many consensus groups, as CockroachDB's ranges and TiKV's regions do). Consensus relies on timeouts, so in environments with variable network delays it can suffer frequent false leader elections that hurt availability. Because of these costs, most systems use consensus only for the small part of their state that needs it, such as membership, leadership and configuration, and use cheaper replication for bulk data. In interviews, say which state goes through consensus and which does not.

```python
# Commit latency lower bound: one round trip to the nearest majority, plus an fsync.
rtt_ms = {"same-zone": 0.5, "cross-zone": 1.5, "cross-region": 80}
fsync_ms = 1.0
for where, rtt in rtt_ms.items():
    print(f"{where:12} ≈ {rtt + fsync_ms:.1f} ms per commit")
# Output:
# same-zone    ≈ 1.5 ms per commit
# cross-zone   ≈ 2.5 ms per commit
# cross-region ≈ 81.0 ms per commit
```

Consensus gives safe failover and strong guarantees, but every commit costs a majority round trip, minorities stall, and throughput does not grow with cluster size.

![Pros and cons of consensus](/content/14_Designing_Data_Intensive_Applications/10_Consistency_and_Consensus/diagrams/consensus-14-pros-and-cons-of-consensus.png)

*Source: [`diagrams/consensus.drawio`](/content/14_Designing_Data_Intensive_Applications/10_Consistency_and_Consensus/diagrams/consensus.drawio), page 14.*

## Coordination services

Coordination services such as ZooKeeper, etcd and Consul package consensus for other systems. They hold a small amount of data (kilobytes to a few gigabytes) entirely in memory, replicate it with a consensus protocol, and offer features built on top: linearizable compare-and-set for locks and leader election; monotonically increasing version numbers usable as [fencing tokens](#14_Designing_Data_Intensive_Applications/09_The_Trouble_with_Distributed_Systems/concepts/distributed-locks-leases-and-fencing); sessions with heartbeats and ephemeral keys or leases that vanish when a client dies; and watches that notify clients of changes instead of polling.

Typical uses: electing a leader among database or scheduler instances (Patroni stores the Postgres leader key in etcd); keeping cluster membership and the mapping of shards to nodes (older HBase and Kafka with ZooKeeper, Vitess's topology server); service discovery (Consul); and configuration storage (Kubernetes keeps all cluster state in etcd). Run them on 3 or 5 dedicated nodes, keep stored data small, and do not use them as a general database: write rates are limited and large values hurt the whole cluster. Many newer systems embed consensus directly (Kafka KRaft replaced ZooKeeper, removed entirely in Kafka 4.0). In interviews, name the service and the exact feature used, for example "an etcd lease with a revision number as fencing token".

```python
import itertools
class Coordinator:                                   # a tiny etcd-like key with leases and revisions
    def __init__(self): self.kv, self.rev = {}, itertools.count(1)
    def put_if_absent(self, key, owner):
        if key in self.kv: return None
        self.kv[key] = (owner, next(self.rev)); return self.kv[key][1]
    def expire(self, key): self.kv.pop(key, None)    # client's session ended
c = Coordinator()
print(c.put_if_absent("/leader", "app-1"), c.put_if_absent("/leader", "app-2"))
c.expire("/leader"); print(c.put_if_absent("/leader", "app-2"))
# Output:
# 1 None
# 2
```

Coordination services like etcd and ZooKeeper offer consensus-backed locks, leases, versions and watches for small amounts of critical state such as leadership, membership and configuration.

![Coordination services](/content/14_Designing_Data_Intensive_Applications/10_Consistency_and_Consensus/diagrams/consensus-15-coordination-services.png)

*Source: [`diagrams/consensus.drawio`](/content/14_Designing_Data_Intensive_Applications/10_Consistency_and_Consensus/diagrams/consensus.drawio), page 15.*

## Summary: choosing consistency guarantees

Linearizability makes a replicated object behave like one copy, which locks, leader election and uniqueness constraints need, and which prevents races between channels. It is available from single-leader reads and consensus, not from multi-leader or plain leaderless quorums, and it costs availability during partitions (CAP) and latency all the time. IDs and ordering are cheaper: UUIDs and Snowflake IDs are unique without order guarantees, Lamport and hybrid clocks give causal order, vector clocks detect concurrency, and a consensus-backed counter gives linearizable IDs.

Consensus, in the form of Raft or Paxos shared logs, is the general tool behind compare-and-set, total order broadcast, atomic commit and safe failover. Its costs are majority round trips, minority unavailability and no write scaling, so most systems keep only critical metadata in a coordination service or shard data across many consensus groups. In interviews, decide which operations need which guarantee, and pay for strong consistency only where an invariant depends on it.

```text
need                                  tool
"one copy" semantics on a key         linearizable store (leader reads / Raft)
unique IDs, no order                  UUIDv4
roughly time-sorted IDs               UUIDv7 / Snowflake / ULID
causal order of events                Lamport or hybrid logical clocks
detect concurrent writes              vector / version vectors
real-time ordered IDs, uniqueness     consensus-backed counter or CAS
leader election, locks, config        etcd / ZooKeeper / Consul (+ fencing)
```

Use linearizability and consensus only where an invariant needs a single current answer, and use cheaper IDs, logical clocks and replication everywhere else.

![Summary: choosing consistency guarantees](/content/14_Designing_Data_Intensive_Applications/10_Consistency_and_Consensus/diagrams/consensus-16-summary-choosing-consistency-guarantees.png)

*Source: [`diagrams/consensus.drawio`](/content/14_Designing_Data_Intensive_Applications/10_Consistency_and_Consensus/diagrams/consensus.drawio), page 16.*
