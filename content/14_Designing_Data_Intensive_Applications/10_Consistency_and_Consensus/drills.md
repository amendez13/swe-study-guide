# Consistency and Consensus — Drills

Answer each drill before reading its answer.

## Is this history linearizable?

A key starts at 0. Client W writes 1 between t=2 and t=8. Client R1 reads between t=3 and t=4 and gets 1. Client R2 reads between t=5 and t=6 and gets 0. Is the history linearizable?

**Answer**

No. R1's read returned 1 and finished at t=4, so the write must have taken effect by then. R2's read started at t=5, after R1 finished, so it must return 1 or newer, yet it returned 0. If R2 had overlapped R1, returning 0 would have been allowed. See [linearizability](#14_Designing_Data_Intensive_Applications/10_Consistency_and_Consensus/concepts/linearizability).

## Serializable but not linearizable

Postgres at `SERIALIZABLE` runs a long read-only transaction T that started at 10:00:00. At 10:00:01 another transaction commits a price change. At 10:00:02, T reads the price. Which value does T see, and does that violate serializability or linearizability?

**Answer**

T sees the old price, because SSI reads from the snapshot taken when T started. That is still serializable (T is ordered before the update in the serial order) but not linearizable, since a read that started after the update committed in real time returned the older value. See [linearizability versus serializability](#14_Designing_Data_Intensive_Applications/10_Consistency_and_Consensus/concepts/linearizability-versus-serializability).

## Find the race

An upload service writes a document to S3 and then publishes `document-uploaded` to Kafka. An indexer consumes the event and reads the document metadata from a Postgres read replica, which sometimes says "not found". Explain and give two fixes.

**Answer**

The event channel overtook replication: the indexer reads from a replica that has not yet applied the metadata row. Fixes: include the metadata (or the commit LSN) in the event and have the indexer wait for its replica to pass that LSN or read from the primary; or publish the event through a transactional outbox or CDC from the primary, so it cannot be emitted before the row is committed and visible. Retrying "not found" with backoff is a weaker workaround. See [cross-channel timing dependencies](#14_Designing_Data_Intensive_Applications/10_Consistency_and_Consensus/concepts/cross-channel-timing-dependencies).

## Order these events

Run the Lamport clocks below. Which event is ordered last, and does the order prove that `n1`'s second event happened before `n2`'s receive?

```python
class L:
    def __init__(s, n): s.c, s.n = 0, n
    def ev(s): s.c += 1; return (s.c, s.n)
    def rx(s, t): s.c = max(s.c, t[0]) + 1; return (s.c, s.n)
n1, n2 = L("n1"), L("n2")
e1 = n1.ev(); msg = n1.ev(); e3 = n2.ev(); e4 = n2.rx(msg); e5 = n1.ev()
print(sorted([e1, msg, e3, e4, e5]))
# Output:
# [(1, 'n1'), (1, 'n2'), (2, 'n1'), (3, 'n1'), (3, 'n2')]
```

**Answer**

`n2`'s receive, (3, 'n2'), is last. Here the order does reflect causality: `msg` is (2, 'n1') and the receive is (3, 'n2'), and the message caused the receive. But n1's third event (3, 'n1') and n2's receive (3, 'n2') are concurrent; the tie-break orders them by node ID, not by anything that happened. Lamport timestamps cannot tell you that. See [Lamport and hybrid clocks versus vector clocks](#14_Designing_Data_Intensive_Applications/10_Consistency_and_Consensus/concepts/lamport-and-hybrid-clocks-versus-vector-clocks).

## CP or AP?

For each feature, say whether you would sacrifice availability or consistency during a partition: (a) claiming a unique username; (b) adding items to a shopping cart; (c) decrementing a prepaid balance that must not go negative; (d) incrementing a page-view counter.

**Answer**

(a) Consistency: two people must not get the same name, so refuse claims on the minority side. (b) Availability: accept adds on both sides and merge with a set CRDT later. (c) Consistency, or a bounded escrow: give each side a pre-allocated share of the balance it may spend offline. (d) Availability: count on both sides and add later. See [the CAP theorem and the cost of linearizability](#14_Designing_Data_Intensive_Applications/10_Consistency_and_Consensus/concepts/the-cap-theorem-and-the-cost-of-linearizability).

## Who can become leader?

In a five-node Raft cluster, entry 12 is committed. Logs: A has 12 entries, B 12, C 11, D 10, E 12. A crashes. Which nodes can win the next election, and why can entry 12 never be lost?

**Answer**

B and E can win: each has a log at least as up to date as a majority (B or E plus C and D). C cannot get votes from B or E, whose logs are longer, and needs three votes; it gets C and D only. D gets only itself. Entry 12 is stored on a majority (A, B, E), and any electing majority must include one of B or E, which refuse to vote for a shorter log, so the winner always holds entry 12. See [consensus in practice: shared logs and Raft](#14_Designing_Data_Intensive_Applications/10_Consistency_and_Consensus/concepts/consensus-in-practice-shared-logs-and-raft).

## Generate the IDs

A ticketing system needs order numbers that are unique and strictly increase in the order customers click "buy", across 40 app servers. Evaluate UUIDv7 and propose a design.

**Answer**

UUIDv7 is unique and roughly time-ordered, but clock skew between servers means a later click can get a smaller ID, so it does not give strict real-time order. Use a consensus-backed counter: a sequence in a strongly consistent database, or a timestamp-oracle service that persists the next block through Raft and serves IDs from memory. If 40 servers each take batches, IDs remain unique but stop being strictly ordered across servers, so the ordering requirement forces a single sequencer. See [linearizable ID generators](#14_Designing_Data_Intensive_Applications/10_Consistency_and_Consensus/concepts/linearizable-id-generators).

## Put it in etcd?

A team proposes storing every user session (50 million, 2 KB each, updated on every request) in etcd "because it is strongly consistent". Respond.

**Answer**

No. etcd keeps its data in memory, recommends staying within a few GB (default quota 2 GB, maximum suggested 8 GB), and every write goes through Raft to a majority with fsync, so it cannot absorb 100 GB of churn. Put sessions in a store built for that (Redis or a sharded database) and keep etcd for small coordination data: leader keys, configuration, membership. See [coordination services](#14_Designing_Data_Intensive_Applications/10_Consistency_and_Consensus/concepts/coordination-services) and [pros and cons of consensus](#14_Designing_Data_Intensive_Applications/10_Consistency_and_Consensus/concepts/pros-and-cons-of-consensus).
