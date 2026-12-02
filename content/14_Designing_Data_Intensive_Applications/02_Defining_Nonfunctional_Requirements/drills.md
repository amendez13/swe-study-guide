# Defining Nonfunctional Requirements — Drills

Answer each drill before reading its answer.

## Rewrite the requirement

Turn this product brief into measurable nonfunctional requirements: "The checkout must be fast and always up, and must never lose an order."

**Answer**

One reasonable version: p99 response time for `POST /checkout` under 400 ms at 2,000 requests per second peak, measured at the load balancer. Monthly availability of 99.95% (about 22 minutes of downtime). RPO of zero for acknowledged orders, meaning an order is acknowledged only after it is durable on two machines, and RTO under 5 minutes for losing one zone. "Always up" is not achievable, so you negotiate a number. See [functional versus nonfunctional requirements](#14_Designing_Data_Intensive_Applications/02_Defining_Nonfunctional_Requirements/concepts/functional-versus-nonfunctional-requirements).

## Predict the percentiles

Predict the mean, p50 and p90 of these ten response times before running the code.

```python
samples = [20, 22, 22, 24, 25, 25, 26, 28, 30, 2000]
s = sorted(samples)
print(sum(s) / len(s), s[len(s) // 2], s[int(0.9 * len(s))])
# Output:
# 222.2 25 2000
```

**Answer**

The mean is 222.2 ms, nearly ten times the typical request, because of one 2-second outlier. The median is 25 ms. With nearest-rank indexing, p90 lands on the outlier at 2000 ms. The mean describes no real request; percentiles show both the typical case and the tail. See [average, median and percentiles](#14_Designing_Data_Intensive_Applications/02_Defining_Nonfunctional_Requirements/concepts/average-median-and-percentiles).

## Spot the dashboard bug

A dashboard shows "fleet p99" as the average of each of 40 servers' p99 values, computed every minute and then averaged again over an hour. What is wrong, and what should it do instead?

**Answer**

Percentiles do not compose by averaging. A server with little traffic but a terrible tail counts as much as a busy one, and averaging over time smooths away the bad minutes. Export latency histograms (bucket counts) from every server, sum the buckets across servers and over the hour, and compute the percentile from the merged histogram. In Prometheus that is `histogram_quantile(0.99, sum by (le) (rate(http_request_duration_seconds_bucket[1h])))`. See [using response time metrics](#14_Designing_Data_Intensive_Applications/02_Defining_Nonfunctional_Requirements/concepts/using-response-time-metrics-slos-and-tail-amplification).

## Fan-out math

A search page queries 30 shards in parallel and waits for all of them. Each shard answers within 50 ms 99% of the time, otherwise in about 400 ms. What fraction of page loads take about 400 ms? Name two mitigations.

```python
print(f"{1 - 0.99 ** 30:.1%}")
# Output:
# 26.0%
```

**Answer**

About 26% of page loads wait for at least one slow shard. Mitigations: hedge requests (re-send to another replica of a shard after about 60 ms and take the first reply), return partial results after a deadline, reduce the fan-out by co-locating data, or fix the source of the shard tails, such as GC or compaction. See [using response time metrics](#14_Designing_Data_Intensive_Applications/02_Defining_Nonfunctional_Requirements/concepts/using-response-time-metrics-slos-and-tail-amplification).

## Choose the timeline strategy

A professional network has 40 million users. The median user follows 150 accounts; 2,000 accounts have more than 1 million followers. Users open the feed 20 times a day and post twice a week. Should timelines be computed on read or on write?

**Answer**

Reads (800 million feed opens a day) vastly outnumber posts (about 11 million a day), so fan-out on write to precomputed per-user lists makes the hot path a single lookup. Exclude the 2,000 high-follower accounts from fan-out and merge their recent posts at read time, otherwise a single post means over a million writes. Fan out only to users active in the last 30 days to avoid wasted work. See [materializing timelines](#14_Designing_Data_Intensive_Applications/02_Defining_Nonfunctional_Requirements/concepts/materializing-timelines-fan-out-on-write-versus-read).

## Utilization target

A service has a 10 ms mean service time and behaves roughly like a single queue. The SLO needs a mean response time under 40 ms. What is the highest utilization you can run at?

```python
service, target = 10, 40
print(f"max utilization {1 - service / target:.0%}")
# Output:
# max utilization 75%
```

**Answer**

From `response = service / (1 - utilization)`, utilization must stay below 75%. Plan capacity so peak load stays under that, and remember that real tails are worse than the mean. See [latency and response time](#14_Designing_Data_Intensive_Applications/02_Defining_Nonfunctional_Requirements/concepts/latency-and-response-time).

## Independent or correlated?

Classify each as an independent or a correlated fault and name the matching defense: (a) a disk failure, (b) a certificate that expires on every node at midnight, (c) a bad feature flag pushed to all regions, (d) one top-of-rack switch losing power.

**Answer**

(a) Independent, so replicate data across machines. (b) Correlated, so monitor expiry dates and automate renewal. (c) Correlated, so roll out flags gradually, region by region, with automated rollback on error-rate alerts. (d) Mostly independent at fleet level but takes out a whole rack, so spread replicas across racks and zones. See [hardware and software faults](#14_Designing_Data_Intensive_Applications/02_Defining_Nonfunctional_Requirements/concepts/hardware-and-software-faults).

## Plan a safe column rename

You must rename `customers.phone` to `customers.phone_e164` on a live database with a rolling deploy. List the steps.

**Answer**

1. Add `phone_e164` as nullable. 2. Deploy code that writes both columns and still reads `phone`. 3. Backfill `phone_e164` in batches. 4. Deploy code that reads `phone_e164`. 5. Stop writing `phone`. 6. Drop `phone` once no running version uses it. Each step is reversible until the last, and old and new code can run side by side. See [evolvability](#14_Designing_Data_Intensive_Applications/02_Defining_Nonfunctional_Requirements/concepts/evolvability-making-change-easy).
