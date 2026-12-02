# The Trouble with Distributed Systems

## Faults and partial failures

On a single computer, software is mostly deterministic: an operation either works or the machine crashes entirely, and hardware problems usually take everything down at once (a kernel panic, a blue screen). That all-or-nothing behavior is deliberate, because a computer that returns wrong results is worse than one that stops. A distributed system has no such luxury. Some parts can be broken while others work fine, which is called partial failure. A request may reach one shard but not another; a node may be up but unable to reach its peers; a disk may be slow rather than dead.

Partial failures are also nondeterministic. The same operation may succeed or fail unpredictably, and you often cannot tell which happened. That forces a different engineering style: assume faults will occur, design every component to tolerate the failure of the others, and build a reliable system out of unreliable parts, as TCP builds reliable streams on lossy IP and error-correcting codes build reliable storage on imperfect media. There is always a limit, so you must decide which faults to tolerate. In interviews, the phrase "partial failure is the defining difficulty" and examples of a gray failure (a node that answers health checks but times out on real requests) show the right mindset.

```python
import random
random.seed(11)
def call_shard(i):
    r = random.random()
    return "ok" if r < 0.8 else "slow" if r < 0.95 else "error"
print([call_shard(i) for i in range(8)])            # one request, eight shards, mixed outcomes
# Output:
# ['ok', 'ok', 'slow', 'ok', 'ok', 'ok', 'ok', 'ok']
```

Distributed systems fail partially and nondeterministically, so every component must expect and tolerate faults in the others.

![Faults and partial failures](/content/14_Designing_Data_Intensive_Applications/09_The_Trouble_with_Distributed_Systems/diagrams/distributed-trouble-1-faults-and-partial-failures.png)

*Source: [`diagrams/distributed-trouble.drawio`](/content/14_Designing_Data_Intensive_Applications/09_The_Trouble_with_Distributed_Systems/diagrams/distributed-trouble.drawio), page 1.*

## Unreliable networks and the limits of TCP

Most distributed systems in data centers and the cloud are shared-nothing machines connected by an asynchronous packet network. Such a network gives no guarantee about when, or whether, a message arrives. A request can be lost, delayed in a queue, delivered while the remote node is crashed or paused, or processed with the reply lost or delayed on the way back. From the sender's side, all of these look the same: no response yet. The only practical tool is a timeout, and when it fires you still do not know whether the remote node processed the request.

TCP helps less than people assume. It retransmits lost packets, removes duplicates and reorders within one connection, but it cannot tell you whether the remote application processed your request, only that its kernel received some bytes. If the connection breaks, unacknowledged data is gone, and reconnecting starts a new stream. TCP's own timeouts are long and tuned for congestion, not failure detection. So application-level protocols still need request IDs, idempotency and their own timeouts. QUIC improves head-of-line blocking and connection migration but does not change this. In interviews, say "TCP gives reliable bytes within a connection, not end-to-end reliable operations".

```text
client ──request──► ✗ lost                      ┐
client ──request──► server crashed               │ all look identical to the client:
client ──request──► server paused (GC)           │ "no reply within the timeout"
client ──request──► server ok ──reply──► ✗ lost  ┘
```

The network can lose or delay any message, so a missing reply never tells you what happened, and TCP does not make operations reliable end to end.

![Unreliable networks and the limits of TCP](/content/14_Designing_Data_Intensive_Applications/09_The_Trouble_with_Distributed_Systems/diagrams/distributed-trouble-2-unreliable-networks-and-the-limits-of-tcp.png)

*Source: [`diagrams/distributed-trouble.drawio`](/content/14_Designing_Data_Intensive_Applications/09_The_Trouble_with_Distributed_Systems/diagrams/distributed-trouble.drawio), page 2.*

## Network faults in practice and partitions

Network faults are not rare corner cases. Studies of data centers have reported frequent failures of switches, links and load balancers, often caused by misconfiguration during maintenance rather than hardware. Cloud networks add their own surprises: EC2 instances have experienced transient packet loss and latency spikes, and whole availability zones have lost connectivity. Even in well-run networks, a network interface can fail in one direction only, dropping inbound packets while outbound ones go through.

A network partition (netsplit) is a fault in which one part of the network cannot reach another, while both parts keep running. Partitions are dangerous because both sides may keep accepting writes, the [split brain](#09_System_Design_Interview/15_Distributed_System_Failure_Modes/concepts/split-brain) problem. Your software must behave correctly when partitions happen, even if they are rare. You do not have to tolerate every fault, but you must know how the system reacts and test it, because untested fault-handling paths behave unpredictably. In interviews, ask "what happens when this link partitions?" for each critical arrow and say whether the system stops (consistency) or diverges (availability), which is the [CAP trade-off](#14_Designing_Data_Intensive_Applications/10_Consistency_and_Consensus/concepts/the-cap-theorem-and-the-cost-of-linearizability).

```python
nodes = {"a": "zone1", "b": "zone1", "c": "zone2", "d": "zone2", "e": "zone2"}
partitioned = {("zone1", "zone2")}
def can_talk(x, y):
    zx, zy = nodes[x], nodes[y]
    return zx == zy or ((zx, zy) not in partitioned and (zy, zx) not in partitioned)
side_a = [n for n in nodes if can_talk("a", n)]
print(side_a, "majority" if len(side_a) > len(nodes) // 2 else "minority")
# Output:
# ['a', 'b'] minority
```

Network faults, including partitions where both sides keep running, happen regularly in practice, so systems must define and test how they behave during them.

![Network faults in practice and partitions](/content/14_Designing_Data_Intensive_Applications/09_The_Trouble_with_Distributed_Systems/diagrams/distributed-trouble-3-network-faults-in-practice-and-partitions.png)

*Source: [`diagrams/distributed-trouble.drawio`](/content/14_Designing_Data_Intensive_Applications/09_The_Trouble_with_Distributed_Systems/diagrams/distributed-trouble.drawio), page 3.*

## Fault detection

Many systems must detect failed nodes: a load balancer must stop sending traffic to a dead instance, and a replicated database must promote a new leader. Sometimes the network gives clear feedback. If the machine is reachable but no process listens on the port, the OS replies with a TCP RST. If the process crashed but the OS runs, a script can notify peers. A switch can report that a link is down. Most of the time, though, you get nothing back and must rely on timeouts.

Rapid feedback is not reliable either: a node may acknowledge a request and then crash before processing it, so applications still need end-to-end confirmation. Production systems use heartbeats with timeouts, adaptive detectors such as the phi accrual failure detector used by Cassandra and Akka (it outputs a suspicion level based on observed heartbeat intervals rather than a yes/no), and gossip-based membership such as SWIM in Consul and Serf, which uses indirect probes through other nodes to avoid false positives caused by one bad link. In interviews, explain that "dead" really means "has not responded in time" and that a false positive can trigger an expensive failover or rebalancing.

```python
import statistics
intervals = [1.0, 1.1, 0.9, 1.0, 1.2, 1.0, 0.95]        # observed heartbeat gaps (seconds)
mean, sd = statistics.mean(intervals), statistics.stdev(intervals)
def suspicion(silence):                                # z-score style stand-in for phi accrual
    return (silence - mean) / sd
for silence in (1.1, 1.5, 3.0):
    print(silence, "suspect" if suspicion(silence) > 4 else "alive", round(suspicion(silence), 1))
# Output:
# 1.1 alive 0.8
# 1.5 suspect 4.8
# 3.0 suspect 19.9
```

Failure detection mostly means timeouts on silence, which cannot distinguish a dead node from a slow one, so detectors trade speed against false positives.

![Fault detection](/content/14_Designing_Data_Intensive_Applications/09_The_Trouble_with_Distributed_Systems/diagrams/distributed-trouble-4-fault-detection.png)

*Source: [`diagrams/distributed-trouble.drawio`](/content/14_Designing_Data_Intensive_Applications/09_The_Trouble_with_Distributed_Systems/diagrams/distributed-trouble.drawio), page 4.*

## Timeouts and unbounded delays

How long should a timeout be? Short timeouts detect failures quickly but declare nodes dead when they are merely slow. If the node was actually working, its work may be done twice, and moving its load to other nodes can overload them and cause a cascading failure. Long timeouts mean users wait a long time before anything recovers. If the network had a guaranteed maximum delay d and nodes always replied within r, then 2d + r would be a perfect timeout. Real networks have no such bound.

Most delay variability comes from queueing. When several senders transmit to the same destination at once, the switch queues packets and drops them when its buffer fills (TCP then backs off and retransmits). On the receiving machine, a busy CPU queues incoming requests. In virtualized environments a VM may be paused while another tenant uses the CPU. TCP flow and congestion control queue data at the sender. Batch jobs on shared hardware create noisy neighbors. A practical approach is to measure the round-trip time distribution and set timeouts from it, or to adapt them automatically as TCP's retransmission timer does. Pair timeouts with retry budgets and jittered exponential backoff so retries do not pile on. In interviews, mention [timeouts and retries](#09_System_Design_Interview/15_Distributed_System_Failure_Modes/concepts/timeouts-and-retries) with jitter and a total deadline.

```python
import random
random.seed(5)
def backoff(attempt, base=0.1, cap=5.0):                # "full jitter" exponential backoff
    return random.uniform(0, min(cap, base * 2 ** attempt))
print([round(backoff(a), 2) for a in range(6)])
# Output:
# [0.06, 0.15, 0.32, 0.75, 1.18, 2.95]
```

Network and processing delays are unbounded because of queueing, so set timeouts from measured latency distributions and retry with jittered exponential backoff.

![Timeouts and unbounded delays](/content/14_Designing_Data_Intensive_Applications/09_The_Trouble_with_Distributed_Systems/diagrams/distributed-trouble-5-timeouts-and-unbounded-delays.png)

*Source: [`diagrams/distributed-trouble.drawio`](/content/14_Designing_Data_Intensive_Applications/09_The_Trouble_with_Distributed_Systems/diagrams/distributed-trouble.drawio), page 5.*

## Synchronous versus asynchronous networks

A fixed-line telephone network is synchronous: a call reserves a fixed amount of bandwidth (a circuit) along the entire path for its whole duration, so delay is bounded and there is no queueing. Data center and internet networks are packet-switched: they share bandwidth dynamically, and packets queue when links are busy. Why not build data networks like circuits to make delay predictable? Because data traffic is bursty. A file transfer or web page wants as much bandwidth as possible for a short time and none afterwards, so reserving a fixed circuit would waste capacity. Packet switching maximizes utilization and makes latency variable.

The trade-off is cost versus predictability: static partitioning gives guaranteed latency and lower utilization, while dynamic sharing gives better utilization and unbounded delay. The same trade-off appears with CPUs (dedicated cores versus overcommitted VMs). Some hybrids exist: quality of service markings, rate limiting, admission control and dedicated links or reserved instances for critical traffic reduce variability, and protocols such as ATM once combined circuit and packet switching. In general, though, you must assume congestion, queueing and unbounded delays. In interviews, this explains why "just make the network reliable" is not an option, and why timeouts must be chosen empirically.

```text
                     circuit-switched (telephony)    packet-switched (Ethernet/IP)
bandwidth            reserved per connection         shared on demand
delay                bounded, constant               variable, unbounded (queues)
utilization          low for bursty traffic          high
failure detection    simple timeouts work            timeouts are guesses
```

Packet-switched networks share bandwidth for high utilization, which makes delays unbounded, so systems cannot rely on predictable network latency.

![Synchronous versus asynchronous networks](/content/14_Designing_Data_Intensive_Applications/09_The_Trouble_with_Distributed_Systems/diagrams/distributed-trouble-6-synchronous-versus-asynchronous-networks.png)

*Source: [`diagrams/distributed-trouble.drawio`](/content/14_Designing_Data_Intensive_Applications/09_The_Trouble_with_Distributed_Systems/diagrams/distributed-trouble.drawio), page 6.*

## Time-of-day versus monotonic clocks

Computers have two different kinds of clocks. A time-of-day (wall-clock) clock returns the current date and time, such as Unix time (seconds since 1970) from `clock_gettime(CLOCK_REALTIME)` or Python's `time.time()`. It is usually synchronized with NTP, which means it can jump: NTP may step it backwards if it was ahead, and leap seconds have historically caused repeated seconds or kernel bugs. Its resolution and accuracy also vary. That makes wall-clock time unsuitable for measuring elapsed time.

A monotonic clock (`CLOCK_MONOTONIC`, `System.nanoTime()` in Java, Python's `time.monotonic()`) only ever moves forward. Its absolute value is meaningless, such as nanoseconds since boot, so comparing it across machines makes no sense, but the difference between two readings on the same machine is a reliable duration. NTP may slew its rate slightly, by up to 0.05%, but never jumps it. Use monotonic clocks for timeouts, latency measurement, rate limiting and lease durations, and wall-clock time only for timestamps that humans read or that you store. In interviews, a classic bug is computing a timeout as `time.time() - start`, which goes negative or huge when the clock steps.

```python
import time
start_wall, start_mono = time.time(), time.monotonic()
sum(range(200_000))                                      # some work
elapsed = time.monotonic() - start_mono                  # correct way to time it
print(elapsed >= 0, type(start_wall).__name__, time.get_clock_info("monotonic").adjustable)
# Output:
# True float False
```

Use monotonic clocks for durations and timeouts on one machine, and wall clocks only for timestamps, because wall clocks can jump.

![Time-of-day versus monotonic clocks](/content/14_Designing_Data_Intensive_Applications/09_The_Trouble_with_Distributed_Systems/diagrams/distributed-trouble-7-time-of-day-versus-monotonic-clocks.png)

*Source: [`diagrams/distributed-trouble.drawio`](/content/14_Designing_Data_Intensive_Applications/09_The_Trouble_with_Distributed_Systems/diagrams/distributed-trouble.drawio), page 7.*

## Clock synchronization and accuracy

Monotonic clocks need no synchronization, but time-of-day clocks must be set from an external source, and the methods are less accurate than most people assume. The quartz oscillator in a typical server drifts, and Google's assumption for its servers is up to 200 ppm, about 17 seconds per day, if never corrected. NTP corrects this by polling servers over the network, so its accuracy is limited by network delay, typically within a few milliseconds on a good LAN and tens of milliseconds or worse over the internet, with spikes during congestion. A misconfigured or firewalled NTP client can drift for days unnoticed.

Leap seconds made minutes 59 or 61 seconds long and crashed systems; most large operators now smear them over hours, and in 2022 the timekeeping authorities agreed to stop adding leap seconds by 2035. Better accuracy is possible: PTP (Precision Time Protocol) with hardware timestamping reaches sub-microsecond accuracy, and cloud providers offer precise time services (AWS Time Sync Service with microsecond-level accuracy on supported instances, and Google's TrueTime internally). Financial regulations such as MiFID II require clocks within 100 microseconds of UTC for high-frequency trading. In interviews, treat clock offset as an unknown number of milliseconds and monitor it (`chronyc tracking`).

```python
drift_ppm = 200
seconds_per_day = 86_400
print(f"{drift_ppm}ppm drift = {drift_ppm * 1e-6 * seconds_per_day:.1f} s/day without correction")
print(f"NTP-corrected offset ~5 ms means ordering events < 10 ms apart across nodes is guesswork")
# Output:
# 200ppm drift = 17.3 s/day without correction
# NTP-corrected offset ~5 ms means ordering events < 10 ms apart across nodes is guesswork
```

Clocks drift and NTP corrects them only to within network-delay accuracy, so treat cross-machine time differences as uncertain by milliseconds.

![Clock synchronization and accuracy](/content/14_Designing_Data_Intensive_Applications/09_The_Trouble_with_Distributed_Systems/diagrams/distributed-trouble-8-clock-synchronization-and-accuracy.png)

*Source: [`diagrams/distributed-trouble.drawio`](/content/14_Designing_Data_Intensive_Applications/09_The_Trouble_with_Distributed_Systems/diagrams/distributed-trouble.drawio), page 8.*

## Relying on synchronized clocks

Using timestamps from different machines to order events is risky. If node A writes x = 1 at 42.004 by its clock, and node B, whose clock is 3 ms slow, later writes x = 2 at 42.003, last write wins keeps x = 1 and silently drops the causally later write. Cassandra and other LWW systems behave exactly this way. Clock skew also breaks timestamps for "newest" comparisons and for expiring data. Logical clocks, which count events instead of seconds, order events safely (see [logical clocks](#14_Designing_Data_Intensive_Applications/10_Consistency_and_Consensus/concepts/logical-clocks-lamport-and-hybrid)).

A clock reading is really a range: with NTP it might be "now ± 10 ms". Most APIs hide that uncertainty, but Google's TrueTime exposes it as an interval `[earliest, latest]` backed by GPS receivers and atomic clocks in each data center, typically a few milliseconds wide. Spanner uses this to create globally ordered snapshots: a transaction picks a commit timestamp and then waits until the uncertainty interval has passed (commit wait) before making its writes visible, so any transaction that starts later is guaranteed a larger timestamp. That is how it provides snapshot reads across data centers. CockroachDB uses hybrid logical clocks plus a maximum clock offset (500 ms by default) and restarts reads that hit uncertainty. In interviews, explain that clock-based ordering needs explicit uncertainty bounds, and that a node whose clock drifts beyond them must stop serving.

```python
def lww(writes): return max(writes)[1]                  # (timestamp, value)
true_order = ["x=1 (node A)", "x=2 (node B, later)"]
writes = [(42.004, "x=1"), (42.003, "x=2")]             # B's clock runs 3 ms slow
print("intended:", true_order[-1], "| LWW keeps:", lww(writes))
earliest, latest = 100.000, 100.007                     # TrueTime-style interval
print(f"commit wait {(latest - earliest) * 1000:.0f} ms before the write becomes visible")
# Output:
# intended: x=2 (node B, later) | LWW keeps: x=1
# commit wait 7 ms before the write becomes visible
```

Timestamps from different machines cannot order events safely unless the system knows and waits out the clock uncertainty, as Spanner's TrueTime commit wait does.

![Relying on synchronized clocks](/content/14_Designing_Data_Intensive_Applications/09_The_Trouble_with_Distributed_Systems/diagrams/distributed-trouble-9-relying-on-synchronized-clocks.png)

*Source: [`diagrams/distributed-trouble.drawio`](/content/14_Designing_Data_Intensive_Applications/09_The_Trouble_with_Distributed_Systems/diagrams/distributed-trouble.drawio), page 9.*

## Process pauses

A node can stop executing for a surprisingly long time and then continue as if nothing happened. Causes include stop-the-world garbage collection pauses (seconds in badly tuned JVMs), a VM being suspended or live-migrated, a laptop lid closing, the OS switching to another thread under CPU contention, synchronous disk I/O on a slow or network-attached disk, page faults when memory is swapped, and `SIGSTOP`. The paused code does not notice: it may check that its lease is valid, pause for 15 seconds, then write as if it still holds the lease.

So code on one node cannot assume time passes evenly between two of its own instructions. Hard real-time systems, such as aircraft control, provide response time guarantees with real-time operating systems, preallocated memory, no garbage collection and worst-case execution time analysis, which is too expensive for general data systems. Practical mitigations: tune or avoid GC pauses (ZGC and Shenandoah in Java keep pauses in milliseconds; Go's GC is concurrent; Rust and C++ have no tracing GC); treat a planned GC like a brief outage by draining traffic from the node first; restart processes periodically before old-generation GC is needed; and use [fencing tokens](#14_Designing_Data_Intensive_Applications/09_The_Trouble_with_Distributed_Systems/concepts/distributed-locks-leases-and-fencing) so a paused node's late writes are rejected. In interviews, use GC pauses as the canonical example of why a lease is not enough.

```python
lease_expires = 10.0                       # seconds on the monotonic clock
now = 9.5
if now < lease_expires:                    # check passes...
    now += 15.0                            # ...then a 15 s stop-the-world pause
    action = "write" if True else None     # code continues, unaware of the pause
print(f"wrote at t={now}, lease expired at {lease_expires}: stale={now > lease_expires}")
# Output:
# wrote at t=24.5, lease expired at 10.0: stale=True
```

A process can pause for seconds at any instruction without noticing, so time-based checks such as lease validity must be backed by fencing.

![Process pauses](/content/14_Designing_Data_Intensive_Applications/09_The_Trouble_with_Distributed_Systems/diagrams/distributed-trouble-10-process-pauses.png)

*Source: [`diagrams/distributed-trouble.drawio`](/content/14_Designing_Data_Intensive_Applications/09_The_Trouble_with_Distributed_Systems/diagrams/distributed-trouble.drawio), page 10.*

## Knowledge, truth and the majority

A node in a distributed system cannot know anything for certain. It knows only the messages it has received, which may be delayed, and its own state, which may be stale after a pause. It cannot even trust its own judgment about itself: a node may believe it is the leader while the rest of the cluster has elected another one. Examples include a node whose outgoing messages are dropped while incoming ones arrive, so others declare it dead while it keeps working; and a node that paused for 30 seconds and returns to find itself declared dead.

So decisions are made by a quorum, a vote among nodes, usually an absolute majority. If a majority declares a node dead, it is dead for the purposes of the system, even if it is still running, and it must accept that. Because any two majorities overlap, there cannot be two conflicting decisions at once, which is what makes majorities useful for electing leaders and committing writes. A three-node cluster tolerates one failure, a five-node cluster two. Consensus algorithms (Raft, Paxos, ZAB) build on this. In interviews, the phrase "the truth is defined by the majority" and an explanation of why clusters use odd sizes show solid understanding.

```python
def tolerates(n): return (n - 1) // 2
for n in (2, 3, 4, 5, 7):
    print(f"{n} nodes: majority {n // 2 + 1}, tolerates {tolerates(n)} failures")
# Output:
# 2 nodes: majority 2, tolerates 0 failures
# 3 nodes: majority 2, tolerates 1 failures
# 4 nodes: majority 3, tolerates 1 failures
# 5 nodes: majority 3, tolerates 2 failures
# 7 nodes: majority 4, tolerates 3 failures
```

No node can trust its own view, so distributed systems decide by majority quorums, whose overlap prevents two conflicting decisions.

![Knowledge, truth and the majority](/content/14_Designing_Data_Intensive_Applications/09_The_Trouble_with_Distributed_Systems/diagrams/distributed-trouble-11-knowledge-truth-and-the-majority.png)

*Source: [`diagrams/distributed-trouble.drawio`](/content/14_Designing_Data_Intensive_Applications/09_The_Trouble_with_Distributed_Systems/diagrams/distributed-trouble.drawio), page 11.*

## Distributed locks, leases and fencing

Often a system needs exactly one of something: one leader per shard, one holder of a lock on a file, one owner of a username. A common tool is a lease, a lock with a timeout, granted by a coordination service such as ZooKeeper, etcd or Consul. The holder must renew it before it expires, and if the holder dies the lease lapses and someone else can take it. The trap is that a holder can pause (GC, VM migration) past its lease expiry, wake up, still believe it holds the lease, and write. Meanwhile another client has acquired the lease and is writing too, corrupting data. This is a "zombie" holder, and delayed network packets cause the same problem.

The fix is fencing. Every time the lock service grants the lease, it also returns a fencing token, a number that increases with each grant (etcd's revision, ZooKeeper's `zxid` or znode version). The client includes the token with every write, and the storage service rejects any write with a token lower than the highest it has seen. The zombie's late write carries an old token and is rejected. This requires the storage to check tokens; with multiple storage replicas, each replica must check, or writes go through a consensus layer that orders them. Redis-based locks (Redlock) are criticized for lacking fencing tokens. In interviews, "lease plus fencing token checked by the resource" is the expected answer to "how do you implement a distributed lock?" See also [distributed locks](#09_System_Design_Interview/16_Transactions_and_Concurrency_Control/concepts/distributed-locks).

```python
class Storage:
    def __init__(self): self.max_token, self.data = 0, []
    def write(self, token, value):
        if token < self.max_token: return f"rejected stale token {token}"
        self.max_token = token; self.data.append(value); return "ok"
s = Storage()
token_a = 117                                   # client A gets the lease, then pauses
token_b = 118                                   # lease expires; client B gets the next token
print(s.write(token_b, "B's write")); print(s.write(token_a, "A's late write"))
# Output:
# ok
# rejected stale token 117
```

Leases alone fail when a holder pauses past expiry, so every grant carries a monotonically increasing fencing token and the storage rejects writes with older tokens.

![Distributed locks, leases and fencing](/content/14_Designing_Data_Intensive_Applications/09_The_Trouble_with_Distributed_Systems/diagrams/distributed-trouble-12-distributed-locks-leases-and-fencing.png)

*Source: [`diagrams/distributed-trouble.drawio`](/content/14_Designing_Data_Intensive_Applications/09_The_Trouble_with_Distributed_Systems/diagrams/distributed-trouble.drawio), page 12.*

## Byzantine faults

Fencing assumes nodes are honest but unreliable: they may be slow or crash, but they do not lie. A Byzantine fault is a node that behaves arbitrarily, sending corrupted or contradictory messages, claiming to have data it does not, or deliberately cheating. A Byzantine fault-tolerant (BFT) system keeps working correctly even if some nodes are faulty in this way; classic results show that tolerating f such nodes needs more than 3f nodes in total (for example 4 nodes to tolerate 1), rather than 2f + 1 for crash faults.

BFT matters when parties do not trust each other: blockchains and cryptocurrencies, some aerospace systems where radiation can corrupt memory, and multi-organization systems. In a company's own data center, nodes are run by one organization, so BFT is usually not worth its large cost in messages and complexity. It also does not help against the most common source of "lying", software bugs, because every node runs the same buggy code. Weak forms of lying are still worth defending against cheaply: checksums in network protocols and on disk (TCP's 16-bit checksum misses some corruption, so many systems add CRC32C), validating user input, and sanity-checking NTP responses from several servers. In interviews, state the assumption ("nodes are crash-faulty, not Byzantine") and mention checksums.

```python
import zlib
payload = b'{"account": 7, "delta": -500}'
crc = zlib.crc32(payload)
corrupted = payload.replace(b"-500", b"-900")         # a flipped byte in transit or on disk
print(zlib.crc32(payload) == crc, zlib.crc32(corrupted) == crc)
print("BFT nodes needed to tolerate 1 liar:", 3 * 1 + 1)
# Output:
# True False
# BFT nodes needed to tolerate 1 liar: 4
```

Byzantine faults are arbitrary or malicious behavior, which needs more than 3f nodes to tolerate; inside one organization, checksums and input validation are usually enough.

![Byzantine faults](/content/14_Designing_Data_Intensive_Applications/09_The_Trouble_with_Distributed_Systems/diagrams/distributed-trouble-13-byzantine-faults.png)

*Source: [`diagrams/distributed-trouble.drawio`](/content/14_Designing_Data_Intensive_Applications/09_The_Trouble_with_Distributed_Systems/diagrams/distributed-trouble.drawio), page 13.*

## System models

To reason about algorithms, we describe what faults they must tolerate with a system model. Timing models: the synchronous model assumes bounded network delay, pause time and clock error, which is unrealistic; the asynchronous model makes no timing assumptions at all and has no clocks, which is very restrictive; the partially synchronous model says the system behaves synchronously most of the time but sometimes exceeds the bounds, which is the realistic one. Node failure models: crash-stop (a node fails and never returns), crash-recovery (a node may crash and later return, with durable storage surviving and memory lost), and Byzantine (arbitrary behavior).

Most practical algorithms, Raft and Paxos included, assume partial synchrony with crash-recovery nodes. Models are simplifications, and reality can violate them: durable storage may be wiped or corrupted, a node may forget data it promised to keep, a disk firmware bug may ignore `fsync`, or the network may be asymmetrical. When an assumption is broken, a proven algorithm can fail. Engineers handle this by stating assumptions, adding defensive checks (checksums, assertions that log and stop), and testing beyond the model. In interviews, naming the system model, such as "partially synchronous, crash-recovery, no Byzantine faults", before describing an algorithm is a strong senior signal.

```text
timing model           assumes                           realistic?
synchronous            bounded delay, pauses, clock skew  no
partially synchronous  bounds hold most of the time       yes (Raft, Paxos)
asynchronous           no timing assumptions, no clocks   too restrictive

node model             crash-stop | crash-recovery (Raft, Paxos) | Byzantine (blockchains)
```

A system model states the timing and failure assumptions an algorithm relies on; most real systems assume partial synchrony and crash-recovery nodes.

![System models](/content/14_Designing_Data_Intensive_Applications/09_The_Trouble_with_Distributed_Systems/diagrams/distributed-trouble-14-system-models.png)

*Source: [`diagrams/distributed-trouble.drawio`](/content/14_Designing_Data_Intensive_Applications/09_The_Trouble_with_Distributed_Systems/diagrams/distributed-trouble.drawio), page 14.*

## Correctness: safety and liveness

An algorithm is correct within a system model if it satisfies its stated properties in every execution the model allows. Take leader election: "at most one leader per term" and "a log entry, once committed, is never lost" are one kind of property; "if a majority is up and can communicate, a leader is eventually elected" is another. A safety property says nothing bad ever happens. If it is violated, there is a specific moment where it broke, and the damage cannot be undone. A liveness property says something good eventually happens. It may not hold right now, but it could still become true later; the word "eventually" is the usual hint.

Distributed algorithms usually require safety to hold always, even if every node crashes or the network misbehaves forever, while liveness may depend on conditions such as "a majority of nodes are up and the network eventually recovers". Raft never elects two leaders in the same term (safety), but it may fail to elect any leader during a long partition (liveness). Mapping a proof to reality needs care: an algorithm proven correct in the crash-recovery model can still break if a disk silently loses data. In interviews, separate the "never" guarantees from the "eventually" ones; it clarifies what happens during outages.

```python
trace = [(1, "n1"), (2, "n3"), (2, "n2")]               # (term, node that became leader) from a buggy election
seen = {}
for step, (term, node) in enumerate(trace):
    if term in seen and seen[term] != node:
        print(f"safety violated at step {step}: term {term} has leaders {seen[term]} and {node}")
        break
    seen[term] = node
# Output:
# safety violated at step 2: term 2 has leaders n3 and n2
```

Safety properties say nothing bad ever happens and must hold under all faults, while liveness properties say something good eventually happens and may wait for faults to clear.

![Correctness: safety and liveness](/content/14_Designing_Data_Intensive_Applications/09_The_Trouble_with_Distributed_Systems/diagrams/distributed-trouble-15-correctness-safety-and-liveness.png)

*Source: [`diagrams/distributed-trouble.drawio`](/content/14_Designing_Data_Intensive_Applications/09_The_Trouble_with_Distributed_Systems/diagrams/distributed-trouble.drawio), page 15.*

## Model checking and specification languages

Distributed algorithms are notoriously hard to get right by inspection, because bugs appear only in rare interleavings of messages, crashes and timeouts. Formal methods help. You write a precise specification of the algorithm in a language such as TLA+, P or FizzBee, state the safety and liveness properties as invariants, and a model checker explores every possible interleaving of a small configuration (say three nodes and two messages) to find a sequence that violates an invariant. When it does, it prints a concrete step-by-step counterexample.

This finds deep bugs early. Amazon has used TLA+ for S3, DynamoDB and other services since around 2011 and reported finding subtle bugs that tests had missed; Microsoft used it for Azure Cosmos DB's consistency levels; MongoDB and Elastic used it for their replication protocols. The limits are that the model is not the code, so the implementation can diverge from the specification, and state spaces explode, so only small configurations can be checked exhaustively. Lightweight approaches, such as property-based testing with Hypothesis or QuickCheck that generate random operation sequences and check invariants, apply similar ideas directly to real code. In interviews, mentioning TLA+ for a novel coordination protocol is a strong signal.

```python
import itertools
# Exhaustively check every interleaving of two "read then write +1" clients (a tiny model checker).
steps = [("A", "read"), ("A", "write"), ("B", "read"), ("B", "write")]
bad = 0
for order in itertools.permutations(steps):
    if [s for s in order if s[0] == "A"] != steps[:2] or [s for s in order if s[0] == "B"] != steps[2:]:
        continue                                  # keep each client's own order
    x, local = 0, {}
    for client, op in order:
        if op == "read": local[client] = x
        else: x = local[client] + 1
    bad += x != 2
print("interleavings violating x == 2:", bad, "of 6")
# Output:
# interleavings violating x == 2: 4 of 6
```

Model checkers such as TLA+'s explore every interleaving of a small specification to find invariant violations that ordinary tests almost never hit.

![Model checking and specification languages](/content/14_Designing_Data_Intensive_Applications/09_The_Trouble_with_Distributed_Systems/diagrams/distributed-trouble-16-model-checking-and-specification-languages.png)

*Source: [`diagrams/distributed-trouble.drawio`](/content/14_Designing_Data_Intensive_Applications/09_The_Trouble_with_Distributed_Systems/diagrams/distributed-trouble.drawio), page 16.*

## Fault injection and deterministic simulation testing

Fault injection tests the real system by deliberately breaking things: kill processes, pause them with `SIGSTOP`, drop or delay packets with `tc netem` or iptables, partition the network, fill disks, skew clocks. Chaos engineering tools such as Netflix's Chaos Monkey, Gremlin, AWS Fault Injection Service and Chaos Mesh do this in staging or production. Jepsen, created by Kyle Kingsbury, combines fault injection with a checker that records client operations and verifies them against a consistency model; it has found data-loss and isolation bugs in MongoDB, Elasticsearch, etcd, CockroachDB, Redis and many others.

Deterministic simulation testing (DST) goes further. The whole distributed system runs in a single process with simulated network, disk and clock, all driven by one seeded random number generator. A test runs millions of randomized scenarios with injected faults, and any failure can be replayed exactly from its seed. FoundationDB was built this way from the start, and TigerBeetle, Antithesis (a commercial platform), and Rust frameworks such as madsim use the approach. DST requires the code to route every source of nondeterminism (time, randomness, I/O, thread scheduling) through injectable interfaces. In interviews, say that you would test failover and partitions continuously, not only once.

```python
import random
def simulate(seed):
    rng = random.Random(seed)                       # all nondeterminism comes from the seed
    delivered, dropped = 0, 0
    for _ in range(100):
        if rng.random() < 0.1: dropped += 1         # injected network fault
        else: delivered += 1
    return delivered, dropped
print(simulate(42), simulate(42) == simulate(42))   # a failing seed replays exactly
# Output:
# (87, 13) True
```

Fault injection breaks the real system on purpose, and deterministic simulation runs it under seeded, replayable faults so rare bugs can be found and reproduced.

![Fault injection and deterministic simulation testing](/content/14_Designing_Data_Intensive_Applications/09_The_Trouble_with_Distributed_Systems/diagrams/distributed-trouble-17-fault-injection-and-deterministic-simulation.png)

*Source: [`diagrams/distributed-trouble.drawio`](/content/14_Designing_Data_Intensive_Applications/09_The_Trouble_with_Distributed_Systems/diagrams/distributed-trouble.drawio), page 17.*

## Summary: designing for distrust

Distributed systems face problems that single machines never show. Packets can be lost or delayed without bound, replies can vanish, and you cannot tell a dead node from a slow one, so timeouts are guesses tuned from measurements. Clocks drift and jump; use monotonic clocks for durations and do not order cross-node events by wall-clock time unless the system knows its clock uncertainty, as Spanner does. Processes pause for seconds at any point, so a lease check is not enough; fence writes with increasing tokens.

Because no node can trust its own view, decisions are made by majority quorums. State a system model (partially synchronous, crash-recovery, non-Byzantine is typical), distinguish safety from liveness, and test beyond the model with model checking, fault injection and deterministic simulation. In interviews, these ideas show up as follow-up questions: "what if the network partitions?", "what if the leader pauses?", "what if clocks disagree?". Each has a crisp answer here. [The next topic](#14_Designing_Data_Intensive_Applications/10_Consistency_and_Consensus) builds stronger guarantees on top of these unreliable parts.

```text
problem                   consequence                     defense
lost / delayed messages   unknown outcome                 timeouts, idempotent retries, backoff
dead vs slow node         false failovers                 adaptive detectors, grace periods
clock skew and jumps      wrong ordering, broken timeouts monotonic clocks, logical clocks, TrueTime
process pauses            zombie leaders                  leases + fencing tokens
no node knows the truth   split brain                     majority quorums, consensus
untested fault paths      surprises in production         TLA+, Jepsen, chaos, DST
```

Assume messages, clocks and processes are all unreliable, decide by majority, fence stale actors, and test fault handling deliberately.

![Summary: designing for distrust](/content/14_Designing_Data_Intensive_Applications/09_The_Trouble_with_Distributed_Systems/diagrams/distributed-trouble-18-summary-designing-for-distrust.png)

*Source: [`diagrams/distributed-trouble.drawio`](/content/14_Designing_Data_Intensive_Applications/09_The_Trouble_with_Distributed_Systems/diagrams/distributed-trouble.drawio), page 18.*
