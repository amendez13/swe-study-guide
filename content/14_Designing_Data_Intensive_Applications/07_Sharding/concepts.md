# Sharding

## Pros and cons of sharding

Sharding, also called partitioning, splits a large dataset into smaller pieces called shards and spreads them over several nodes, so each node stores and serves only part of the data. Every record belongs to exactly one shard, chosen from its shard key. Shards are usually also [replicated](#14_Designing_Data_Intensive_Applications/06_Replication), so a node holds replicas of several shards, leading some and following others. Different systems use different names: a partition in Kafka, a range in CockroachDB, a region in HBase and Bigtable, a tablet in Spanner, a vnode in Cassandra, a chunk in MongoDB.

The main reason to shard is scale. When data volume or write throughput exceeds one machine, sharding lets you add machines and spread the load. Reads that touch one shard stay as fast as on a single node. The costs are significant: queries that span shards need scatter-gather, cross-shard transactions need [distributed commit](#14_Designing_Data_Intensive_Applications/08_Transactions/concepts/two-phase-commit), uniqueness constraints and secondary indexes get harder, and operations such as rebalancing become ongoing work. Avoid sharding until a single large node with replicas is clearly insufficient. In interviews, state the numbers that force sharding (data size, write QPS) and the key you would shard on, because the key decides everything else.

```python
total_gb, writes_per_s = 18_000, 60_000
node_gb, node_writes = 4_000, 15_000                # what one well-sized node handles comfortably
shards = max(-(-total_gb // node_gb), -(-writes_per_s // node_writes))   # ceiling division
print(f"need at least {shards} shards (storage needs {-(-total_gb // node_gb)}, writes need {-(-writes_per_s // node_writes)})")
# Output:
# need at least 5 shards (storage needs 5, writes need 4)
```

Shard when data or write load exceeds one node, and expect cross-shard queries, transactions and indexes to become harder.

![Pros and cons of sharding](/content/14_Designing_Data_Intensive_Applications/07_Sharding/diagrams/sharding-1-pros-and-cons-of-sharding.png)

*Source: [`diagrams/sharding.drawio`](/content/14_Designing_Data_Intensive_Applications/07_Sharding/diagrams/sharding.drawio), page 1.*

## Sharding for multitenancy

Software-as-a-service products serve many customers, or tenants, from shared infrastructure, and sharding by tenant is a natural fit. Each tenant's data lives in one shard, either a shared database holding many small tenants or a dedicated database for a big one. Citus (distributed Postgres), Vitess and many in-house SaaS platforms shard this way, with `tenant_id` as the leading column of every primary key.

Tenant sharding brings several benefits beyond scale. Resource isolation means a noisy tenant affects only its own shard. Data isolation makes permission bugs less likely to leak across tenants. Per-tenant backup and restore and deleting a departing customer's data become simple. Data residency can be met by placing a tenant's shard in a required region, and new features can be rolled out tenant by tenant. The problems: very large tenants can outgrow one shard and need sub-sharding; cross-tenant analytics need a separate pipeline; and a huge number of tiny tenants makes one database per tenant expensive. In interviews, mention a hybrid: pooled shards for small tenants and dedicated shards for large or regulated ones.

```python
tenants = {"acme": 900, "globex": 45, "initech": 30, "umbrella": 20}   # GB per tenant
DEDICATED_GB = 500
placement, pooled = {}, 0
for t, gb in sorted(tenants.items(), key=lambda kv: -kv[1]):
    placement[t] = f"dedicated-{t}" if gb >= DEDICATED_GB else "pool-1"
print(placement)
# Output:
# {'acme': 'dedicated-acme', 'globex': 'pool-1', 'initech': 'pool-1', 'umbrella': 'pool-1'}
```

Sharding by tenant gives isolation, per-tenant operations and data residency, with pooled shards for small tenants and dedicated ones for large tenants.

![Sharding for multitenancy](/content/14_Designing_Data_Intensive_Applications/07_Sharding/diagrams/sharding-2-sharding-for-multitenancy.png)

*Source: [`diagrams/sharding.drawio`](/content/14_Designing_Data_Intensive_Applications/07_Sharding/diagrams/sharding.drawio), page 2.*

## Sharding by key range

Key-range sharding assigns each shard a contiguous range of keys: shard 1 holds keys below `g`, shard 2 holds `g` up to `n`, and so on. Boundaries are chosen to balance data, not spaced evenly over the alphabet. Within a shard, keys are kept sorted, so range scans are efficient, such as "all events for sensor 42 between 10:00 and 11:00". HBase, Bigtable, Spanner, CockroachDB, TiKV, YugabyteDB (as an option) and MongoDB's ranged sharding work this way.

The downside is hot spots. If the key is a timestamp, all current writes land in the last range and one node does all the work. The usual fix is to prefix the key with something that spreads writes, such as `sensor_id` then timestamp, which still allows range scans per sensor. Rebalancing is natural: when a range grows past a size threshold (512 MB by default in CockroachDB, about 10 GB in HBase), it splits into two, and the halves can move to different nodes; small adjacent ranges can merge. Systems also split ranges by load, not just size. In interviews, pick key-range sharding when range scans matter, and always say how you avoid the monotonically increasing key hot spot.

```python
import bisect
bounds = ["g", "n", "t"]                     # shard 0: < g, 1: g..m, 2: n..s, 3: >= t
def shard(key): return bisect.bisect_right(bounds, key[0])
keys = ["apple", "grape", "mango", "pear", "zebra", "ox"]
print({k: shard(k) for k in keys})
# Output:
# {'apple': 0, 'grape': 1, 'mango': 1, 'pear': 2, 'zebra': 3, 'ox': 2}
```

Key-range sharding keeps keys sorted for efficient range scans and splits ranges as they grow, but sequential keys concentrate writes on one shard.

![Sharding by key range](/content/14_Designing_Data_Intensive_Applications/07_Sharding/diagrams/sharding-3-sharding-by-key-range.png)

*Source: [`diagrams/sharding.drawio`](/content/14_Designing_Data_Intensive_Applications/07_Sharding/diagrams/sharding.drawio), page 3.*

## Hash modulo number of nodes

Hash sharding applies a hash function to the key and uses the hash to pick a shard, so even similar keys such as consecutive timestamps scatter evenly. The hash must be stable across processes and languages; Java's `Object.hashCode()` or Python's randomized `hash()` are not, so systems use MD5, MurmurHash3 (Cassandra) or xxHash. Range queries on the key are lost, since adjacent keys land on different shards.

The tempting implementation is `hash(key) mod N`, where N is the number of nodes. It distributes evenly but rebalances terribly. When N changes from 10 to 11, most keys change node, because `h mod 10` and `h mod 11` usually differ, so adding one node moves about 10/11 of all data. That makes adding capacity a massive, risky migration. In interviews, this is a classic trap: say "mod N" only to explain why you would not use it, then move to a fixed number of shards or consistent hashing.

```python
import hashlib
def h(k): return int(hashlib.md5(k.encode()).hexdigest(), 16)
keys = [f"user:{i}" for i in range(100_000)]
moved = sum(h(k) % 10 != h(k) % 11 for k in keys)
print(f"{moved / len(keys):.0%} of keys move when going from 10 to 11 nodes")
# Output:
# 91% of keys move when going from 10 to 11 nodes
```

Hashing spreads keys evenly, but hash modulo node count moves almost all data when the node count changes.

![Hash modulo number of nodes](/content/14_Designing_Data_Intensive_Applications/07_Sharding/diagrams/sharding-4-hash-modulo-number-of-nodes.png)

*Source: [`diagrams/sharding.drawio`](/content/14_Designing_Data_Intensive_Applications/07_Sharding/diagrams/sharding.drawio), page 4.*

## A fixed number of shards

A simple fix for mod-N is to create many more shards than nodes, for example 1,000 shards on 10 nodes, and assign whole shards to nodes. A key's shard is `hash(key) mod 1000` and never changes. When a node is added, it takes a few whole shards from each existing node; only those shards move, and the key-to-shard mapping stays the same. Larger, more powerful nodes can simply hold more shards. Elasticsearch and OpenSearch (primary shard count fixed at index creation), Riak, Couchbase's 1,024 vBuckets and Redis Cluster's 16,384 hash slots all work this way.

Choosing the count is the hard part. Too few shards limits how many nodes you can ever use and makes each shard huge to move; too many adds per-shard overhead in memory, file handles and metadata. Elasticsearch suggests keeping shards roughly 10–50 GB. If data grows far beyond the plan, you must split shards (Elasticsearch has a `_split` API that requires a read-only index) or reindex. In interviews, mention Redis Cluster's 16,384 slots as a concrete example, and explain that moving a slot moves only its keys.

```python
import hashlib
SLOTS = 16
assignment = {s: s % 4 for s in range(SLOTS)}           # 4 nodes, 4 slots each
def slot(k): return int(hashlib.md5(k.encode()).hexdigest(), 16) % SLOTS
for s in (3, 7, 11, 15):                                 # new node 4 takes one slot from each node
    assignment[s] = 4
keys = [f"k{i}" for i in range(10_000)]
moved = sum(slot(k) in (3, 7, 11, 15) for k in keys)
print(f"node count 4 -> 5 moved {moved / len(keys):.0%} of keys")
# Output:
# node count 4 -> 5 moved 26% of keys
```

A fixed number of shards keeps each key's shard stable and moves whole shards between nodes, but the shard count must be chosen with growth in mind.

![A fixed number of shards](/content/14_Designing_Data_Intensive_Applications/07_Sharding/diagrams/sharding-5-a-fixed-number-of-shards.png)

*Source: [`diagrams/sharding.drawio`](/content/14_Designing_Data_Intensive_Applications/07_Sharding/diagrams/sharding.drawio), page 5.*

## Hash-range sharding and consistent hashing

Hash-range sharding combines the two earlier ideas. Keys are hashed, and the hash space is divided into contiguous ranges that split and move like key ranges. YugabyteDB's default hash sharding, DynamoDB's partitions, and MongoDB's hashed sharding do this. Range queries on the original key are still lost, but compound keys help: Cassandra hashes the partition key to choose the node, then sorts rows within the partition by clustering columns, so "all messages in conversation 42 ordered by time" is one sorted scan on one node.

Consistent hashing places nodes at points on a hash ring, and each key belongs to the next node clockwise from its hash. When a node joins, it takes keys only from its successor, so about 1/N of the data moves. With a single point per node, load is uneven, so each node gets many points (virtual nodes): Cassandra historically used 256 vnodes per node and now defaults to 16 with a smarter token allocation algorithm. Variants include rendezvous (highest random weight) hashing and jump consistent hash. In interviews, draw the ring, show what moves when a node joins, and mention virtual nodes for balance. The system-design [consistent hashing](#09_System_Design_Interview/08_Data_Partitioning_and_Consistent_Hashing/concepts/consistent-hashing) card has the diagram view.

```python
import bisect, hashlib
def h(x): return int(hashlib.md5(x.encode()).hexdigest(), 16) % 2**32
def ring(nodes, vnodes=100):
    return sorted((h(f"{n}#{i}"), n) for n in nodes for i in range(vnodes))
def owner(r, key):
    i = bisect.bisect(r, (h(key), "")) % len(r)
    return r[i][1]
keys = [f"key{i}" for i in range(20_000)]
before, after = ring(["a", "b", "c", "d"]), ring(["a", "b", "c", "d", "e"])
moved = sum(owner(before, k) != owner(after, k) for k in keys)
print(f"moved {moved / len(keys):.0%} (ideal 20%)")
# Output:
# moved 20% (ideal 20%)
```

Hash-range sharding and consistent hashing spread keys evenly and move only about 1/N of the data when a node joins, with virtual nodes for balance.

![Hash-range sharding and consistent hashing](/content/14_Designing_Data_Intensive_Applications/07_Sharding/diagrams/sharding-6-hash-range-sharding-and-consistent-hashing.png)

*Source: [`diagrams/sharding.drawio`](/content/14_Designing_Data_Intensive_Applications/07_Sharding/diagrams/sharding.drawio), page 6.*

## Skewed workloads and relieving hot spots

Even perfect hashing cannot balance load when one key is far hotter than the others: a celebrity's account, a viral product page, a flash-sale SKU, or a tenant who is 40% of all traffic. Every request for that key goes to the same shard, which saturates while others sit idle. Skew can also come from the data: one tenant or date range is far larger than the rest.

There are several fixes, each with a cost. Key salting appends a random suffix (0–99) to a hot key's writes, spreading them over 100 shards, but reads must then fetch all 100 and combine them, so do it only for known hot keys. Caching absorbs read-heavy hot keys in front of the database. Splitting shards by load, as CockroachDB's load-based splitting and DynamoDB's adaptive capacity and split-for-heat do, gives a hot range its own node, though a single hot key cannot be split. Moving a hot tenant to a dedicated shard isolates it. In interviews, ask which side is hot. Hot reads usually go to a cache and replicas; hot writes need salting or a write buffer that aggregates counts before writing.

```python
import random
from collections import Counter
random.seed(0)
SALTS = 8
writes = Counter()
for _ in range(80_000):                                   # one viral post's like counter
    writes[f"likes:post42#{random.randrange(SALTS)}"] += 1
total = sum(writes.values())                              # read = sum over all salted keys
print(len(writes), "sub-keys, max per sub-key", max(writes.values()), "total", total)
# Output:
# 8 sub-keys, max per sub-key 10118 total 80000
```

Hot keys defeat hashing, so relieve them with caching for reads, salting or buffering for writes, load-based splits, or dedicated shards.

![Skewed workloads and relieving hot spots](/content/14_Designing_Data_Intensive_Applications/07_Sharding/diagrams/sharding-7-skewed-workloads-and-relieving-hot-spots.png)

*Source: [`diagrams/sharding.drawio`](/content/14_Designing_Data_Intensive_Applications/07_Sharding/diagrams/sharding.drawio), page 7.*

## Automatic versus manual rebalancing

Rebalancing moves shards between nodes when nodes are added, removed or overloaded. Fully automatic rebalancing, as in CockroachDB, DynamoDB, MongoDB's balancer and Elasticsearch shard allocation, needs no operator but can be dangerous. Moving a shard is expensive (copying gigabytes across the network while serving traffic), and combined with automatic failure detection it can cascade. A node that is merely slow is declared dead, its shards are moved, the extra load slows other nodes, and they are declared dead in turn.

Fully manual rebalancing, where an operator decides each move, is safe but slow and does not scale to thousands of shards. Many systems take a middle path. They generate a suggested plan automatically and require an operator to approve it (Couchbase, Kafka's `kafka-reassign-partitions` with Cruise Control), or rebalance automatically but throttle data movement (Elasticsearch `indices.recovery.max_bytes_per_sec`, Cassandra `stream_throughput_outbound`). In interviews, say you would throttle moves, keep a human in the loop for large changes, and separate "node is down for replacement" from "node is permanently gone", since the latter triggers re-replication.

```text
style        who decides    risk                             used by
automatic    the system     cascades on false failure alarms  CockroachDB, DynamoDB, MongoDB
suggested    system + human slower reaction                  Couchbase, Kafka + Cruise Control
manual       operator       slow, does not scale             early HBase, hand-run Vitess resharding
```

Automatic rebalancing removes toil but can amplify failures, so throttle data movement and keep humans in the loop for large moves.

![Automatic versus manual rebalancing](/content/14_Designing_Data_Intensive_Applications/07_Sharding/diagrams/sharding-8-automatic-versus-manual-rebalancing.png)

*Source: [`diagrams/sharding.drawio`](/content/14_Designing_Data_Intensive_Applications/07_Sharding/diagrams/sharding.drawio), page 8.*

## Request routing

Once shards move between nodes, a client must still find the right node for a key. This is a service discovery problem with three common shapes. In the first, the client contacts any node, which forwards the request if needed; Cassandra uses this, gossiping cluster membership and token ownership among nodes. In the second, a routing tier such as MongoDB's `mongos`, Vitess's `vtgate` or a proxy for Redis Cluster knows the mapping and forwards requests. In the third, a smart client caches the shard map and connects directly to the owning node; Kafka clients fetch partition leaders from metadata requests, and Redis Cluster clients follow `MOVED` redirects.

Someone must hold the authoritative mapping and notify everyone when it changes. Many systems use a coordination service: older HBase and Kafka used ZooKeeper, Kubernetes uses etcd, and Kafka's KRaft mode now keeps metadata in its own Raft log. Others gossip the mapping. Stale routing is normal during moves, so nodes must reject or forward misdirected requests rather than serve wrong data, often using an epoch number on the mapping. In interviews, choose one of the three shapes, name who owns the shard map, and explain how a client recovers from a stale map.

```python
shard_map = {"slot-0": "node-a", "slot-1": "node-b"}       # authoritative, e.g. in etcd
client_cache = {"slot-0": "node-a", "slot-1": "node-a"}    # stale: slot-1 moved
def request(slot):
    target = client_cache[slot]
    if shard_map[slot] != target:                           # node replies MOVED
        client_cache[slot] = shard_map[slot]
        return f"MOVED to {shard_map[slot]}, retried"
    return f"served by {target}"
print(request("slot-1")); print(request("slot-1"))
# Output:
# MOVED to node-b, retried
# served by node-b
```

Requests reach the right shard through any-node forwarding, a routing tier or a smart client, backed by an authoritative shard map and redirects for stale caches.

![Request routing](/content/14_Designing_Data_Intensive_Applications/07_Sharding/diagrams/sharding-9-request-routing.png)

*Source: [`diagrams/sharding.drawio`](/content/14_Designing_Data_Intensive_Applications/07_Sharding/diagrams/sharding.drawio), page 9.*

## Local secondary indexes

Secondary indexes do not map neatly to shards, because they are organized by a value other than the shard key, such as orders by status or users by email. In a local (document-partitioned) secondary index, each shard indexes only its own records. Writes are simple and fast, because a write touches only the shard that holds the record, which updates its own index in the same local transaction. MongoDB, Cassandra's native secondary indexes, Elasticsearch, Couchbase and DynamoDB's local secondary indexes work this way; in DynamoDB an LSI shares the base table's partition key.

Reads by the secondary value are the problem. Matching records could be on any shard, so a query must go to all shards and combine the results (scatter-gather). This makes tail latency worse, since the query waits for the slowest shard, and adding shards does not increase this query's throughput, because every shard does work for every query. Local indexes work well when the query also includes the shard key ("this customer's orders with status = open"), which hits one shard. In interviews, recognize scatter-gather as the hidden cost and design the shard key so the important queries include it.

```python
shards = [[{"id": 1, "color": "red"}, {"id": 2, "color": "blue"}],
          [{"id": 3, "color": "red"}], [{"id": 4, "color": "green"}]]
local_idx = [{} for _ in shards]
for i, docs in enumerate(shards):                      # each shard indexes only its own docs
    for d in docs: local_idx[i].setdefault(d["color"], []).append(d["id"])
hits = [doc_id for idx in local_idx for doc_id in idx.get("red", [])]   # scatter-gather
print(hits, "shards queried:", len(shards))
# Output:
# [1, 3] shards queried: 3
```

Local secondary indexes keep writes on one shard but force reads by the secondary value to scatter to every shard and gather the results.

![Local secondary indexes](/content/14_Designing_Data_Intensive_Applications/07_Sharding/diagrams/sharding-10-local-secondary-indexes.png)

*Source: [`diagrams/sharding.drawio`](/content/14_Designing_Data_Intensive_Applications/07_Sharding/diagrams/sharding.drawio), page 10.*

## Global secondary indexes

A global (term-partitioned) secondary index covers all records but is itself sharded by the indexed value, independently of the base data. All index entries for `color = red` live on one index shard, possibly divided by value range or by hash of the value. A read by secondary value goes to one index shard, which returns matching primary keys, followed by fetches of the records. DynamoDB global secondary indexes (GSIs), CockroachDB and Spanner secondary indexes, and TiDB indexes work this way.

The cost moves to writes. One record update may change entries on several index shards, possibly on other nodes, so keeping the index exactly in sync needs a distributed transaction. CockroachDB and Spanner do that, which adds write latency. DynamoDB updates GSIs asynchronously, so a query right after a write may not see it, and a GSI that cannot keep up throttles writes to the base table. Hot index values are a hazard too: a GSI on a low-cardinality attribute such as `status` puts most writes on one index partition. In interviews, contrast the two index styles in a single line: local means cheap writes and scatter reads; global means targeted reads and distributed or eventually consistent writes.

```python
import zlib
INDEX_SHARDS = 3
global_idx = [dict() for _ in range(INDEX_SHARDS)]
def index_shard(value): return zlib.crc32(value.encode()) % INDEX_SHARDS
def put(doc_id, color):                                    # may touch a different node than the doc
    global_idx[index_shard(color)].setdefault(color, []).append(doc_id)
for doc_id, color in [(1, "red"), (2, "blue"), (3, "red"), (4, "green")]:
    put(doc_id, color)
s = index_shard("red")
print("query one index shard:", s, global_idx[s]["red"])
# Output:
# query one index shard: 0 [1, 3]
```

Global secondary indexes shard the index by the indexed value, so reads hit one index shard while writes need distributed or asynchronous index updates.

![Global secondary indexes](/content/14_Designing_Data_Intensive_Applications/07_Sharding/diagrams/sharding-11-global-secondary-indexes.png)

*Source: [`diagrams/sharding.drawio`](/content/14_Designing_Data_Intensive_Applications/07_Sharding/diagrams/sharding.drawio), page 11.*

## Summary: designing a sharding scheme

Sharding spreads data and load over many nodes once one node is not enough, and the shard key decides how well it works. Key-range sharding keeps data sorted for range scans and splits ranges as they grow, but sequential keys create hot spots. Hash sharding spreads load evenly but loses range scans on the key. Avoid hash mod N; use a fixed number of shards, hash ranges or consistent hashing so that only a small fraction of data moves when nodes change. Tenant-based sharding adds isolation and residency for SaaS.

Operationally, plan for hot keys, throttled rebalancing with human oversight, and a request-routing layer with an authoritative shard map. Secondary indexes force a choice between local (cheap writes, scatter-gather reads) and global (targeted reads, costly or asynchronous writes). Cross-shard transactions are the subject of [the next topic](#14_Designing_Data_Intensive_Applications/08_Transactions). In an interview, propose the shard key from the dominant query, then test it against hot spots, range scans, secondary lookups and growth.

```text
question                                   check
does the hottest query include the key?    else scatter-gather or a global index
can one key or tenant dominate?            salting, caching, dedicated shard
do we need range scans on the key?         key-range or compound (hash, then sort)
how do we add a node?                      fixed shards / hash ranges / ring; throttle moves
who owns the shard map?                    coordination service or gossip + redirects
```

Choose a shard key from the dominant access pattern, then check it against hot spots, range scans, secondary indexes, rebalancing and routing.

![Summary: designing a sharding scheme](/content/14_Designing_Data_Intensive_Applications/07_Sharding/diagrams/sharding-12-summary-designing-a-sharding-scheme.png)

*Source: [`diagrams/sharding.drawio`](/content/14_Designing_Data_Intensive_Applications/07_Sharding/diagrams/sharding.drawio), page 12.*
