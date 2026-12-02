# Sharding — Drills

Answer each drill before reading its answer.

## Pick the shard key

A chat service stores messages and must show "the latest 50 messages in conversation X" and "older messages before a timestamp" quickly. Writes are 200,000 per second. Choose a shard key and an in-shard sort order.

**Answer**

Shard by hash of `conversation_id` and sort by `(conversation_id, sent_at)` within the shard, which is a Cassandra-style partition key plus clustering column. Both queries become a single sorted range read on one shard, and writes spread over shards because conversations are many. Sharding by `sent_at` would make one shard take every current write. Very large conversations can add a time bucket to the partition key, for example `(conversation_id, month)`. See [hash-range sharding and consistent hashing](#14_Designing_Data_Intensive_Applications/07_Sharding/concepts/hash-range-sharding-and-consistent-hashing).

## How much moves?

A cluster has 8 nodes. Estimate the fraction of keys that move when adding a 9th node under (a) hash mod N, (b) consistent hashing with many virtual nodes, (c) 1,024 fixed shards rebalanced evenly.

```python
n = 8
print(f"mod N ~{1 - 1 / (n + 1):.0%}, ring ~{1 / (n + 1):.0%}, fixed shards ~{1 / (n + 1):.0%}")
# Output:
# mod N ~89%, ring ~11%, fixed shards ~11%
```

**Answer**

Hash mod N moves about 8/9 of keys. Consistent hashing and fixed shards move only what the new node takes over, about 1/9. With fixed shards, the key-to-shard mapping never changes; only about 114 whole shards move. See [hash modulo number of nodes](#14_Designing_Data_Intensive_Applications/07_Sharding/concepts/hash-modulo-number-of-nodes).

## Find the hot spot

An IoT platform shards readings by key range on `reading_time`. Ingestion slows down as the fleet grows, and one node is at 100% CPU while the others are idle. Explain and fix.

**Answer**

Every new reading has the current timestamp, so all writes go to the last range, which is the one hot node. Make the key `(device_id, reading_time)`, or prefix it with a hash bucket of `device_id`, so writes spread across ranges while per-device time-range scans still work. See [sharding by key range](#14_Designing_Data_Intensive_Applications/07_Sharding/concepts/sharding-by-key-range).

## Relieve a hot counter

A "views" counter for one viral video receives 50,000 increments per second, and one shard can handle about 5,000. Propose two designs and their read cost.

**Answer**

(1) Salt the key into 16 sub-counters (`views:vid#0..15`), increment a random one, and read by summing all 16, which costs 16 reads per view-count query; cache the sum for a second. (2) Buffer increments in each app server for 1 second and write one aggregated increment per server per second, which turns 50,000 writes into one per server, at the cost of up to a second of lag and losing buffered counts on a crash. See [skewed workloads and relieving hot spots](#14_Designing_Data_Intensive_Applications/07_Sharding/concepts/skewed-workloads-and-relieving-hot-spots).

## Local or global index?

An e-commerce `orders` table is sharded by `order_id`. Support needs "all orders for email X" about 10 times per second; checkout writes 3,000 orders per second. Local or global secondary index on `email`?

**Answer**

A global index on `email`. A local index would scatter each support query to every shard; at 10 per second that may be tolerable with few shards, but it grows with shard count and suffers tail latency. A global index sends each lookup to one index shard. The write overhead is one extra index entry per order, acceptable at 3,000 per second, and slightly stale reads are fine for support. Alternatively, shard orders by `customer_id` so the query includes the shard key. See [global secondary indexes](#14_Designing_Data_Intensive_Applications/07_Sharding/concepts/global-secondary-indexes).

## Cascading rebalance

During a network blip, an automatic failure detector marks two healthy nodes as dead, and the cluster starts moving their shards. The extra copy traffic slows other nodes, which then also time out. What went wrong, and what settings would you change?

**Answer**

Automatic rebalancing plus an aggressive failure detector created a feedback loop. Use a longer grace period before treating a node as permanently gone (for example Elasticsearch's `index.unassigned.node_left.delayed_timeout`, default 1 minute), throttle recovery bandwidth, cap concurrent shard moves, and require operator approval for large rebalances. See [automatic versus manual rebalancing](#14_Designing_Data_Intensive_Applications/07_Sharding/concepts/automatic-versus-manual-rebalancing).

## Route the request

A client library caches the shard map. After a rebalance, a request for slot 812 goes to node C, which no longer owns it. What should C do, and what should the client do?

**Answer**

C must not serve or accept the request. It replies with a redirect naming the new owner (Redis Cluster's `MOVED 812 10.0.0.7:6379`) or forwards the request. The client retries at the new node and refreshes its cached map. If the move is in progress, a temporary redirect (`ASK`) sends just that request without updating the cache. See [request routing](#14_Designing_Data_Intensive_Applications/07_Sharding/concepts/request-routing).

## Tenant placement

A SaaS product has 5,000 tenants. The top 3 hold 60% of data, one tenant is a bank that requires EU-only storage, and the rest are small. Propose a placement.

**Answer**

Dedicated shards (or dedicated clusters) for the top 3 tenants, a dedicated EU-region shard for the bank, and pooled shards for the rest, sharded by `tenant_id` with every table keyed `(tenant_id, ...)`. Keep a tenant directory mapping tenant to shard, so a tenant can move later. See [sharding for multitenancy](#14_Designing_Data_Intensive_Applications/07_Sharding/concepts/sharding-for-multitenancy).
