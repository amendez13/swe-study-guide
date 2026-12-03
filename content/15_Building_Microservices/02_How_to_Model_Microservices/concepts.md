# How to Model Microservices

## What makes a good service boundary

Books and talks on architecture often use an invented company as a running case study. That is a teaching device and nothing more; this course uses plain technical examples from subscription billing, identity, logistics and similar domains instead. Whatever the domain, the question is the same: where should one service end and the next begin?

A good boundary lets most changes stay inside one service. Three older ideas from structured programming still give the best guidance. Information hiding says a module should hide the decisions most likely to change. Cohesion says code that changes together should live together. Coupling says modules should know as little about each other as possible. Microservices are modules with a network between them, so these ideas matter more, not less: a bad module boundary costs a refactoring, while a bad service boundary costs coordinated releases, chatty network calls and data migrations. In an interview, when asked to split a system, do not start from nouns in the requirements. Start from what changes together and what each piece needs to know about the others.

```python
changes = [{"billing"}, {"billing"}, {"identity"}, {"billing", "invoices"}, {"billing"}]
contained = sum(1 for c in changes if len(c) == 1)
print(f"{contained}/{len(changes)} changes stayed in one service")
# Output:
# 4/5 changes stayed in one service
```

A good service boundary keeps most changes inside one service by hiding volatile decisions, grouping related behavior and minimizing what others must know.

![What makes a good service boundary](/content/15_Building_Microservices/02_How_to_Model_Microservices/diagrams/modeling-microservices-1-what-makes-a-good-service-boundary.png)

*Source: [`diagrams/modeling-microservices.drawio`](/content/15_Building_Microservices/02_How_to_Model_Microservices/diagrams/modeling-microservices.drawio), page 1.*

## Information hiding

Information hiding, described by David Parnas in 1972, means each module hides a design decision behind an interface so the decision can change without affecting other modules. The point is not secrecy; it is containing change. A service that exposes only an API (and not its tables, its internal object model or its third-party payment provider) can rewrite any of those internals without anyone else noticing.

In microservices, the hidden decisions include storage choices, internal data structures, algorithms, vendor integrations and even the programming language. What you expose is a contract, and every field in it is a promise. That is why it pays to expose less: start with the smallest useful response and add fields when a consumer needs them. A frequent mistake is returning the full database row or ORM entity as JSON, which leaks internal names and makes every column change a breaking change. Interviewers often probe this with "what should this API return?" A strong answer separates the internal model from the public representation and explains why.

```python
class TaxService:
    _rates = {"DE": 19, "FR": 20}            # internal: could move to a DB or a vendor API

    def tax_cents(self, country, net_cents):  # public contract: inputs and one integer out
        return net_cents * self._rates[country] // 100

svc = TaxService()
print(svc.tax_cents("DE", 10_000))
svc._rates = {"DE": 19, "FR": 20, "IT": 22}   # internal change, consumers unaffected
print(svc.tax_cents("IT", 10_000))
# Output:
# 1900
# 2200
```

Information hiding puts every decision likely to change behind an interface so it can change without touching consumers.

![Information hiding](/content/15_Building_Microservices/02_How_to_Model_Microservices/diagrams/modeling-microservices-2-information-hiding.png)

*Source: [`diagrams/modeling-microservices.drawio`](/content/15_Building_Microservices/02_How_to_Model_Microservices/diagrams/modeling-microservices.drawio), page 2.*

## Cohesion

Cohesion measures how strongly the parts of a module belong together. The practical rule: code that changes together should stay together. If adding a discount rule requires edits in the pricing service, the cart service and the checkout service, the logic of pricing is scattered, and each change needs three releases. High cohesion means one service owns the whole behavior for its capability, including its validation, data and edge cases.

Cohesion is easier to see in history than in diagrams. Look at which files and services change in the same commits or tickets. Logic that always changes together but lives in different services is a sign that the boundary is wrong; merging those pieces, or moving the logic to one owner, raises cohesion. The trade-off is size: maximizing cohesion can produce a large service, which is fine until delivery contention appears. In interviews, define cohesion in terms of change, not in terms of "related nouns", and mention how you would measure it from version control.

```python
tickets = {
    "T1 discount rule": ["pricing", "cart", "checkout"],
    "T2 rounding fix": ["pricing", "checkout"],
    "T3 new currency": ["pricing", "cart", "checkout"],
}
spread = sum(len(svcs) for svcs in tickets.values()) / len(tickets)
print(f"average services per pricing change: {spread:.1f}")
# Output:
# average services per pricing change: 2.7
```

Cohesion means behavior that changes together lives together, which keeps a typical change inside one service.

![Cohesion](/content/15_Building_Microservices/02_How_to_Model_Microservices/diagrams/modeling-microservices-3-cohesion.png)

*Source: [`diagrams/modeling-microservices.drawio`](/content/15_Building_Microservices/02_How_to_Model_Microservices/diagrams/modeling-microservices.drawio), page 3.*

## Coupling and its interplay with cohesion

Coupling is the degree to which a change in one service forces a change in another. Some coupling is unavoidable: if checkout needs a price, it depends on pricing. The goal is loose coupling, where services know only each other's published interface and as little else as possible, so they can change independently.

Coupling and cohesion are two views of one idea, often summarized as Constantine's law: a structure is stable when cohesion is high and coupling is low. Pull related logic into one service and the calls between services drop; scatter it and you create more dependencies. A useful measurement is the ratio of calls or data flows inside services to calls across them. In a healthy design most interactions are internal. The interesting part for interviews is that not all coupling is equal. Depending on another service's public API for a business reason is mild; reading its database is severe. The next cards rank these types from loosest to tightest so you can name the kind you see and propose a fix.

```python
calls = [("cart", "cart"), ("cart", "pricing"), ("pricing", "pricing"), ("pricing", "pricing"),
         ("checkout", "pricing"), ("checkout", "checkout"), ("checkout", "payments")]
internal = sum(1 for a, b in calls if a == b)
print(f"internal {internal}, cross-service {len(calls) - internal}")
# Output:
# internal 4, cross-service 3
```

Coupling is how far a change ripples across services, and raising cohesion is the main way to lower it.

![Coupling and its interplay with cohesion](/content/15_Building_Microservices/02_How_to_Model_Microservices/diagrams/modeling-microservices-4-coupling-and-its-interplay-with-cohesion.png)

*Source: [`diagrams/modeling-microservices.drawio`](/content/15_Building_Microservices/02_How_to_Model_Microservices/diagrams/modeling-microservices.drawio), page 4.*

## Domain coupling and temporal coupling

Domain coupling is the loosest and most acceptable form: one service calls another because the business process needs its capability. A signup service calls billing to create a subscription. You cannot remove it, but you can keep it small: depend on few services, and call only what you need. A service that depends on 15 others is a hint that it is doing too much orchestration or that boundaries are too fine.

Temporal coupling is a related concern: two services must both be up at the same moment for an operation to succeed. A synchronous HTTP call creates it; the caller fails if the callee is down. Chains multiply it. Three services at 99.9% availability in a synchronous chain give at best 99.7% for the whole operation. Asynchronous messaging removes temporal coupling, because a broker such as RabbitMQ or Kafka stores the message until the consumer is back. The price is eventual consistency and harder debugging. In interviews, ask whether the caller really needs the answer right now. If not, publish an event or queue a command.

```python
availability = 0.999
for chain in (1, 3, 6):
    print(f"{chain} services in a sync chain: {availability ** chain:.4%}")
# Output:
# 1 services in a sync chain: 99.9000%
# 3 services in a sync chain: 99.7003%
# 6 services in a sync chain: 99.4015%
```

Domain coupling is unavoidable but should stay small, and temporal coupling can be removed with asynchronous messaging when an immediate answer is not needed.

![Domain coupling and temporal coupling](/content/15_Building_Microservices/02_How_to_Model_Microservices/diagrams/modeling-microservices-5-domain-coupling-and-temporal-coupling.png)

*Source: [`diagrams/modeling-microservices.drawio`](/content/15_Building_Microservices/02_How_to_Model_Microservices/diagrams/modeling-microservices.drawio), page 5.*

## Pass-through coupling

Pass-through coupling happens when service A passes data to service B only because service C, further down the chain, needs it. B does not use the data, but its interface must carry it. When C needs one more field, A and B must both change, so one downstream change ripples through every hop. A common example is a request that flows from signup to billing to an email service, where billing forwards template variables it never reads.

There are three usual fixes. A can call C directly, if A knows it needs C. B can hide C completely and fetch what C needs itself, so A sends only what B needs. Or B can treat the payload as opaque: accept a blob (for example a JSON object or a Protocol Buffers `bytes` field) and forward it without parsing, so new fields pass through without code changes. The opaque option is pragmatic but leaks C's format to A. In interviews, recognize the pattern by asking "who actually reads this field?"

```python
def billing_create(plan, email_context):                 # billing never reads email_context
    return {"invoice": f"inv-{plan}", "email": send_email(email_context)}

def send_email(ctx):
    return f"Hi {ctx['first_name']}, welcome to {ctx['plan_label']}"

print(billing_create("pro", {"first_name": "Ana", "plan_label": "Pro"}))
# Output:
# {'invoice': 'inv-pro', 'email': 'Hi Ana, welcome to Pro'}
```

Pass-through coupling forces middle services to change for data they never use; call the real consumer directly, hide it, or forward the data opaquely.

![Pass-through coupling](/content/15_Building_Microservices/02_How_to_Model_Microservices/diagrams/modeling-microservices-6-pass-through-coupling.png)

*Source: [`diagrams/modeling-microservices.drawio`](/content/15_Building_Microservices/02_How_to_Model_Microservices/diagrams/modeling-microservices.drawio), page 6.*

## Common coupling

Common coupling means several services share the same data: a shared database table, a shared cache key, a shared file or a shared configuration store. Each service can change the data without the others knowing. The classic symptom is a status column written by two services that disagree about the valid states, or a shared Redis key whose format one team changes without telling the other.

Reading shared, static reference data (country codes, currencies) is low risk. Shared mutable data is high risk, because no single service owns the rules for changing it. The fix is to give the data one owner. Other services either call the owner to request a change (so the owner can validate it, for example as a state machine) or receive events about changes. If you must keep a shared store for a while, at least restrict writes to one service and treat the others as readers. In an interview, say who owns the data and how others change it; "everyone writes to the same table" is the answer to avoid.

```python
import sqlite3

shared = sqlite3.connect(":memory:")
shared.execute("create table subscription(id int, status text)")
shared.execute("insert into subscription values (1, 'active')")
shared.execute("update subscription set status = 'canceled' where id = 1")   # written by billing
shared.execute("update subscription set status = 'paused' where id = 1")     # written by support tool
print(shared.execute("select status from subscription").fetchone())         # canceled then paused?
# Output:
# ('paused',)
```

Common coupling is shared mutable data with no single owner; give the data one owner that validates every change.

![Common coupling](/content/15_Building_Microservices/02_How_to_Model_Microservices/diagrams/modeling-microservices-7-common-coupling.png)

*Source: [`diagrams/modeling-microservices.drawio`](/content/15_Building_Microservices/02_How_to_Model_Microservices/diagrams/modeling-microservices.drawio), page 7.*

## Content coupling

Content coupling is the tightest form: one service reaches into another's internals, usually by reading or writing its database directly. It bypasses the owning service's logic, so invariants, validation, audit records and cache invalidation are all skipped. The owner can no longer reason about its own data, and it cannot change its schema without breaking the intruder.

It often starts with good intentions: an internal admin tool that "just updates the row" to extend a free trial, or a migration script that writes to another team's tables. The fix is to route every change through the owner's API, even for internal tools. If the API is missing an operation, add it; the owner then controls how that change is made. Some teams block content coupling technically: separate database credentials per service, network policies, or a separate database server per service. In interviews, rank coupling types from domain (loosest) to pass-through, common and content (tightest), and explain why content coupling breaks information hiding entirely.

```python
import sqlite3

db = sqlite3.connect(":memory:")
db.execute("create table trial(user int, ends text)")
db.execute("create table audit(user int, change text)")
db.execute("insert into trial values (5, '2026-12-10')")

def extend_trial(user, ends):                     # owner's API keeps the audit invariant
    db.execute("update trial set ends = ? where user = ?", (ends, user))
    db.execute("insert into audit values (?, ?)", (user, f"trial -> {ends}"))

db.execute("update trial set ends = '2027-01-10' where user = 5")   # admin tool, direct write
print(db.execute("select count(*) from audit").fetchone())          # no audit record
# Output:
# (0,)
```

Content coupling lets one service change another's internals directly, skipping its rules; every change must go through the owner's interface.

![Content coupling](/content/15_Building_Microservices/02_How_to_Model_Microservices/diagrams/modeling-microservices-8-content-coupling.png)

*Source: [`diagrams/modeling-microservices.drawio`](/content/15_Building_Microservices/02_How_to_Model_Microservices/diagrams/modeling-microservices.drawio), page 8.*

## Ubiquitous language

Ubiquitous language is a term from domain-driven design (DDD), introduced by Eric Evans in 2003. It means developers use the same words as the domain experts, in conversation, in tickets and in code. If the finance team says "dunning" for chasing unpaid invoices, the code should have a `DunningSchedule`, not a `RetryManager2`. Translation between business language and code is where misunderstandings and bugs creep in.

For microservices, the language helps with boundaries and with APIs. A service whose endpoints use business terms (`POST /subscriptions/{id}/pause`) is easier for other teams to understand than one that exposes CRUD on internal tables (`PATCH /sub_tbl/{id} {"st": 3}`). The language is also local: the same word may mean different things in different parts of the business, which is exactly where bounded contexts come in. In an interview, show that you would talk to domain experts, keep a glossary, and reject technical jargon in public interfaces. Noticing that two teams use one word in two ways is often the first sign of a boundary.

```python
glossary = {"subscription", "invoice", "dunning", "plan", "pause"}
endpoints = ["/subscriptions/{id}/pause", "/sub_tbl/{id}", "/invoices/{id}/dunning"]
for path in endpoints:
    words = {w for w in path.strip("/").replace("{id}", "").split("/") if w}
    unknown = {w for w in words if w.rstrip("s") not in glossary}
    print(path, "ok" if not unknown else f"not domain language: {sorted(unknown)}")
# Output:
# /subscriptions/{id}/pause ok
# /sub_tbl/{id} not domain language: ['sub_tbl']
# /invoices/{id}/dunning ok
```

Ubiquitous language means code and APIs use the business's own words, which removes translation errors and reveals where meanings diverge.

![Ubiquitous language](/content/15_Building_Microservices/02_How_to_Model_Microservices/diagrams/modeling-microservices-9-ubiquitous-language.png)

*Source: [`diagrams/modeling-microservices.drawio`](/content/15_Building_Microservices/02_How_to_Model_Microservices/diagrams/modeling-microservices.drawio), page 9.*

## Aggregates

An aggregate is a cluster of domain objects treated as one unit for changes, with one root that guards its invariants. A `Subscription` aggregate might include its plan, billing period and pause history; every change goes through the root, which enforces rules such as "a canceled subscription cannot be paused". An aggregate usually has a life cycle that is naturally a state machine, and it is the unit of transactional consistency: one transaction changes one aggregate.

Aggregates refer to other aggregates by ID, not by holding object references, which makes them natural units to distribute. A subscription stores `customer_id`, and the customer lives in another aggregate, possibly another service. When another service wants a state change, it asks the owning service, which may refuse. Interviewers probe aggregate design with questions about invariants: "what must always be true, and which object enforces it?" Keep aggregates small. A huge aggregate becomes a locking hot spot, and a rule that spans aggregates should be handled with events and eventual consistency rather than one giant transaction.

```python
class Subscription:
    allowed = {"active": {"paused", "canceled"}, "paused": {"active", "canceled"}, "canceled": set()}

    def __init__(self, sub_id, customer_id):
        self.id, self.customer_id, self.state = sub_id, customer_id, "active"

    def transition(self, new_state):
        if new_state not in self.allowed[self.state]:
            raise ValueError(f"{self.state} -> {new_state} not allowed")
        self.state = new_state

s = Subscription(1, customer_id=42)
s.transition("canceled")
try:
    s.transition("paused")
except ValueError as e:
    print(e)
# Output:
# canceled -> paused not allowed
```

An aggregate is a small cluster of objects changed as one unit through a root that enforces its invariants, and it references others only by ID.

![Aggregates](/content/15_Building_Microservices/02_How_to_Model_Microservices/diagrams/modeling-microservices-10-aggregates.png)

*Source: [`diagrams/modeling-microservices.drawio`](/content/15_Building_Microservices/02_How_to_Model_Microservices/diagrams/modeling-microservices.drawio), page 10.*

## Bounded contexts: hidden and shared models

A bounded context is a part of the business with its own consistent model and language. Inside it, every term has one meaning. Across contexts, the same word can mean different things: "account" in identity is a login with credentials, in billing a paying entity with a payment method, and in the CRM a company with a sales owner. Trying to build one shared `Account` class for all three produces a bloated model that serves nobody well.

Each context has a hidden model (everything it needs internally) and a small shared model (what it exposes to others). The shared model is a deliberate subset, often with different field names, and each context maps between its internal model and what it publishes. Two contexts can have different representations of the same real-world thing, linked by an ID. Bounded contexts are the most useful DDD idea for microservices because they mark where translation happens, and translation points are natural service boundaries. In interviews, give an example of one word with two meanings and explain how the two models stay linked without being shared.

```python
identity_account = {"account_id": "u-17", "email": "x@example.com", "mfa": True, "pw_hash": "..."}
billing_account = {"account_id": "u-17", "payer_name": "Kite GmbH", "vat_id": "DE123", "card_last4": "4242"}

def identity_public(acc):                    # shared model: a deliberate subset
    return {"account_id": acc["account_id"], "email": acc["email"]}

print(identity_public(identity_account))
print(billing_account["account_id"] == identity_account["account_id"])
# Output:
# {'account_id': 'u-17', 'email': 'x@example.com'}
# True
```

A bounded context owns one consistent model, hides most of it, and shares a small translated subset linked to other contexts by ID.

![Bounded contexts: hidden and shared models](/content/15_Building_Microservices/02_How_to_Model_Microservices/diagrams/modeling-microservices-11-bounded-contexts-hidden-and-shared-models.png)

*Source: [`diagrams/modeling-microservices.drawio`](/content/15_Building_Microservices/02_How_to_Model_Microservices/diagrams/modeling-microservices.drawio), page 11.*

## Mapping aggregates and bounded contexts to services

Bounded contexts make good first-cut service boundaries, because they already have their own model, language and data. Aggregates inside a context are the smallest sensible unit of a service; splitting a single aggregate across services almost always causes trouble, since its invariants then need distributed coordination. A practical sequence is to start with one service per bounded context and later split along aggregate lines if one part needs separate scaling, ownership or release cadence.

Contexts nest. A large "billing" context may contain smaller contexts for invoicing, payments and dunning, each with its own aggregates. You can expose billing as one service to the rest of the company while splitting it internally into several services that only the billing team sees. From outside, nothing changes; inside, the team gains flexibility. This "contexts within contexts" view is useful in interviews because it shows you can pick a coarse boundary first and refine it without forcing other teams to change. Interviewers may ask "how fine-grained would you go?"; a good answer starts coarse and splits on evidence.

```text
billing (context, one public API to the rest of the company)
├── invoicing   aggregates: Invoice, CreditNote      -> service: invoices
├── payments    aggregates: PaymentAttempt, Mandate  -> service: payments
└── dunning     aggregates: DunningCase              -> service: dunning (internal only)
identity (context)
└── aggregates: Account, Session                     -> service: identity
```

Start with one service per bounded context, keep aggregates whole, and split nested contexts later when there is a concrete reason.

![Mapping aggregates and bounded contexts to services](/content/15_Building_Microservices/02_How_to_Model_Microservices/diagrams/modeling-microservices-12-mapping-aggregates-and-bounded-contexts-to.png)

*Source: [`diagrams/modeling-microservices.drawio`](/content/15_Building_Microservices/02_How_to_Model_Microservices/diagrams/modeling-microservices.drawio), page 12.*

## Event storming

Event storming is a collaborative workshop technique created by Alberto Brandolini for discovering a domain model. Developers and domain experts gather (around a long wall of paper, or a shared online whiteboard such as Miro) and write domain events on sticky notes: things that happened, in the past tense, such as "Invoice issued" or "Payment failed". They place them along a timeline, then add the commands that cause each event, the actors who issue them, and the aggregates that handle them. A common color convention is orange for events, blue for commands and yellow for aggregates.

The logistics matter: invite people who know the business, not only engineers; give the session several hours; use plenty of space; and have a facilitator keep the group focused on events first. The process naturally reveals bounded contexts as clusters of events and aggregates that share language, and hot spots where people disagree. It is cheap compared with drawing boundaries in code and discovering later that they are wrong. In an interview, mention it as a way to involve the business in finding boundaries before writing services.

```text
time ──────────────────────────────────────────────────────────────►
[cmd] Start trial ─► (evt) Trial started ─► [cmd] Add card ─► (evt) Card added
                                   │
                         [policy] 14 days later
                                   ▼
         (evt) Invoice issued ─► (evt) Payment failed ─► (evt) Dunning step sent
         └──── billing context ──────────────────────┘   └── dunning context ──┘
```

Event storming puts domain experts and engineers in front of a timeline of business events, and the clusters that emerge suggest bounded contexts.

![Event storming](/content/15_Building_Microservices/02_How_to_Model_Microservices/diagrams/modeling-microservices-13-event-storming.png)

*Source: [`diagrams/modeling-microservices.drawio`](/content/15_Building_Microservices/02_How_to_Model_Microservices/diagrams/modeling-microservices.drawio), page 13.*

## The case for domain-driven design

Domain-driven design suits microservices for three reasons. First, it produces boundaries that match how the business changes, so most feature requests stay inside one service. Second, its concepts map well onto services: a bounded context is a candidate service, an aggregate is the unit of consistency inside it, and domain events are what services publish to each other. Third, the ubiquitous language makes APIs understandable to other teams and keeps technical and business people talking.

DDD has costs. The full method, with context maps, anti-corruption layers and tactical patterns, takes time to learn, and teams sometimes over-apply it, adding repositories and factories to simple CRUD services. You do not need all of it. "Just enough DDD" for microservices is usually the language, aggregates, bounded contexts and a workshop technique such as event storming. In interviews, mention DDD as a tool for finding boundaries, not as a goal, and be ready to name an alternative when the domain is simple.

```text
DDD concept          microservice use
-------------------  -----------------------------------------------
bounded context      candidate service boundary and team ownership
aggregate            unit of consistency; never split across services
domain event         message one service publishes to others
ubiquitous language  names in APIs, events and code
context map          which services translate between which models
```

Domain-driven design gives microservices boundaries aligned with business change, a shared vocabulary and natural units of consistency.

![The case for domain-driven design](/content/15_Building_Microservices/02_How_to_Model_Microservices/diagrams/modeling-microservices-14-the-case-for-domain-driven-design.png)

*Source: [`diagrams/modeling-microservices.drawio`](/content/15_Building_Microservices/02_How_to_Model_Microservices/diagrams/modeling-microservices.drawio), page 14.*

## Alternative boundaries: volatility, data, technology and organization

Business domain is the best default, but other forces can justify a boundary. Volatility: if one area changes weekly (pricing rules) and the rest barely changes, splitting out the volatile part lets it move fast without risking the stable core. Version control history shows where change concentrates. Data: regulatory or security needs may justify isolating sensitive data, for example keeping card data in a small service so only it is in scope for PCI DSS, or keeping personal data in one region.

Technology: a component may need a different runtime or hardware, such as a GPU-backed model server or a C++ low-latency matching engine. Organization: team structure and location can make a boundary practical, because a service owned across two time zones and two reporting lines is hard to change. Be careful with technology-driven splits that follow layers (a "database service", a "front-end service"); they create cross-cutting changes. In interviews, state the primary driver for each boundary you propose and check that it does not fight the domain.

```python
churn = {"pricing_rules/": 148, "checkout/": 22, "catalog/": 17, "invoicing/": 9}   # commits per quarter
total = sum(churn.values())
for path, n in churn.items():
    marker = "  <- volatile: candidate to isolate" if n / total > 0.5 else ""
    print(f"{path:<15}{n / total:>5.0%}{marker}")
# Output:
# pricing_rules/   76%  <- volatile: candidate to isolate
# checkout/        11%
# catalog/          9%
# invoicing/        5%
```

Volatility, data sensitivity, technology needs and team structure can each justify a boundary, but the business domain should stay the main guide.

![Alternative boundaries: volatility, data, technology and organization](/content/15_Building_Microservices/02_How_to_Model_Microservices/diagrams/modeling-microservices-15-alternative-boundaries-volatility-data.png)

*Source: [`diagrams/modeling-microservices.drawio`](/content/15_Building_Microservices/02_How_to_Model_Microservices/diagrams/modeling-microservices.drawio), page 15.*

## Mixing models and exceptions

Real systems mix boundary drivers. You might use bounded contexts for most services, carve out the card-handling part of payments for compliance, run a recommendation model as its own service because it needs GPUs, and keep two closely related contexts in one service because one team owns both. That is fine, as long as each exception has a stated reason. A short architecture decision record (ADR) for each one keeps the reason visible when people change.

The summary of this topic: a good boundary hides decisions likely to change, keeps behavior that changes together in one place, and limits what services know about each other. Know the coupling types (domain, pass-through, common, content) so you can name and fix them. Use just enough DDD: ubiquitous language, aggregates, bounded contexts and event storming. Then adjust for volatility, data, technology and organization. In interviews, present a primary model plus explicit exceptions; it shows you understand that architecture is about trade-offs, not purity.

```text
service        primary driver         exception reason (ADR)
-------------  ---------------------  ------------------------------------
subscriptions  bounded context        -
card-vault     data (PCI DSS scope)   keep card data in one small service
recommender    technology (GPU)       needs different hardware and runtime
identity+mfa   organization           one team owns both; split later if needed
```

Use business domains as the main boundary model, allow exceptions for volatility, data, technology or teams, and record why each exception exists.

![Mixing models and exceptions](/content/15_Building_Microservices/02_How_to_Model_Microservices/diagrams/modeling-microservices-16-mixing-models-and-exceptions.png)

*Source: [`diagrams/modeling-microservices.drawio`](/content/15_Building_Microservices/02_How_to_Model_Microservices/diagrams/modeling-microservices.drawio), page 16.*
