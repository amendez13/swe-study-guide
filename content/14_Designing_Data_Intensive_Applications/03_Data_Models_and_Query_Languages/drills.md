# Data Models and Query Languages — Drills

Answer each drill before reading its answer.

## Choose the model

For each dataset, choose relational, document or graph and justify it in one sentence: (a) a recipe with its ingredient list and steps, always shown on one page; (b) a ticketing system where tickets link to customers, agents, products and other tickets; (c) a fraud system asking "is this card within 4 hops of a known fraudster through shared devices, addresses or phones?".

**Answer**

(a) Document: a self-contained tree loaded and displayed as one unit. (b) Relational: many-to-one and many-to-many references queried from many angles, with integrity constraints. (c) Graph: variable-depth traversal across several edge types is the core query. A recursive CTE could work at small scale, but a graph engine handles it far better. See [when to use which model](#14_Designing_Data_Intensive_Applications/03_Data_Models_and_Query_Languages/concepts/when-to-use-which-model-schema-flexibility-and-locality).

## Spot the anomaly

Orders store a denormalized `customer_email`. A customer changes their email, and support finds that password-reset emails go to the new address while receipts go to the old one. What happened and how do you fix it?

**Answer**

Receipts read the copy on the order, while password resets read the `customers` table. The copy was never updated, because denormalized data needs an explicit sync path. Either read the email through a join on `customer_id` (normalize), or deliberately keep "email at time of order" as a historical fact and use the current email for any new communication. Decide which meaning each reader needs. See [normalization, denormalization and joins](#14_Designing_Data_Intensive_Applications/03_Data_Models_and_Query_Languages/concepts/normalization-denormalization-and-joins).

## Write the recursive query

Table `employees(id, name, manager_id)`. Return every person who reports, directly or indirectly, to employee 1.

```python
import sqlite3
db = sqlite3.connect(":memory:")
db.executescript("""create table employees(id int, name text, manager_id int);
insert into employees values (1,'Ines',null),(2,'Ravi',1),(3,'Mei',2),(4,'Tom',2),(5,'Zoe',null),(6,'Kai',3);""")
q = """with recursive org(id) as (select id from employees where manager_id = 1
        union select e.id from employees e join org on e.manager_id = org.id)
       select name from employees where id in (select id from org) order by name"""
print([r[0] for r in db.execute(q)])
# Output:
# ['Kai', 'Mei', 'Ravi', 'Tom']
```

**Answer**

The base case selects direct reports, and the recursive step adds anyone whose manager is already in the set. `UNION` deduplicates, which also protects against cycles. Zoe has a different root and is excluded. See [graph queries in SQL](#14_Designing_Data_Intensive_Applications/03_Data_Models_and_Query_Languages/concepts/graph-queries-in-sql-recursive-ctes).

## Fix the N+1

An API lists 50 invoices with each customer's name. Logs show 51 queries per request. Rewrite the access so it uses at most two queries, or one.

**Answer**

One query: `SELECT i.*, c.name FROM invoices i JOIN customers c ON c.id = i.customer_id ORDER BY i.created_at DESC LIMIT 50`. Two queries: fetch the invoices, collect the distinct `customer_id` values, then `SELECT id, name FROM customers WHERE id IN (...)` and stitch the results in memory. In an ORM, use eager loading (`joinedload`, `Include`, `JOIN FETCH`). In GraphQL, use a DataLoader. See [the object-relational mismatch](#14_Designing_Data_Intensive_Applications/03_Data_Models_and_Query_Languages/concepts/the-object-relational-mismatch).

## Handle the old documents

A user profile collection has documents with `address: "12 Elm St, Leeds"` and newer ones with `address: {"street": "12 Elm St", "city": "Leeds"}`. Write a reader that returns the city for both.

```python
def city(profile):
    a = profile.get("address")
    if isinstance(a, dict):
        return a.get("city")
    return a.rsplit(",", 1)[-1].strip() if a else None
print(city({"address": "12 Elm St, Leeds"}), city({"address": {"street": "1 Oak Rd", "city": "York"}}), city({}))
# Output:
# Leeds York None
```

**Answer**

Schema-on-read means every reader must cope with every shape still stored. Longer term, run a background migration that rewrites the old shape, or add a schema version field so readers can branch explicitly. See [when to use which model](#14_Designing_Data_Intensive_Applications/03_Data_Models_and_Query_Languages/concepts/when-to-use-which-model-schema-flexibility-and-locality).

## Design the fact table

A bike-share company wants reports on rides by station, hour of day, weather and membership type. Sketch the fact table and dimensions.

**Answer**

`fact_ride(ride_id, start_station_id, end_station_id, start_date_id, start_hour, rider_type_id, weather_id, duration_s, distance_m, price_cents)`. Dimensions: `dim_station` (name, area, capacity), `dim_date` (day, weekday, holiday flag), `dim_weather` (condition, temperature band) and `dim_rider_type` (member, casual). The station dimension is used twice, in two roles. If stations move, make `dim_station` a type 2 slowly changing dimension. See [star and snowflake schemas](#14_Designing_Data_Intensive_Applications/03_Data_Models_and_Query_Languages/concepts/star-and-snowflake-schemas-for-analytics).

## Event-sourced inventory

An inventory service is event-sourced with events `Received(qty)` and `Shipped(qty)`. Two shipments of 8 units each are requested concurrently when stock is 10. How do you stop stock going negative?

**Answer**

Validate commands against the current state and append with an optimistic concurrency check: each append states the stream version it read (`expectedVersion = 41`), and the store rejects the second append because the version moved. The rejected command reloads, sees stock 2, and fails the shipment. EventStoreDB supports expected versions natively; in Postgres, a unique constraint on `(stream_id, version)` does the same. See [event sourcing and CQRS](#14_Designing_Data_Intensive_Applications/03_Data_Models_and_Query_Languages/concepts/event-sourcing-and-cqrs).

## Reshape for a model

A DataFrame in long form has columns `(user, item, rating)` for 1 million users and 100,000 items, with 20 million ratings. Estimate the memory of a dense float32 user-by-item matrix and propose an alternative.

```python
users, items, ratings = 1_000_000, 100_000, 20_000_000
print(f"dense {users * items * 4 / 1e9:.0f} GB, density {ratings / (users * items):.4%}")
# Output:
# dense 400 GB, density 0.0200%
```

**Answer**

A dense matrix needs 400 GB, and 99.98% of it would be zeros. Use a sparse format (CSR/COO in SciPy, or Spark's sparse vectors), which stores only the 20 million non-zeros plus their indices, roughly a few hundred megabytes. See [DataFrames, matrices and arrays](#14_Designing_Data_Intensive_Applications/03_Data_Models_and_Query_Languages/concepts/dataframes-matrices-and-arrays).
