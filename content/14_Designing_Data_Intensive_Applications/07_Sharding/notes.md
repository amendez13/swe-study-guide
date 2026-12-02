# Sharding

Splitting data across nodes so that each holds a part. The shard key decides balance, range scans, hot spots, rebalancing cost and how secondary indexes work.

## Key points

- **Pros and cons** — scale data and writes beyond one node; cross-shard queries, transactions and operations get harder.
- **Multitenancy** — shard by tenant for isolation and residency; dedicated shards for big tenants.
- **Key range** — sorted, range scans, splits as ranges grow; sequential keys create hot spots.
- **Hash mod N** — even, but changing N moves almost everything.
- **Fixed shard count** — many more shards than nodes; move whole shards; choose the count up front.
- **Hash ranges and consistent hashing** — about 1/N moves; virtual nodes; compound keys keep in-shard order.
- **Hot spots** — caching, salting, buffering, load-based splits, dedicated shards.
- **Rebalancing** — automatic can cascade; throttle and keep humans in the loop.
- **Routing** — any node, routing tier or smart client; authoritative shard map plus redirects.
- **Local indexes** — cheap writes, scatter-gather reads.
- **Global indexes** — targeted reads, distributed or asynchronous writes.

## Example

Compare data movement when adding a node:

```python
import hashlib
def h(k): return int(hashlib.sha1(k.encode()).hexdigest(), 16)
keys = [f"k{i}" for i in range(30_000)]
mod_moved = sum(h(k) % 6 != h(k) % 7 for k in keys) / len(keys)
print(f"mod-N: {mod_moved:.0%} moved; consistent hashing aims for {1 / 7:.0%}")
# Output:
# mod-N: 85% moved; consistent hashing aims for 14%
```

## Prerequisites

- [Topic 6](#14_Designing_Data_Intensive_Applications/06_Replication): every shard is usually replicated.
- [Topic 4](#14_Designing_Data_Intensive_Applications/04_Storage_and_Retrieval): sorted storage and indexes.
- Helpful: [choosing a shard key](#09_System_Design_Interview/08_Data_Partitioning_and_Consistent_Hashing/concepts/choosing-a-shard-key) and [hot partition mitigation](#09_System_Design_Interview/08_Data_Partitioning_and_Consistent_Hashing/concepts/hot-partition-mitigation) in the system-design course.
