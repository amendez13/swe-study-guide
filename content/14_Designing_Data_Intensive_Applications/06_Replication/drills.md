# Replication — Drills

Answer each drill before reading its answer.

## Pick the replication mode

A Postgres primary has two standbys in other availability zones. The business requires that no acknowledged payment is lost if one machine fails, and that writes keep working if one standby is down. Write the setting.

**Answer**

`synchronous_standby_names = 'ANY 1 (standby_a, standby_b)'` with `synchronous_commit = on`. Each commit waits for either standby to flush the WAL, so one machine failure loses nothing, and if one standby is down the other still satisfies the quorum. With `FIRST 1 (...)`, or a single named standby, losing that standby would block writes. See [synchronous versus asynchronous replication](#14_Designing_Data_Intensive_Applications/06_Replication/concepts/synchronous-versus-asynchronous-replication).

## Predict what the user sees

A user updates their display name (written to the leader), and the next page load reads from a follower that is 3 seconds behind. What do they see, and what is the cheapest fix?

**Answer**

They see the old name, so their update looks lost. The cheapest fix for this case is to read the user's own profile from the leader, or to route that user's reads to the leader for a few seconds after a write. If that is not enough, store the commit LSN in the session and read from a follower only once `pg_last_wal_replay_lsn()` has passed it. See [reading your own writes](#14_Designing_Data_Intensive_Applications/06_Replication/concepts/reading-your-own-writes).

## Spot the anomaly

A dashboard load-balances each query across three read replicas at random. A support agent refreshes a ticket and sees it go "resolved", then "open", then "resolved". Which guarantee is missing and how do you add it?

**Answer**

Monotonic reads: successive queries hit replicas with different lag, so time appears to go backwards. Pin each session to one replica (hash the agent ID or use sticky sessions), and on failover move only to a replica at least as far ahead. See [monotonic reads and consistent prefix reads](#14_Designing_Data_Intensive_Applications/06_Replication/concepts/monotonic-reads-and-consistent-prefix-reads).

## Quorum arithmetic

A Cassandra keyspace has replication factor 5 in one data center. For each setting, say whether reads are guaranteed to overlap the latest successful write, and how many replicas can be down: (a) write `QUORUM`, read `QUORUM`; (b) write `ONE`, read `ALL`; (c) write `TWO`, read `TWO`.

```python
for w, r in [(3, 3), (1, 5), (2, 2)]:
    print(w, r, w + r > 5, "write tolerates", 5 - w, "read tolerates", 5 - r)
# Output:
# 3 3 True write tolerates 2 read tolerates 2
# 1 5 True write tolerates 4 read tolerates 0
# 2 2 False write tolerates 3 read tolerates 3
```

**Answer**

(a) Overlap is guaranteed and both tolerate 2 down replicas. (b) Overlap is guaranteed, but reads fail if any replica is down. (c) No overlap guarantee: reads can miss the latest write. See [quorums for reading and writing](#14_Designing_Data_Intensive_Applications/06_Replication/concepts/quorums-for-reading-and-writing).

## Resolve with version vectors

Two clients update a key concurrently. Replica states after the writes are `{"a": 3, "b": 1}` holding "blue" and `{"a": 2, "b": 2}` holding "green". A third write arrives with context `{"a": 3, "b": 2}` and value "teal". Which values remain?

**Answer**

The first two vectors are concurrent (each has an entry the other lacks), so both are siblings. The third write's context dominates both, since 3 ≥ 3, 2 ≥ 1, 3 ≥ 2 and 2 ≥ 2, meaning the client had seen both siblings and merged them. Only "teal" remains, with a vector that increments the coordinating replica's entry. See [detecting concurrent writes and version vectors](#14_Designing_Data_Intensive_Applications/06_Replication/concepts/detecting-concurrent-writes-and-version-vectors).

## What does LWW lose?

A DynamoDB global table in two regions stores a player's inventory as one item. A player buys a sword in `eu-west-1` while a gift adds a shield in `us-east-1` within the same second. What is the final inventory, and how do you redesign?

**Answer**

Global tables resolve conflicts with last writer wins per item, so one whole item version survives: the inventory has either the sword or the shield, not both. Redesign so concurrent changes do not collide: store each inventory entry as its own item (partition key player, sort key item ID), so the two writes touch different items, or route all of a player's writes to one home region. See [conflict avoidance and last write wins](#14_Designing_Data_Intensive_Applications/06_Replication/concepts/conflict-avoidance-and-last-write-wins).

## Failover post-mortem

An automated failover promoted an asynchronous follower 400 ms behind the old leader. Ten minutes later, the old leader came back and also accepted writes for 30 seconds. List the two problems and how to prevent each.

**Answer**

(1) Writes in the 400 ms gap were acknowledged but lost. Prevent this with semi-synchronous replication so that a promoted node is guaranteed to have every acknowledged write, or accept the loss explicitly as the RPO. (2) Split brain: two leaders accepted writes. Prevent it with fencing: the old leader must check a lease or epoch before writing (Patroni demotes a primary that cannot renew its leader key in etcd), clients must route writes through the failover manager, and the storage layer can reject stale epochs ([fencing tokens](#14_Designing_Data_Intensive_Applications/09_The_Trouble_with_Distributed_Systems/concepts/distributed-locks-leases-and-fencing)). See [leader failure: failover](#14_Designing_Data_Intensive_Applications/06_Replication/concepts/leader-failure-failover).

## Choose the replication log

You need (a) a hot standby for Postgres 17 in another zone, (b) a zero-downtime upgrade from Postgres 15 to 17, and (c) a feed of row changes into Kafka. Which replication mechanism serves each?

**Answer**

(a) Physical WAL streaming replication: an exact byte-level copy and the simplest standby. (b) Logical replication (publication on 15, subscription on 17), because physical WAL is not compatible across major versions. Switch traffic once the subscriber has caught up. (c) Logical decoding via a replication slot (`pgoutput`) consumed by Debezium. See [implementing replication logs](#14_Designing_Data_Intensive_Applications/06_Replication/concepts/implementing-replication-logs).

## Design an offline-first notes app

A notes app must work offline on phones and laptops and merge edits when devices reconnect. Two devices may edit the same note's text concurrently. Choose a merge approach.

**Answer**

Treat each device as a leader. Use a sequence CRDT for note text (Automerge or Yjs), so concurrent character insertions and deletions merge deterministically without losing either edit. Use LWW registers for simple fields like the title, if losing one concurrent change is acceptable, or show both values. Sync through a server that stores and relays CRDT updates, and keep a schema version in each document for migrations. See [sync engines and local-first software](#14_Designing_Data_Intensive_Applications/06_Replication/concepts/sync-engines-and-local-first-software) and [manual, automatic and CRDT conflict resolution](#14_Designing_Data_Intensive_Applications/06_Replication/concepts/manual-automatic-and-crdt-conflict-resolution).
