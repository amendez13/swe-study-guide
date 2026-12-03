# How to Model Microservices — Drills

Answer each drill before reading its answer.

## Name the coupling

Name the type of coupling in each case: (a) the `reports` job runs `UPDATE` statements on the `subscriptions` database to fix bad data; (b) `signup` sends `referral_code` to `billing`, which forwards it unchanged to `rewards`; (c) `billing` and `support-tool` both write the `status` column of one shared table; (d) `checkout` calls `pricing` to get a quote.

**Answer**

(a) Content coupling: it changes another service's internals and skips its rules. (b) Pass-through coupling: billing carries data it never reads. (c) Common coupling: shared mutable data with no single owner. (d) Domain coupling: a legitimate business dependency through a public API. From loosest to tightest: d, b, c, a. See [domain coupling and temporal coupling](#15_Building_Microservices/02_How_to_Model_Microservices/concepts/domain-coupling-and-temporal-coupling), [pass-through coupling](#15_Building_Microservices/02_How_to_Model_Microservices/concepts/pass-through-coupling), [common coupling](#15_Building_Microservices/02_How_to_Model_Microservices/concepts/common-coupling) and [content coupling](#15_Building_Microservices/02_How_to_Model_Microservices/concepts/content-coupling).

## Fix the leaky response

This endpoint returns the ORM entity. List two problems and rewrite the response.

```python
row = {"id": 9, "cust_fk": 42, "st": 3, "pw_reset_tok": "abc", "created_ts": 1764748800}
def public_view(r):
    states = {1: "active", 2: "paused", 3: "canceled"}
    return {"subscription_id": r["id"], "customer_id": r["cust_fk"], "status": states[r["st"]]}
print(public_view(row))
# Output:
# {'subscription_id': 9, 'customer_id': 42, 'status': 'canceled'}
```

**Answer**

Returning the row leaks internal names and codes (`cust_fk`, `st = 3`), so every schema change becomes a breaking change, and it exposes a secret (`pw_reset_tok`). The rewritten response maps to a deliberate public representation with domain names, which hides the storage decisions. See [information hiding](#15_Building_Microservices/02_How_to_Model_Microservices/concepts/information-hiding).

## One word, three meanings

In a company, "order" means a customer purchase to the sales team, a purchase order to a supplier for the procurement team, and a pick list for the warehouse team. Someone proposes a single `Order` service used by all three. What do you propose instead?

**Answer**

Three bounded contexts, each with its own model and service: sales orders, purchase orders and fulfilment (pick lists). They share IDs where they relate (a pick list references a sales order ID) but not a class or table. One shared model would accumulate optional fields and rules for all three teams and couple their releases. See [bounded contexts: hidden and shared models](#15_Building_Microservices/02_How_to_Model_Microservices/concepts/bounded-contexts-hidden-and-shared-models).

## Predict the chain availability

`signup` calls `identity`, `billing` and `email` synchronously, one after another, and fails if any call fails. Each service has 99.5% availability. What is the best-case availability of signup's operation, and what would you change?

```python
print(f"{0.995 ** 4:.2%}")
# Output:
# 98.01%
```

**Answer**

About 98.0% (four services including signup itself), roughly 14 hours of failed signups a month. The welcome email does not need to happen inside the request: publish a `SignupCompleted` event and let `email` consume it asynchronously, which removes one temporal dependency. Billing may also be deferrable with a trial period. See [domain coupling and temporal coupling](#15_Building_Microservices/02_How_to_Model_Microservices/concepts/domain-coupling-and-temporal-coupling).

## Where does the invariant live?

Rule: a customer may have at most one active trial. One team proposes enforcing it in the API gateway with a lookup; another proposes a check in each client app. Where should it live?

**Answer**

In the aggregate that owns trials, inside the service that owns it, for example a `CustomerTrials` aggregate (or a unique constraint on `(customer_id) where status = 'active'` in that service's database). Gateways and clients can be bypassed and cannot check atomically. Other services ask the owner to start a trial and accept a refusal. See [aggregates](#15_Building_Microservices/02_How_to_Model_Microservices/concepts/aggregates).

## Should you split the aggregate?

The `Invoice` aggregate has line items and totals. A team wants to move line items into a separate `invoice-lines` service "for scalability". What goes wrong?

**Answer**

The invariant "total equals the sum of line items" now spans two services, so every change needs distributed coordination, and readers can see a total that disagrees with the lines. Aggregates are the smallest unit to put in a service. If load is the concern, scale the invoices service horizontally or partition invoices by customer instead. See [mapping aggregates and bounded contexts to services](#15_Building_Microservices/02_How_to_Model_Microservices/concepts/mapping-aggregates-and-bounded-contexts-to-services).

## Choose the boundary driver

For each proposed service, name the main driver and say whether it is a good reason: (a) `card-vault` holds card numbers only; (b) `sql-service` wraps all database access for every team; (c) `tax-rules` is split out because rules change every week while checkout is stable.

**Answer**

(a) Data: a good reason, because it shrinks PCI DSS scope to one small service. (b) Technology following a layer: a bad reason, because every feature now needs a change in `sql-service`, which becomes a bottleneck. (c) Volatility: a good reason, because the fast-changing part can ship without risking the stable one. See [alternative boundaries: volatility, data, technology and organization](#15_Building_Microservices/02_How_to_Model_Microservices/concepts/alternative-boundaries-volatility-data-technology-and-organization).

## Plan an event storming session

You have two hours with three billing experts and five engineers to find boundaries for a new invoicing platform. Outline the session.

**Answer**

Start with domain events only, written in the past tense, placed on a timeline (for example "Invoice issued", "Payment failed", "Credit note issued"). Then add the commands and actors that cause them, then the aggregates that handle them, and mark hot spots where people disagree. Finally, circle clusters of events and aggregates that share language; those are candidate bounded contexts. Keep the experts in the room throughout and have one facilitator. See [event storming](#15_Building_Microservices/02_How_to_Model_Microservices/concepts/event-storming).
