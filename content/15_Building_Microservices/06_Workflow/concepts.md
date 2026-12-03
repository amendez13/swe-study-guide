# Workflow

## ACID transactions inside one service

A database transaction groups several changes so they all happen or none do. ACID names its guarantees: atomicity (all or nothing), consistency (constraints and invariants hold), isolation (concurrent transactions do not see each other's partial work) and durability (committed data survives a crash). Inside a single service with a single database such as PostgreSQL, you should use transactions freely: they remove a whole class of partial-failure bugs.

The scope matters. A transaction covers one database connection to one database. As long as a business operation's data lives in one service, one transaction keeps it consistent, which is a strong argument for drawing service boundaries so that data which must change atomically stays together. Note that isolation defaults are weaker than many people think: PostgreSQL defaults to read committed, MySQL InnoDB to repeatable read. In interviews, when a candidate design needs "all or nothing" across two tables, ask whether those tables belong in the same service first; that is often the simplest answer. See [what a transaction is](#14_Designing_Data_Intensive_Applications/08_Transactions/concepts/what-a-transaction-is) for depth.

```python
import sqlite3

db = sqlite3.connect(":memory:")
db.execute("create table tenant(id text primary key)")
db.execute("create table seat(tenant text, n int check (n <= 50))")
try:
    with db:                                         # one service, one transaction
        db.execute("insert into tenant values ('acme')")
        db.execute("insert into seat values ('acme', 80)")   # violates the check
except sqlite3.IntegrityError:
    pass
print(db.execute("select count(*) from tenant").fetchone())
# Output:
# (0,)
```

Inside one service and one database, ACID transactions make an operation all or nothing, so keep data that must change atomically together.

![ACID transactions inside one service](/content/15_Building_Microservices/06_Workflow/diagrams/workflow-1-acid-transactions-inside-one-service.png)

*Source: [`diagrams/workflow.drawio`](/content/15_Building_Microservices/06_Workflow/diagrams/workflow.drawio), page 1.*

## Still ACID, but lacking atomicity

When a business operation spans two services, each service can still use ACID transactions on its own database, but nothing makes the two transactions atomic together. Onboarding a SaaS customer might create the tenant in the accounts service and start the subscription in the billing service. If billing fails after accounts has committed, you have a tenant with no subscription.

This is the core problem of workflow in microservices. Each step is consistent locally, but the overall operation can be left half done. The options are to coordinate the two transactions (distributed transactions, discussed next), to design a sequence of local transactions with explicit handling of failures (sagas), or to change the boundary so both pieces of data live in one service. In interviews, be clear about which invariants actually need atomicity. Many do not: "the welcome email was sent" can lag a few seconds behind "the tenant exists" without harm. Others, such as "never ship without a successful payment", need a designed workflow.

```python
import sqlite3

accounts, billing = sqlite3.connect(":memory:"), sqlite3.connect(":memory:")
accounts.execute("create table tenant(id text)")
billing.execute("create table subscription(tenant text, plan text not null)")
with accounts:
    accounts.execute("insert into tenant values ('acme')")          # committed
try:
    with billing:
        billing.execute("insert into subscription values ('acme', null)")
except sqlite3.IntegrityError:
    pass
print(accounts.execute("select count(*) from tenant").fetchone(),
      billing.execute("select count(*) from subscription").fetchone())
# Output:
# (1,) (0,)
```

Each service can be ACID on its own, but an operation spanning services has no shared atomicity and can be left half done.

![Still ACID, but lacking atomicity](/content/15_Building_Microservices/06_Workflow/diagrams/workflow-2-still-acid-but-lacking-atomicity.png)

*Source: [`diagrams/workflow.drawio`](/content/15_Building_Microservices/06_Workflow/diagrams/workflow.drawio), page 2.*

## Two-phase commit

Two-phase commit (2PC) makes several participants commit atomically. A coordinator first asks every participant to prepare: each one does the work, writes it durably, holds its locks and votes yes or no. If all vote yes, the coordinator records the decision and tells everyone to commit; if any votes no, it tells everyone to abort. The X/Open XA standard implements 2PC across databases and message brokers, and PostgreSQL exposes it with `PREPARE TRANSACTION` and `COMMIT PREPARED`.

The weak point is the gap between the phases. A participant that has voted yes cannot decide on its own; it must wait for the coordinator. If the coordinator crashes after collecting votes, participants stay "in doubt", holding locks, until it recovers or someone intervenes manually. Meanwhile other transactions that need those rows block. Latency grows too, because every commit needs extra round trips and durable writes on every participant. In interviews, explain the two phases, the in-doubt state and why lock holding across services hurts availability. See [two-phase commit](#14_Designing_Data_Intensive_Applications/08_Transactions/concepts/two-phase-commit) for the database view.

```python
def two_phase_commit(participants, coordinator_crashes_after_votes=False):
    votes = {p: ready for p, ready in participants.items()}       # phase 1: prepare
    if coordinator_crashes_after_votes:
        return {p: "in doubt, holding locks" for p, v in votes.items() if v}
    decision = "commit" if all(votes.values()) else "abort"       # phase 2
    return {p: decision for p in participants}

print(two_phase_commit({"accounts": True, "billing": True}))
print(two_phase_commit({"accounts": True, "billing": False}))
print(two_phase_commit({"accounts": True, "billing": True}, coordinator_crashes_after_votes=True))
# Output:
# {'accounts': 'commit', 'billing': 'commit'}
# {'accounts': 'abort', 'billing': 'abort'}
# {'accounts': 'in doubt, holding locks', 'billing': 'in doubt, holding locks'}
```

Two-phase commit makes participants commit atomically by voting first, but a coordinator failure leaves them blocked and holding locks.

![Two-phase commit](/content/15_Building_Microservices/06_Workflow/diagrams/workflow-3-two-phase-commit.png)

*Source: [`diagrams/workflow.drawio`](/content/15_Building_Microservices/06_Workflow/diagrams/workflow.drawio), page 3.*

## Why to avoid distributed transactions between services

Distributed transactions across microservices are usually a bad idea. They couple services in time: every participant must be up and responsive for any of them to commit. They hold locks across network round trips, so a slow participant slows everyone, and an in-doubt transaction can block rows for minutes. They need every participant's technology to support the same protocol, which rules out most HTTP APIs, many cloud services and most message brokers. And they expose each service's internal transactions to an outside coordinator, which breaks information hiding.

This is different from distributed databases. Systems such as Google Spanner, CockroachDB and YugabyteDB run distributed transactions internally, under one operator, with consensus-replicated coordinators that avoid the classic blocking problem. That is fine: it is one system. The advice is about coordinating transactions across independently owned services. If you find you need atomic changes across two services, first ask whether the data belongs in one service. If not, use a saga. In interviews, say "no 2PC across services", then explain what you would do instead.

```text
property                   2PC across services        saga of local transactions
-------------------------  -------------------------  ---------------------------
atomic across services     yes (when it works)        no; compensations instead
locks held across network  yes                        no
needs all services up      yes                        no; steps can wait/retry
works over HTTP / brokers  rarely                     yes
isolation between steps    yes                        no; intermediate states visible
```

Avoid distributed transactions between independently owned services, because they couple availability, hold locks across the network and break encapsulation.

![Why to avoid distributed transactions between services](/content/15_Building_Microservices/06_Workflow/diagrams/workflow-4-why-to-avoid-distributed-transactions-between.png)

*Source: [`diagrams/workflow.drawio`](/content/15_Building_Microservices/06_Workflow/diagrams/workflow.drawio), page 4.*

## Sagas

A saga, described by Hector Garcia-Molina and Kenneth Salem in 1987 for long-lived database transactions, breaks a long business operation into a sequence of local transactions. Each step commits on its own. If a later step fails, the saga runs compensating actions for the steps already completed, in reverse order. Nothing holds locks across steps, so steps can take seconds, hours or days, and a service that is down can be retried later.

Onboarding a customer could be: create the tenant (accounts), provision a database (platform), start the subscription (billing), send the welcome email (notifications). Each step is a local transaction in its own service. The price is that a saga is not isolated: other services can see the intermediate state, such as a tenant that exists without a subscription yet. You handle that with explicit states such as `PENDING` and `ACTIVE`, and by designing compensations. In interviews, define a saga precisely as local transactions plus compensations, and point out the missing isolation. See [saga pattern](#09_System_Design_Interview/12_Microservices_and_System_Decomposition/concepts/saga-pattern) for the system-design summary.

```python
log = []
steps = [("create tenant", "delete tenant"), ("provision db", "drop db"),
         ("start subscription", "cancel subscription"), ("send welcome", None)]

def run_saga(fail_at=None):
    done = []
    for action, compensation in steps:
        if action == fail_at:
            for comp in reversed([c for c in done if c]):
                log.append(comp)
            return "compensated"
        log.append(action); done.append(compensation)
    return "completed"

print(run_saga(fail_at="start subscription"), log)
# Output:
# compensated ['create tenant', 'provision db', 'drop db', 'delete tenant']
```

A saga runs a business process as a series of local transactions and undoes completed steps with compensating actions when a later step fails.

![Sagas](/content/15_Building_Microservices/06_Workflow/diagrams/workflow-5-sagas.png)

*Source: [`diagrams/workflow.drawio`](/content/15_Building_Microservices/06_Workflow/diagrams/workflow.drawio), page 5.*

## Saga rollbacks and compensating actions

Saga rollback is not a database rollback. The earlier steps have committed and may already be visible, so you cannot make them disappear; you can only perform a new action that semantically reverses them. Refund a charge rather than "uncharge" it. Send an apology email rather than unsend the confirmation. Mark a tenant as `CANCELLED` and keep the record for audit rather than delete it.

Compensations must be designed with the same care as forward steps. They must be idempotent, because they may be retried. They must tolerate the forward step having partly failed or not happened at all. They may themselves fail and need retries or human attention, so a saga needs a durable record of where it is, and alerts for compensations that keep failing. Some actions have no real compensation: once a parcel is handed to a courier, or an email is sent, you can only mitigate. In interviews, give a concrete compensation for each step you propose, and say what happens if the compensation fails.

```python
refunded = set()
def refund(payment_id):                         # idempotent compensation
    if payment_id in refunded:
        return "already refunded"
    refunded.add(payment_id)
    return "refunded"

print(refund("pay-91"), "|", refund("pay-91"))  # retried after a time-out
# Output:
# refunded | already refunded
```

Saga rollback means running new, idempotent compensating actions that semantically undo committed steps, and some steps can only be mitigated.

![Saga rollbacks and compensating actions](/content/15_Building_Microservices/06_Workflow/diagrams/workflow-6-saga-rollbacks-and-compensating-actions.png)

*Source: [`diagrams/workflow.drawio`](/content/15_Building_Microservices/06_Workflow/diagrams/workflow.drawio), page 6.*

## Reordering steps to reduce rollbacks

The order of saga steps changes how often you need to compensate and how painful compensation is. Put the steps most likely to fail early, and the steps hardest to undo late. Checks that frequently fail, such as a fraud check, a credit limit or stock availability, should run before expensive or irreversible actions such as charging a card, provisioning hardware or sending notifications.

A practical pattern is reserve, then confirm. Instead of charging a card at the start, authorize (reserve) the amount; reserve stock rather than decrement it; then, once every check has passed, capture the payment and commit the reservation. Card networks support this directly: an authorization holds funds for several days and can be voided cheaply, while a refund after capture can take days and costs fees. Reordering does not remove the need for compensation, but it makes failures cheaper and less visible to customers. In interviews, explain why you ordered the steps the way you did, using failure probability and cost of undo.

```python
steps = {"fraud check": (0.03, 0), "reserve stock": (0.05, 1), "capture payment": (0.01, 5), "ship": (0.001, 50)}
naive = ["capture payment", "ship", "fraud check", "reserve stock"]
better = sorted(steps, key=lambda s: steps[s][1])          # cheapest to undo first

def expected_undo_cost(order):
    cost, done = 0.0, []
    for s in order:
        p_fail = steps[s][0]
        cost += p_fail * sum(steps[d][1] for d in done)
        done.append(s)
    return round(cost, 3)

print(expected_undo_cost(naive), expected_undo_cost(better))
# Output:
# 4.405 0.016
```

Order saga steps so that likely failures happen early and hard-to-undo actions happen last, often using reserve-then-confirm.

![Reordering steps to reduce rollbacks](/content/15_Building_Microservices/06_Workflow/diagrams/workflow-7-reordering-steps-to-reduce-rollbacks.png)

*Source: [`diagrams/workflow.drawio`](/content/15_Building_Microservices/06_Workflow/diagrams/workflow.drawio), page 7.*

## Mixing fail-backward and fail-forward

Not every failure should trigger a rollback. Fail-backward means compensating completed steps, ending the saga in a state equivalent to "it never happened". Fail-forward means continuing toward completion despite a problem: retrying the failed step, taking an alternative path, or flagging it for a human. Once a customer has paid and the order is confirmed, a failed "send confirmation email" step should be retried, not cause a refund.

Most real sagas mix both. Before a pivot point, typically the step after which the business has committed to the customer, failures roll back. After it, failures roll forward with retries, alternative providers or manual handling. Make that pivot explicit in the design and the code. Interviewers like this nuance: a candidate who says "if anything fails, compensate everything" has not thought about steps such as shipping, where rolling back would be worse than finishing late. Say which steps are compensatable, which is the pivot, and which are retriable after it.

```python
steps = ["reserve stock", "authorize card", "capture payment", "book courier", "email receipt"]
PIVOT = steps.index("capture payment")          # after this we finish, not undo

def on_failure(step):
    return "fail backward: compensate" if steps.index(step) <= PIVOT else "fail forward: retry or escalate"

for s in ("authorize card", "book courier", "email receipt"):
    print(f"{s}: {on_failure(s)}")
# Output:
# authorize card: fail backward: compensate
# book courier: fail forward: retry or escalate
# email receipt: fail forward: retry or escalate
```

Real sagas roll back failures before a pivot step and roll forward with retries or manual handling after it.

![Mixing fail-backward and fail-forward](/content/15_Building_Microservices/06_Workflow/diagrams/workflow-8-mixing-fail-backward-and-fail-forward.png)

*Source: [`diagrams/workflow.drawio`](/content/15_Building_Microservices/06_Workflow/diagrams/workflow.drawio), page 8.*

## Orchestrated sagas

In an orchestrated saga, one component, the orchestrator, drives the process. It calls each service in turn (or sends each a command), records progress, decides what to do on failure and triggers compensations. The orchestrator often lives in the service that owns the business process, for example an onboarding service.

Its strength is visibility: the whole process is in one place, so it is easy to understand, test and change, and easy to answer "where is customer 123's onboarding?". Its risks are centralization and coupling. The orchestrator knows about every participant, and if it accumulates business logic that belongs in the participants, they become anemic CRUD services and the orchestrator becomes a mini monolith. Keep the orchestrator focused on sequencing and leave domain decisions to the services it calls. The orchestrator also needs durable state, so a crash mid-saga resumes rather than forgets; workflow engines provide this out of the box. In interviews, prefer orchestration for processes with many steps, branches or a need for clear status reporting.

```python
class OnboardingOrchestrator:
    def __init__(self, services):
        self.services, self.state = services, []      # state would be persisted in practice

    def run(self, tenant):
        for name, call in self.services:
            if not call(tenant):
                return f"failed at {name}; compensating {list(reversed(self.state))}"
            self.state.append(name)
        return "active"

ok = lambda t: True
print(OnboardingOrchestrator([("accounts", ok), ("billing", ok), ("email", ok)]).run("acme"))
print(OnboardingOrchestrator([("accounts", ok), ("billing", lambda t: False)]).run("acme"))
# Output:
# active
# failed at billing; compensating ['accounts']
```

An orchestrated saga puts one component in charge of sequencing and compensation, giving clear visibility at the cost of central knowledge of every participant.

![Orchestrated sagas](/content/15_Building_Microservices/06_Workflow/diagrams/workflow-9-orchestrated-sagas.png)

*Source: [`diagrams/workflow.drawio`](/content/15_Building_Microservices/06_Workflow/diagrams/workflow.drawio), page 9.*

## Choreographed sagas

In a choreographed saga, there is no central coordinator. Each service listens for events and reacts by doing its part and publishing a new event. Accounts publishes `TenantCreated`; platform hears it, provisions a database and publishes `DatabaseProvisioned`; billing hears that and starts the subscription. Failures are events too: `SubscriptionFailed` makes platform and accounts run their compensations.

Choreography keeps services loosely coupled: no service knows the whole process, and new reactions can be added without changing the others. The cost is that the process is implicit, spread across many services' event handlers. Answering "what state is this onboarding in?" requires reconstructing it from events, so put a correlation ID (the saga ID) on every event and build a view that tracks progress, or use distributed tracing. Changing the process means changing several services, and cyclic event chains are easy to create by accident. In interviews, use choreography for short, stable processes with few steps, and orchestration when the flow is long or changes often.

```python
handlers, trail = {}, []
def on(event): return lambda f: handlers.setdefault(event, []).append(f)
def publish(event, saga_id):
    trail.append((saga_id, event))
    for h in handlers.get(event, []): h(saga_id)

@on("TenantCreated")
def provision(sid): publish("DatabaseProvisioned", sid)
@on("DatabaseProvisioned")
def bill(sid): publish("SubscriptionStarted", sid)

publish("TenantCreated", "saga-7")
print([e for s, e in trail if s == "saga-7"])
# Output:
# ['TenantCreated', 'DatabaseProvisioned', 'SubscriptionStarted']
```

A choreographed saga lets each service react to events without a coordinator, which keeps coupling low but spreads the process across many services.

![Choreographed sagas](/content/15_Building_Microservices/06_Workflow/diagrams/workflow-10-choreographed-sagas.png)

*Source: [`diagrams/workflow.drawio`](/content/15_Building_Microservices/06_Workflow/diagrams/workflow.drawio), page 10.*

## BPM tools and durable workflow engines

Business process management (BPM) tools such as Camunda let you model a process graphically in BPMN and run it on an engine. The promise is that non-developers can design processes. In practice, developers end up maintaining the models, and the graphical artifacts can be awkward to version, review and test like code. They can still work well for processes where the business really owns the model, but be wary of tools that discourage normal software practices.

A newer category, durable execution or workflow engines, keeps the orchestrator in code. Temporal (and its predecessor Uber Cadence), AWS Step Functions, Azure Durable Functions and Restate persist every step's result, so a workflow function survives crashes and resumes where it left off; retries, timers that last days, and compensations are ordinary code. Temporal, for example, replays the workflow's event history to rebuild its state, which requires workflow code to be deterministic. In interviews, propose a workflow engine for long-running, multi-step sagas instead of hand-building state machines and retry loops. See [durable execution and workflows](#14_Designing_Data_Intensive_Applications/05_Encoding_and_Evolution/concepts/durable-execution-and-workflows).

```python
# Illustrative Temporal Python SDK workflow (needs a Temporal server; not run here)
from datetime import timedelta
from temporalio import workflow

@workflow.defn
class Onboarding:
    @workflow.run
    async def run(self, tenant: str) -> str:
        opts = {"start_to_close_timeout": timedelta(seconds=30)}
        await workflow.execute_activity("create_tenant", tenant, **opts)
        try:
            await workflow.execute_activity("start_subscription", tenant, **opts)
        except Exception:
            await workflow.execute_activity("delete_tenant", tenant, **opts)   # compensation
            raise
        return "active"
```

BPM tools model processes graphically, while durable workflow engines such as Temporal keep sagas in code and persist their progress through crashes.

![BPM tools and durable workflow engines](/content/15_Building_Microservices/06_Workflow/diagrams/workflow-11-bpm-tools-and-durable-workflow-engines.png)

*Source: [`diagrams/workflow.drawio`](/content/15_Building_Microservices/06_Workflow/diagrams/workflow.drawio), page 11.*

## Sagas versus distributed transactions

Sagas and distributed transactions solve different problems. A distributed transaction gives atomicity and isolation across participants, at the cost of locks, availability and tight coupling. A saga gives neither: intermediate states are visible, and failures are handled by compensation, not by rollback. What it gives instead is availability, loose coupling and the ability to model long-running processes that last minutes or days, which no lock-based protocol can.

Sagas also make you model the business process explicitly, including its failure cases, which is often valuable in itself: the business usually has rules for what happens when payment fails after stock is reserved, and those rules belong in the system. To summarize this topic: use local ACID transactions within a service, keep data that must change atomically together, avoid 2PC between services, model cross-service operations as sagas with compensations, order steps to reduce rollbacks, decide where to fail forward, and choose orchestration or choreography based on the process. In interviews, say plainly that sagas trade isolation for availability.

```text
question                                 answer
---------------------------------------  -------------------------------------------
must it be atomic and isolated?          keep the data in one service, use a transaction
spans services, short and stable?        choreographed saga with a correlation ID
spans services, long or branching?       orchestrated saga, ideally on a workflow engine
step cannot be undone?                   put it after the pivot and fail forward
```

Sagas trade the atomicity and isolation of distributed transactions for availability and loose coupling, and they make failure handling an explicit part of the business process.

![Sagas versus distributed transactions](/content/15_Building_Microservices/06_Workflow/diagrams/workflow-12-sagas-versus-distributed-transactions.png)

*Source: [`diagrams/workflow.drawio`](/content/15_Building_Microservices/06_Workflow/diagrams/workflow.drawio), page 12.*
