# Data Models and Query Languages

A data model decides which questions are easy to ask. This topic compares relational, document and graph models, analytic star schemas, event logs and DataFrames, and the query languages that go with them.

## Key points

- **Relational versus document** — tables and joins versus nested self-contained records; both now borrow from each other.
- **Object-relational mismatch** — ORMs bridge objects and tables but hide N+1 queries.
- **Normalization** — store each fact once; denormalize only for a hot read path with a sync plan.
- **Many-to-one and many-to-many** — junction tables in SQL; documents need duplication or app joins.
- **Star and snowflake** — fact table of events plus dimension tables; slowly changing dimensions keep history.
- **Schema-on-read versus schema-on-write** — readers handle every shape versus the database enforcing one.
- **Property graphs and Cypher** — labeled vertices and edges, pattern matching, variable-length paths.
- **Recursive CTEs** — graph traversal in plain SQL.
- **Triples and SPARQL** — subject-predicate-object statements for data integration.
- **Datalog** — recursive rules evaluated to a fixpoint.
- **GraphQL** — client-shaped API queries; batch resolvers and limit query cost.
- **Event sourcing and CQRS** — an event log as truth, read models as projections.
- **DataFrames and arrays** — the bridge from tables to the matrices ML needs.

## Example

The same "who depends on tls?" question in three models:

```python
edges = [("web", "http"), ("http", "tls"), ("cli", "tls")]
direct = sorted(a for a, b in edges if b == "tls")                      # relational: WHERE needs = 'tls'
reach = {"tls"}
while True:                                                             # graph/Datalog: transitive closure
    more = {a for a, b in edges if b in reach} - reach
    if not more: break
    reach |= more
print(direct, sorted(reach - {"tls"}))
# Output:
# ['cli', 'http'] ['cli', 'http', 'web']
```

## Prerequisites

- [Topic 2](#14_Designing_Data_Intensive_Applications/02_Defining_Nonfunctional_Requirements): load parameters and access patterns.
- SQL joins and GROUP BY; basic JSON.
- Helpful: [document store](#09_System_Design_Interview/07_Databases_NoSQL_and_Specialized/concepts/document-store) and [graph database](#09_System_Design_Interview/07_Databases_NoSQL_and_Specialized/concepts/graph-database) in the system-design course.
