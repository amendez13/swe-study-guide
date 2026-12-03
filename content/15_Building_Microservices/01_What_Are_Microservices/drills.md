# What Are Microservices? — Drills

Answer each drill before reading its answer.

## Spot the distributed monolith

A company has six services. The last ten releases each deployed `orders`, `billing` and `invoices` together, always in that order. All three use one shared `commerce` Postgres schema and import a shared `commerce-model` library pinned to the same version. Is this a microservice architecture? Name two changes that would help.

**Answer**

It is a distributed monolith for those three services: they cannot ship independently. The shared schema and the shared model library force lockstep releases. Fixes: give each service its own tables (or schema) and expose data through APIs or events; stop sharing domain model classes and let each service define its own representation; or, if the three always change together, merge them into one service. See [the distributed monolith](#15_Building_Microservices/01_What_Are_Microservices/concepts/the-distributed-monolith) and [owning their own state](#15_Building_Microservices/01_What_Are_Microservices/concepts/owning-their-own-state).

## Predict the old client

The `catalog` service changes its response from `{"sku": "A1", "price": 1299}` to `{"sku": "A1", "price": {"amount": 1299, "currency": "EUR"}}`. What happens to this client, and how should the change have been made?

```python
def show_price(resp):
    return f"{resp['sku']}: {resp['price'] / 100:.2f}"

print(show_price({"sku": "A1", "price": 1299}))
try:
    show_price({"sku": "A1", "price": {"amount": 1299, "currency": "EUR"}})
except TypeError as e:
    print("TypeError:", e)
# Output:
# A1: 12.99
# TypeError: unsupported operand type(s) for /: 'dict' and 'int'
```

**Answer**

The client crashes, because the type of an existing field changed. That is a breaking change, and it removes independent deployability: catalog cannot ship until every consumer is updated. Make an expansion change instead: keep `price` as an integer and add a new field such as `price_v2` or `currency`, migrate consumers, then remove the old field once usage tracking shows nobody reads it. See [independent deployability](#15_Building_Microservices/01_What_Are_Microservices/concepts/independent-deployability).

## Choose an architecture for a startup

A team of four engineers is building a new B2B scheduling product. They expect the domain to change a lot over the next year. The CTO wants "microservices from day one, so we never have to migrate". What do you recommend and why?

**Answer**

A modular monolith. With four engineers there is no delivery contention to solve, and a changing domain means early service boundaries will likely be wrong; moving logic between services is far costlier than moving it between modules. Enforce module boundaries (separate packages, separate schemas, an import checker) so that extraction is cheap later if teams or scaling needs grow. See [should you use microservices?](#15_Building_Microservices/01_What_Are_Microservices/concepts/should-you-use-microservices) and [single-process and modular monoliths](#15_Building_Microservices/01_What_Are_Microservices/concepts/single-process-and-modular-monoliths).

## Layered or domain split?

A team proposes three services: `web-ui`, `business-logic` and `data-access`. What will a typical feature such as "allow customers to save a cart for later" cost in this design, and what would you propose instead?

**Answer**

Every feature cuts through all three services, so it needs three coordinated changes and probably three releases in a fixed order. That is a layered split, which maximizes cross-service changes. Split by business capability instead (for example `cart`, `catalog`, `checkout`), so the saved-cart feature lands in `cart` alone. See [modeled around a business domain](#15_Building_Microservices/01_What_Are_Microservices/concepts/modeled-around-a-business-domain).

## Tail latency budget

A product page calls 8 downstream services one after another. Each has a p99 of 200 ms and a median of 20 ms. Roughly what share of page loads will include at least one call at or beyond its p99, and what are two ways to reduce it?

```python
print(f"{1 - 0.99 ** 8:.1%}")
# Output:
# 7.7%
```

**Answer**

About 7.7% of page loads hit at least one slow call, so the page's own p99 is far worse than any single service's. Reduce the number of sequential calls (call independent services in parallel, or aggregate data ahead of time), and set per-call time-outs with fallbacks so a slow optional service, such as recommendations, does not hold up the page. See [pain points: testing, latency and data consistency](#15_Building_Microservices/01_What_Are_Microservices/concepts/pain-points-testing-latency-and-data-consistency).

## Fix the reporting shortcut

The analytics team has read-only credentials to the `orders` and `customers` databases and runs nightly joins across them. The orders team now wants to split the `address` column into five columns. Why is this a problem, and what should replace the shortcut?

**Answer**

The reports depend on the orders service's private schema, so a harmless internal change breaks analytics and forces a cross-team negotiation, which is the shared-database coupling microservices try to avoid. Replace it with a reporting pipeline: services publish events or expose change data capture into a warehouse with a stable, documented reporting schema that analysts can join freely. See [pain points: reporting, monitoring and security](#15_Building_Microservices/01_What_Are_Microservices/concepts/pain-points-reporting-monitoring-and-security).

## What to set up before the first split

You are about to extract the first service from a monolith. Which two pieces of enabling technology should be in place before the extraction goes live, and why?

**Answer**

Log aggregation with structured logs that carry a correlation or trace ID, and distributed tracing (for example OpenTelemetry with Jaeger or Tempo). As soon as one request crosses two processes, you need a single place to see what happened end to end, or the first production incident will be guesswork. A repeatable, automated deployment pipeline for the new service is a close third. See [log aggregation and distributed tracing](#15_Building_Microservices/01_What_Are_Microservices/concepts/log-aggregation-and-distributed-tracing).

## Justify the cost

Your manager asks why moving from a 3-instance monolith to 12 services will not "obviously" save money. Give the main cost drivers and the benefit you would measure to justify the move.

**Answer**

Each service needs at least two instances for redundancy, often its own database, a pipeline, dashboards and alerts, plus the platform (cluster, mesh, tracing) to run it, and engineers need time to learn it. Infrastructure cost usually rises at first. The justification is delivery performance: track deployment frequency, lead time for changes, change-failure rate and time to restore service (the DORA metrics), and check whether team contention actually drops. See [pain points: developer experience, technology overload and cost](#15_Building_Microservices/01_What_Are_Microservices/concepts/pain-points-developer-experience-technology-overload-and-cost) and [benefits: deployment, team alignment and composability](#15_Building_Microservices/01_What_Are_Microservices/concepts/benefits-deployment-team-alignment-and-composability).
