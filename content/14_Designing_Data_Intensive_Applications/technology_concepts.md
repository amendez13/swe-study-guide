# Designing Data-Intensive Applications

Learn how databases, replication, sharding, transactions, consensus, batch jobs and stream processors really work, and how to reason about their trade-offs in a design review or a senior interview. The topics follow the chapter order of *Designing Data-Intensive Applications*, 2nd edition (Kleppmann and Riccomini, O'Reilly). All explanations, examples, snippets and drills are original and lean on the public documentation of the systems they name: PostgreSQL, MySQL/InnoDB, SQLite, RocksDB, Kafka, Cassandra, DynamoDB, Spanner, CockroachDB, etcd, ZooKeeper, Flink, Spark and Debezium.

## How to use this course

1. Read a concept card. Each card defines the idea, shows how a real system implements it, names the trade-offs and ends with a one-sentence recap.
2. Run the snippet on the card and change one thing to see what breaks.
3. Open the Drills tab and answer each drill before you read its answer. Drills link back to the card they test.
4. Use the Notes tab as a one-page review before an interview.

## Course plan

- [Part 1 · Foundations of data systems](#14_Designing_Data_Intensive_Applications/01_Trade_Offs_in_Data_Systems_Architecture), topics 1–5
  - [1. Trade-offs in data systems architecture](#14_Designing_Data_Intensive_Applications/01_Trade_Offs_in_Data_Systems_Architecture): operational versus analytical, cloud versus self-hosting, distributed versus single-node
  - [2. Defining nonfunctional requirements](#14_Designing_Data_Intensive_Applications/02_Defining_Nonfunctional_Requirements): percentiles, reliability, scalability, maintainability
  - [3. Data models and query languages](#14_Designing_Data_Intensive_Applications/03_Data_Models_and_Query_Languages): relational, document, graph, event sourcing, DataFrames
  - [4. Storage and retrieval](#14_Designing_Data_Intensive_Applications/04_Storage_and_Retrieval): LSM-trees, B-trees, column stores, full-text and vector indexes
  - [5. Encoding and evolution](#14_Designing_Data_Intensive_Applications/05_Encoding_and_Evolution): JSON, Protocol Buffers, Avro, RPC, workflows, messaging
- [Part 2 · Distributed data](#14_Designing_Data_Intensive_Applications/06_Replication), topics 6–10
  - [6. Replication](#14_Designing_Data_Intensive_Applications/06_Replication): single-leader, multi-leader, leaderless, conflicts
  - [7. Sharding](#14_Designing_Data_Intensive_Applications/07_Sharding): key-range and hash sharding, rebalancing, routing, secondary indexes
  - [8. Transactions](#14_Designing_Data_Intensive_Applications/08_Transactions): isolation levels, anomalies, serializability, two-phase commit
  - [9. The trouble with distributed systems](#14_Designing_Data_Intensive_Applications/09_The_Trouble_with_Distributed_Systems): networks, clocks, pauses, fencing, system models
  - [10. Consistency and consensus](#14_Designing_Data_Intensive_Applications/10_Consistency_and_Consensus): linearizability, logical clocks, consensus, coordination services
- [Part 3 · Derived data](#14_Designing_Data_Intensive_Applications/11_Batch_Processing), topics 11–13
  - [11. Batch processing](#14_Designing_Data_Intensive_Applications/11_Batch_Processing): Unix pipelines, MapReduce, dataflow engines, shuffles, joins
  - [12. Stream processing](#14_Designing_Data_Intensive_Applications/12_Stream_Processing): brokers, logs, CDC, time and windows, joins, fault tolerance
  - [13. A philosophy of streaming systems](#14_Designing_Data_Intensive_Applications/13_A_Philosophy_of_Streaming_Systems): unbundling the database, dataflow apps, end-to-end correctness
- [Part 4 · Doing the right thing](#14_Designing_Data_Intensive_Applications/14_Doing_the_Right_Thing), topic 14: bias, accountability, privacy and data as power

## How the chapters build on each other

```text
1 Trade-offs ─► 2 Requirements ─► 3 Data models ─► 4 Storage ─► 5 Encoding
                                                       │             │
            ┌──────────────────────────────────────────┘             │
            ▼                                                        ▼
       6 Replication ─► 7 Sharding ─► 8 Transactions ─► 9 Faults ─► 10 Consensus
                                                                     │
            ┌────────────────────────────────────────────────────────┘
            ▼
      11 Batch ─► 12 Streams ─► 13 Philosophy of streaming ─► 14 Ethics
```

Part 1 is about one machine: how data is modeled, stored and encoded. Part 2 spreads that data over many machines and deals with what goes wrong. Part 3 treats most stores as views derived from a log of events. Part 4 asks what the data is used for.

## Runnable examples

Most snippets need only Python 3 and its standard library, including `sqlite3`. Save a snippet as `snippet.py` and run `python3 snippet.py`; the expected output is in the `# Output:` comment at the end. SQL blocks without a marker run in SQLite (`sqlite3 :memory:` and paste). Blocks that start with `-- postgres` need PostgreSQL; a throwaway server is one command away:

```sh
docker run --rm -d --name ddia-pg -e POSTGRES_PASSWORD=pg -p 5432:5432 postgres:17
docker exec -it ddia-pg psql -U postgres
```

Distributed ideas such as quorums, version vectors, consistent hashing and Raft elections are simulated in small Python programs, so you never need a cluster to try them.
