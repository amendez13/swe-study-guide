# Data Models and Query Languages

## Relational versus document models

The relational model stores data as tables of rows with a fixed set of typed columns, and relates rows through keys. Queries are declarative SQL: you describe the result, and the optimizer picks indexes and join order. The document model stores self-contained, nested records, usually JSON, as in MongoDB, Couchbase, DynamoDB items or Firestore. Related data that is read together lives inside one document, so fetching it needs no join.

Both models have converged. Postgres has `jsonb` with GIN indexes and JSON path queries, and MySQL has a JSON type. MongoDB added `$lookup` joins, multi-document transactions and schema validation. The real questions are about access patterns: is the data a tree of one-to-many relationships loaded all at once (document-friendly), or a web of many-to-one and many-to-many references queried from different angles (relational-friendly)? Interviewers want you to pick based on those patterns and on how the schema will change. "NoSQL scales better" is not a reason. Postgres with read replicas carries most workloads, and a document store still needs a design for the references between documents.

```python
import json, sqlite3
doc = {"sku": "KB-104", "name": "Keyboard", "variants": [{"color": "black", "stock": 12}, {"color": "white", "stock": 0}]}
db = sqlite3.connect(":memory:")
db.execute("create table products(sku text primary key, body text)")   # document-style column
db.execute("insert into products values (?, ?)", (doc["sku"], json.dumps(doc)))
print(db.execute("select json_extract(body, '$.variants[1].stock') from products").fetchone())
# Output:
# (0,)
```

Choose relational or document by access pattern: nested trees read together suit documents, many-to-many references queried many ways suit tables.

![Relational versus document models](/content/14_Designing_Data_Intensive_Applications/03_Data_Models_and_Query_Languages/diagrams/data-models-1-relational-versus-document-models.png)

*Source: [`diagrams/data-models.drawio`](/content/14_Designing_Data_Intensive_Applications/03_Data_Models_and_Query_Languages/diagrams/data-models.drawio), page 1.*

## The object-relational mismatch

Application code works with objects: a `Customer` holding a list of `Address` objects and a list of `Order` objects, each holding line items. Relational tables are flat, so saving that graph means splitting it across several tables and reassembling it with joins. The awkward translation layer is called the object-relational impedance mismatch. ORMs such as Hibernate, SQLAlchemy, Entity Framework and ActiveRecord automate it, but they hide queries and make classic mistakes easy, such as the N+1 pattern where loading 100 orders fires 101 queries.

Document databases reduce the mismatch for tree-shaped data, because a JSON document maps directly onto a nested object. That locality also improves performance: one read fetches the whole aggregate. But the mismatch moves rather than disappears. As soon as two aggregates reference each other, such as orders referencing products, the document model needs either duplication or application-side joins. In interviews, say that ORMs are fine for CRUD but that you would check the generated SQL for hot paths, and that a JSON column in Postgres is a good middle ground for flexible attributes attached to a relational core.

```python
# N+1: one query for orders, then one per order for its customer.
queries = []
def run(sql): queries.append(sql)
orders = [{"id": i, "customer_id": i % 3} for i in range(100)]
run("select * from orders")
for o in orders:
    run(f"select * from customers where id = {o['customer_id']}")
print(len(queries), "queries; a join or 'where id in (...)' needs", 2)
# Output:
# 101 queries; a join or 'where id in (...)' needs 2
```

ORMs bridge objects and tables but can hide expensive query patterns; documents remove the mismatch only for self-contained trees.

![The object-relational mismatch](/content/14_Designing_Data_Intensive_Applications/03_Data_Models_and_Query_Languages/diagrams/data-models-2-the-object-relational-mismatch.png)

*Source: [`diagrams/data-models.drawio`](/content/14_Designing_Data_Intensive_Applications/03_Data_Models_and_Query_Languages/diagrams/data-models.drawio), page 2.*

## Normalization, denormalization and joins

Normalization means storing each fact once and referring to it by ID. A city name lives in one `cities` row and customers point at `city_id`. Renaming the city is then one update, there is no risk of two spellings, and the ID never changes even if the human-readable name does. Denormalization copies data into the places that read it, such as storing `city_name` on every order, so reads avoid joins but writes must update every copy.

The trade-off is read speed versus write cost and consistency. Normalized data is the right default for a system of record. Denormalized copies are a form of derived data (see [systems of record](#14_Designing_Data_Intensive_Applications/01_Trade_Offs_in_Data_Systems_Architecture/concepts/systems-of-record-and-derived-data)) and are justified when a specific read path is hot and joins are too slow, for example across shards or in a key-value store with no join support. Joins themselves are cheap in a single-node relational database with the right indexes. They get expensive when data is split across machines. A strong interview answer names which copy is authoritative and how the denormalized copies are kept in sync: a transaction, a trigger, CDC or a batch rebuild. The system-design card on [normalization and denormalization](#09_System_Design_Interview/06_Databases_Relational/concepts/normalization-and-denormalization) has more patterns.

```python
import sqlite3
db = sqlite3.connect(":memory:")
db.executescript("""
create table cities(id integer primary key, name text);
create table customers(id integer primary key, city_id int references cities(id), city_name text);
insert into cities values (1, 'Bombay');
insert into customers values (10, 1, 'Bombay'), (11, 1, 'Bombay');
update cities set name = 'Mumbai' where id = 1;          -- normalized: one row changes
""")
print(db.execute("select c.id, ci.name, c.city_name from customers c join cities ci on ci.id = c.city_id").fetchall())
# Output:
# [(10, 'Mumbai', 'Bombay'), (11, 'Mumbai', 'Bombay')]
```

Normalize the system of record so each fact lives once, and denormalize only for a named hot read path with a stated sync mechanism.

![Normalization, denormalization and joins](/content/14_Designing_Data_Intensive_Applications/03_Data_Models_and_Query_Languages/diagrams/data-models-3-normalization-denormalization-and-joins.png)

*Source: [`diagrams/data-models.drawio`](/content/14_Designing_Data_Intensive_Applications/03_Data_Models_and_Query_Languages/diagrams/data-models.drawio), page 3.*

## Many-to-one and many-to-many relationships

A many-to-one relationship is many rows pointing at one shared entity: many employees in one department, many listings in one city. A many-to-many relationship links entities freely in both directions: students and courses, products and tags, users and groups. Relational databases model many-to-one with a foreign key and many-to-many with a junction table, and join in either direction with the same ease.

Document databases are comfortable with one-to-many trees but awkward with these shapes. You either embed a copy of the shared entity, which gives you denormalization and stale copies, or store IDs and join in application code, issuing more round trips and leaving integrity unenforced. As an application grows, data tends to become more interconnected: a feature that started as a nested list ("tags on a post") becomes a first-class entity ("tag pages, tag followers, tag moderation"). In interviews, if you choose a document store, explain how you will handle the references. In DynamoDB the usual answer is single-table design with adjacency-list items and a global secondary index for the reverse direction.

```python
import sqlite3
db = sqlite3.connect(":memory:")
db.executescript("""
create table products(id integer primary key, name text);
create table tags(id integer primary key, label text);
create table product_tags(product_id int, tag_id int, primary key (product_id, tag_id));
insert into products values (1, 'kettle'), (2, 'toaster');
insert into tags values (1, 'kitchen'), (2, 'sale');
insert into product_tags values (1, 1), (2, 1), (2, 2);
""")
print(db.execute("""select t.label, group_concat(p.name) from tags t join product_tags pt on pt.tag_id = t.id
                    join products p on p.id = pt.product_id group by t.label order by t.label""").fetchall())
# Output:
# [('kitchen', 'kettle,toaster'), ('sale', 'toaster')]
```

Relational junction tables handle many-to-one and many-to-many links in both directions; document stores need duplication or application-side joins.

![Many-to-one and many-to-many relationships](/content/14_Designing_Data_Intensive_Applications/03_Data_Models_and_Query_Languages/diagrams/data-models-4-many-to-one-and-many-to-many-relationships.png)

*Source: [`diagrams/data-models.drawio`](/content/14_Designing_Data_Intensive_Applications/03_Data_Models_and_Query_Languages/diagrams/data-models.drawio), page 4.*

## Star and snowflake schemas for analytics

Warehouses usually use dimensional modeling. In the middle is a fact table with one row per event, such as one per sale line, page view or ride. It holds numeric measures (quantity, price, duration) and foreign keys to dimension tables. Dimensions describe the who, what, where and when: `dim_product`, `dim_store`, `dim_date`, `dim_customer`. Drawn out, the fact table sits in the center with dimensions around it, which gives the star schema its name. A snowflake schema normalizes dimensions further, for example `dim_product → dim_brand → dim_manufacturer`.

Fact tables get enormous, with billions of rows and often hundreds of columns, while dimensions stay comparatively small. Queries filter and group by dimension attributes and aggregate facts. Star schemas are preferred by analysts because they are simpler to query, and columnar engines handle the repeated values well. Snowflakes save space and avoid update anomalies in dimensions. One big table (OBT), with all dimension attributes denormalized onto the fact table, is also common in BigQuery-style engines. Interviewers may ask how you handle a customer moving city: that is a slowly changing dimension, where type 2 adds a new dimension row with validity dates so old facts keep their historical attribute.

```python
import sqlite3
db = sqlite3.connect(":memory:")
db.executescript("""
create table dim_store(id integer primary key, region text);
create table dim_date(id integer primary key, month text);
create table fact_sales(date_id int, store_id int, qty int, cents int);
insert into dim_store values (1, 'north'), (2, 'south');
insert into dim_date values (20240105, '2024-01'), (20240210, '2024-02');
insert into fact_sales values (20240105, 1, 2, 1000), (20240105, 2, 1, 700), (20240210, 1, 5, 2500);
""")
print(db.execute("""select d.month, s.region, sum(f.cents) from fact_sales f join dim_date d on d.id = f.date_id
                    join dim_store s on s.id = f.store_id group by 1, 2 order by 1, 2""").fetchall())
# Output:
# [('2024-01', 'north', 1000), ('2024-01', 'south', 700), ('2024-02', 'north', 2500)]
```

Analytics schemas put events in a large fact table surrounded by descriptive dimension tables (star), optionally normalized further (snowflake).

![Star and snowflake schemas for analytics](/content/14_Designing_Data_Intensive_Applications/03_Data_Models_and_Query_Languages/diagrams/data-models-5-star-and-snowflake-schemas-for-analytics.png)

*Source: [`diagrams/data-models.drawio`](/content/14_Designing_Data_Intensive_Applications/03_Data_Models_and_Query_Languages/diagrams/data-models.drawio), page 5.*

## When to use which model: schema flexibility and locality

Document databases are often called schemaless, but the code reading the data always assumes a structure. The real distinction is schema-on-read versus schema-on-write. Schema-on-write, as in relational tables, rejects data that does not match the declared columns, so a format change needs a migration. Schema-on-read accepts any document, so the application must handle old and new shapes, for example a `name` field split into `first_name` and `last_name` only in newer documents.

Schema-on-read helps when records are genuinely heterogeneous, such as events from many third-party sources or user-defined fields, or when the structure is controlled outside your system. Schema-on-write helps when many applications share the data and you want the database to enforce it. Note that `ALTER TABLE ADD COLUMN` with no default is a fast metadata-only change in Postgres and MySQL 8, so migrations are less painful than their reputation. Locality is the other factor: a document is stored contiguously, so loading it is one seek, but updating a small field may rewrite the whole document, and big documents waste I/O when you need only part of them. Interviewers like a balanced answer: relational core, JSON column for the flexible part, and a document store when the aggregate really is the unit of access.

```python
docs = [{"name": "Grace Hopper"}, {"first_name": "Alan", "last_name": "Turing"}]   # two shapes coexist
def full_name(d):                                     # schema-on-read: the reader handles both
    return d.get("name") or f"{d['first_name']} {d['last_name']}"
print([full_name(d) for d in docs])
# Output:
# ['Grace Hopper', 'Alan Turing']
```

Schema-on-write enforces structure at the database, schema-on-read pushes it into every reader, and document locality helps only when you read the whole aggregate.

![When to use which model: schema flexibility and locality](/content/14_Designing_Data_Intensive_Applications/03_Data_Models_and_Query_Languages/diagrams/data-models-6-when-to-use-which-model-schema-flexibility-and.png)

*Source: [`diagrams/data-models.drawio`](/content/14_Designing_Data_Intensive_Applications/03_Data_Models_and_Query_Languages/diagrams/data-models.drawio), page 6.*

## Property graphs

When almost everything relates to everything (social connections, fraud rings, supply chains, permission hierarchies), a graph model fits better than tables. A property graph has vertices (nodes) and edges. Each vertex has an ID, a label and properties as key-value pairs. Each edge has a tail vertex, a head vertex, a label such as `FOLLOWS` or `LOCATED_IN`, and its own properties. Neo4j, Amazon Neptune, Memgraph and TigerGraph implement it.

Any vertex can connect to any other without a schema saying which types may link, and you can traverse edges in both directions efficiently because the database indexes incoming and outgoing edges per vertex. Different kinds of relationships coexist in one graph, which makes the model very evolvable. You can store a property graph in two relational tables (`vertices` and `edges`) with indexes on `edges(tail)` and `edges(head)`. What graph databases add is index-free adjacency and query languages built for variable-length paths. In an interview, reach for a graph database only if queries really traverse many hops of unknown depth. A two-hop "friends of friends" query is fine in SQL.

```python
from collections import defaultdict
out_edges, in_edges = defaultdict(list), defaultdict(list)
def edge(tail, label, head):
    out_edges[tail].append((label, head)); in_edges[head].append((label, tail))
edge("pkg:web", "DEPENDS_ON", "pkg:http"); edge("pkg:http", "DEPENDS_ON", "pkg:tls")
edge("pkg:cli", "DEPENDS_ON", "pkg:tls")
print(out_edges["pkg:http"], in_edges["pkg:tls"])
# Output:
# [('DEPENDS_ON', 'pkg:tls')] [('DEPENDS_ON', 'pkg:http'), ('DEPENDS_ON', 'pkg:cli')]
```

A property graph stores labeled vertices and edges with properties and indexes both directions, suiting data where many-to-many links dominate.

![Property graphs](/content/14_Designing_Data_Intensive_Applications/03_Data_Models_and_Query_Languages/diagrams/data-models-7-property-graphs.png)

*Source: [`diagrams/data-models.drawio`](/content/14_Designing_Data_Intensive_Applications/03_Data_Models_and_Query_Languages/diagrams/data-models.drawio), page 7.*

## The Cypher query language

Cypher is a declarative query language for property graphs, created for Neo4j and the basis of the ISO GQL standard published in 2024. Patterns are drawn in ASCII art: `(a:Person)-[:WORKS_AT]->(c:Company)` matches a person vertex connected by a `WORKS_AT` edge to a company vertex. Variable-length paths use `*`: `-[:REPORTS_TO*1..]->` follows one or more hops, which is how you query hierarchies of unknown depth.

Because Cypher is declarative, you do not say how to traverse. The planner decides whether to start from the people or from the company, using indexes on labels and properties. That is the same advantage SQL has over hand-written loops. `MATCH` finds patterns, `WHERE` filters, `RETURN` projects, and `CREATE` and `MERGE` write. In interviews, the key point is that variable-length path queries are one line in Cypher but need recursion in SQL (see [the next card](#14_Designing_Data_Intensive_Applications/03_Data_Models_and_Query_Languages/concepts/graph-queries-in-sql-recursive-ctes)). Watch for unbounded `*` patterns on dense graphs, because they can explode combinatorially, so bound the depth.

```text
// Cypher (Neo4j): every package that transitively depends on tls, up to 5 hops
MATCH (p:Package)-[:DEPENDS_ON*1..5]->(:Package {name: 'tls'})
RETURN DISTINCT p.name ORDER BY p.name;
// → cli, http, web
```

Cypher matches ASCII-art graph patterns declaratively, making variable-length traversals one line, but unbounded paths need depth limits.

![The Cypher query language](/content/14_Designing_Data_Intensive_Applications/03_Data_Models_and_Query_Languages/diagrams/data-models-8-the-cypher-query-language.png)

*Source: [`diagrams/data-models.drawio`](/content/14_Designing_Data_Intensive_Applications/03_Data_Models_and_Query_Languages/diagrams/data-models.drawio), page 8.*

## Graph queries in SQL: recursive CTEs

You can store a graph in relational tables and query it with SQL, but traversals of unknown depth need recursion. `WITH RECURSIVE` (supported by Postgres, MySQL 8, SQLite and SQL Server) defines a common table expression with a base case and a recursive step that joins the previous results back to the edges table, repeating until no new rows appear. This is how you query an org chart, a bill of materials or a category tree in SQL.

It works, but it is verbose compared with Cypher, and the optimizer has less to work with. Use `UNION` rather than `UNION ALL` to stop cycles, or track the path and check membership. Postgres 14 also added a `CYCLE` clause. For moderate graphs with an index on the edge columns this performs fine, and keeping everything in one database avoids running a second system. Graph databases earn their place when queries routinely go many hops over billions of edges, or when the team writes many pattern queries. In an interview, showing the recursive CTE proves you know the relational option before reaching for Neo4j. SQL:2023 also added SQL/PGQ, property-graph queries inside SQL, which Oracle 23ai already supports.

```python
import sqlite3
db = sqlite3.connect(":memory:")
db.executescript("""
create table deps(pkg text, needs text);
insert into deps values ('web','http'), ('http','tls'), ('cli','tls'), ('tls','crypto'), ('docs','md');
""")
q = """with recursive needs_crypto(pkg) as (
         select 'crypto' union
         select d.pkg from deps d join needs_crypto n on d.needs = n.pkg)
       select pkg from needs_crypto where pkg <> 'crypto' order by pkg"""
print([r[0] for r in db.execute(q)])
# Output:
# ['cli', 'http', 'tls', 'web']
```

Recursive CTEs let SQL traverse graphs of unknown depth; they are more verbose than Cypher but avoid a second database.

![Graph queries in SQL: recursive CTEs](/content/14_Designing_Data_Intensive_Applications/03_Data_Models_and_Query_Languages/diagrams/data-models-9-graph-queries-in-sql-recursive-ctes.png)

*Source: [`diagrams/data-models.drawio`](/content/14_Designing_Data_Intensive_Applications/03_Data_Models_and_Query_Languages/diagrams/data-models.drawio), page 9.*

## Triple stores and SPARQL

A triple store represents all data as (subject, predicate, object) statements: `(:tls, :usedBy, :http)`, `(:tls, :license, "MIT")`. The object is either another node, which makes the triple an edge, or a literal value, which makes it a property. This is equivalent to a property graph with a different surface. RDF (Resource Description Framework) is the W3C standard format, where subjects and predicates are URIs so that datasets from different organizations can be merged without name clashes. Wikidata publishes its knowledge graph this way.

SPARQL is the query language for RDF. Its triple patterns look like Cypher patterns written as statements, and it supports property paths such as `:dependsOn+` for transitive closure. Amazon Neptune, Apache Jena, GraphDB and Virtuoso are triple stores. The approach shines for data integration and knowledge graphs, where schemas come from many sources and must be linked, and less so for high-throughput transactional workloads. In interviews this rarely comes up as a design choice, but knowing that "triples, property graphs and junction tables are three views of the same idea" shows depth.

```python
triples = {("web", "dependsOn", "http"), ("http", "dependsOn", "tls"), ("tls", "license", "MIT"),
           ("http", "license", "Apache-2.0")}
def query(s=None, p=None, o=None):              # a triple pattern with wildcards, like SPARQL ?x
    return sorted(t for t in triples if (s is None or t[0] == s) and (p is None or t[1] == p) and (o is None or t[2] == o))
print(query(p="license"))
# Output:
# [('http', 'license', 'Apache-2.0'), ('tls', 'license', 'MIT')]
```

Triple stores model everything as subject-predicate-object statements queried with SPARQL patterns, which is well suited to merging data from many sources.

![Triple stores and SPARQL](/content/14_Designing_Data_Intensive_Applications/03_Data_Models_and_Query_Languages/diagrams/data-models-10-triple-stores-and-sparql.png)

*Source: [`diagrams/data-models.drawio`](/content/14_Designing_Data_Intensive_Applications/03_Data_Models_and_Query_Languages/diagrams/data-models.drawio), page 10.*

## Datalog: recursive rules

Datalog is a logic query language older than SQL. Data is a set of facts such as `edge(web, http).`, and queries are rules that derive new facts from existing ones: `reach(X, Y) :- edge(X, Y).` and `reach(X, Z) :- edge(X, Y), reach(Y, Z).` A rule can refer to itself, so recursion is natural, and rules compose like functions: you build small named rules and combine them into bigger ones.

Evaluation works bottom-up: apply every rule to the known facts, add any new facts, and repeat until nothing changes, which is called reaching a fixpoint. Production systems that use Datalog or Datalog-like engines include Datomic and XTDB (query languages), CodeQL (Semmle's code analysis queries), Google's Zanzibar-inspired authorization systems such as SpiceDB, and many program analysis and network configuration verifiers. Datalog is less convenient for quick one-off queries than SQL, but it handles complex, recursive derivations cleanly. In an interview, mention it when the problem is "derive permissions through nested groups" or "find every reachable resource".

```python
edges = {("web", "http"), ("http", "tls"), ("tls", "crypto")}
reach = set(edges)                                   # reach(X,Y) :- edge(X,Y).
while True:                                          # reach(X,Z) :- edge(X,Y), reach(Y,Z).
    new = {(x, z) for (x, y) in edges for (y2, z) in reach if y == y2} - reach
    if not new:
        break                                        # fixpoint reached
    reach |= new
print(sorted(z for (x, z) in reach if x == "web"))
# Output:
# ['crypto', 'http', 'tls']
```

Datalog derives facts from recursive rules evaluated to a fixpoint, which makes it a clean fit for transitive relationships such as permissions and reachability.

![Datalog: recursive rules](/content/14_Designing_Data_Intensive_Applications/03_Data_Models_and_Query_Languages/diagrams/data-models-11-datalog-recursive-rules.png)

*Source: [`diagrams/data-models.drawio`](/content/14_Designing_Data_Intensive_Applications/03_Data_Models_and_Query_Languages/diagrams/data-models.drawio), page 11.*

## GraphQL

GraphQL is a query language for APIs, not for databases. A client sends a query describing exactly which fields and nested objects it wants, and the server returns JSON of the same shape. That removes over-fetching, where the client gets fields it does not need, and under-fetching, where it needs several round trips. Mobile clients on slow networks benefit most. The server defines a typed schema, and each field is backed by a resolver function that may call databases or other services.

GraphQL is deliberately restricted: it has no recursion and no arbitrary filters unless the schema defines them, because untrusted clients send the queries. Even so, servers must defend against expensive queries with depth and complexity limits, persisted queries or rate limits. The classic performance trap is N+1 resolvers, where each item in a list triggers a separate database call. Batching loaders such as DataLoader fix it by collecting IDs within one tick and issuing a single `WHERE id IN (...)` query. In interviews, position GraphQL as a client-friendly API layer and say how you would prevent abusive queries and N+1 fetches.

```python
calls = []
def load_authors(ids):                               # DataLoader-style batch: one query for many ids
    calls.append(sorted(ids))
    return {i: f"author{i}" for i in ids}
posts = [{"id": 1, "author_id": 7}, {"id": 2, "author_id": 8}, {"id": 3, "author_id": 7}]
authors = load_authors({p["author_id"] for p in posts})
print([authors[p["author_id"]] for p in posts], calls)
# Output:
# ['author7', 'author8', 'author7'] [[7, 8]]
```

GraphQL lets clients request exactly the nested fields they need, and servers must batch resolvers and limit query cost.

![GraphQL](/content/14_Designing_Data_Intensive_Applications/03_Data_Models_and_Query_Languages/diagrams/data-models-12-graphql.png)

*Source: [`diagrams/data-models.drawio`](/content/14_Designing_Data_Intensive_Applications/03_Data_Models_and_Query_Languages/diagrams/data-models.drawio), page 12.*

## Event sourcing and CQRS

Event sourcing stores every change as an immutable event in an append-only log, such as `CartCreated`, `ItemAdded` or `CheckedOut`. The log is the system of record, and current state is derived by replaying events. Command Query Responsibility Segregation (CQRS) separates the write model, which validates commands and appends events, from one or more read models, which are projections built from the events and shaped for particular queries: a balance table, a search index, a monthly report.

The benefits are a full audit history, the ability to rebuild or add read models by replaying the log, and clear intent ("item removed because out of stock" rather than an overwritten row). Debugging "how did we get here?" becomes possible. The costs are real: read models are eventually consistent, event schemas must evolve forever because old events never change, deleting personal data needs crypto-shredding or log rewriting (see [law and society](#14_Designing_Data_Intensive_Applications/01_Trade_Offs_in_Data_Systems_Architecture/concepts/data-systems-law-and-society)), and replaying a long log needs snapshots. Tools include EventStoreDB, Axon and Kafka-based designs. Interviewers expect you to say where validation happens (before the event is appended) and how stale reads are handled. [Topic 12](#14_Designing_Data_Intensive_Applications/12_Stream_Processing/concepts/cdc-versus-event-sourcing) compares this with change data capture.

```python
events = [("Deposited", 100), ("Withdrew", 30), ("Deposited", 50)]
def balance(evts):                                   # read model = fold over the event log
    total = 0
    for kind, amount in evts:
        total += amount if kind == "Deposited" else -amount
    return total
print(balance(events), balance(events[:2]))          # current state, and state as of event 2
# Output:
# 120 70
```

Event sourcing makes an append-only event log the source of truth, and CQRS derives separate read models from it, trading eventual consistency for history and flexibility.

![Event sourcing and CQRS](/content/14_Designing_Data_Intensive_Applications/03_Data_Models_and_Query_Languages/diagrams/data-models-13-event-sourcing-and-cqrs.png)

*Source: [`diagrams/data-models.drawio`](/content/14_Designing_Data_Intensive_Applications/03_Data_Models_and_Query_Languages/diagrams/data-models.drawio), page 13.*

## DataFrames, matrices and arrays

DataFrames (pandas, Polars, Spark DataFrames, R) represent data as a table of named columns that you transform with a chain of operations: filter, group, join, pivot. The API is imperative-looking, but modern engines such as Polars' lazy mode and Spark build a query plan and optimize it like SQL. DataFrames are the working format of data science because they move easily between relational tables and the numeric matrices that machine learning needs.

A matrix or multidimensional array is a different model: every cell is addressed by its position, not a key, and most operations are linear algebra. Turning a relational table into a matrix often means one-hot encoding categories and pivoting a long table into a wide one, which can produce very sparse matrices (a users-by-products rating matrix is mostly empty). Array databases such as TileDB, and scientific formats such as Zarr, HDF5 and NetCDF, store huge dense arrays like satellite imagery and climate grids in chunks. In interviews, the useful point is that analytics and ML pipelines usually convert between these models, so you should know which one each stage expects and what the conversion costs in memory.

```python
rows = [("u1", "kettle", 5), ("u1", "lamp", 3), ("u2", "lamp", 4)]   # long, relational form
users = sorted({r[0] for r in rows}); items = sorted({r[1] for r in rows})
matrix = [[0] * len(items) for _ in users]                           # wide matrix form (sparse)
for u, i, score in rows:
    matrix[users.index(u)][items.index(i)] = score
print(items, matrix)
# Output:
# ['kettle', 'lamp'] [[5, 3], [0, 4]]
```

DataFrames bridge relational tables and numeric arrays, and analytics pipelines constantly convert between long tables and wide, often sparse, matrices.

![DataFrames, matrices and arrays](/content/14_Designing_Data_Intensive_Applications/03_Data_Models_and_Query_Languages/diagrams/data-models-14-dataframes-matrices-and-arrays.png)

*Source: [`diagrams/data-models.drawio`](/content/14_Designing_Data_Intensive_Applications/03_Data_Models_and_Query_Languages/diagrams/data-models.drawio), page 14.*

## Summary: picking a data model

Each data model makes some queries natural and others awkward. Relational tables handle many-to-one and many-to-many relationships and ad hoc queries. Documents suit self-contained trees loaded as a unit. Graphs suit densely connected data traversed many hops deep, through Cypher, SPARQL, Datalog or recursive SQL. Event logs keep history and let you derive any number of read models. DataFrames and arrays feed analytics and machine learning.

The general rule is to pick the model whose natural query matches your most important access pattern, and keep the rest as derived views. Many systems use more than one: Postgres as the system of record with `jsonb` for flexible attributes, a graph projection for recommendations, and a warehouse star schema for reporting. In an interview, state the access patterns first, then the model, then how the other views are kept in sync. Declarative languages (SQL, Cypher, SPARQL, Datalog) matter because they let the engine optimize and parallelize without changing your queries.

```text
access pattern                          natural model
load a whole aggregate by id            document
join entities many ways, ad hoc         relational
traverse unknown-depth relationships    graph (Cypher / recursive CTE)
audit history, many read shapes         event log + projections
scan and aggregate history              star schema in a column store
numeric modeling                        DataFrame / array
```

Match the data model to the dominant access pattern, prefer declarative query languages, and derive other views rather than forcing one model to do everything.

![Summary: picking a data model](/content/14_Designing_Data_Intensive_Applications/03_Data_Models_and_Query_Languages/diagrams/data-models-15-summary-picking-a-data-model.png)

*Source: [`diagrams/data-models.drawio`](/content/14_Designing_Data_Intensive_Applications/03_Data_Models_and_Query_Languages/diagrams/data-models.drawio), page 15.*
