# Bringing It All Together — Drills

These drills combine ideas from several topics. Answer each before reading its answer.

## Should this company split?

A company has one Rails monolith, 70 engineers in 9 teams, a weekly release train that slips often, and one endpoint (search) that needs 10 times more capacity than everything else. Outline your recommendation in five steps.

**Answer**

(1) Set goals: independent releases for teams and separate scaling for search, with lead time and search p95 as metrics. (2) Put enabling technology in place: log aggregation, tracing, a pipeline template and a deployment platform. (3) Extract search first behind the strangler fig, since it has clear value and a natural boundary, with a parallel run for result quality. (4) Modularize the rest of the monolith by domain with owners, and extract the next service only where contention measurably hurts. (5) Review the metrics after each step and stop when the goals are met. See [what microservices are and moving to them](#15_Building_Microservices/17_Bringing_It_All_Together/concepts/what-microservices-are-and-moving-to-them).

## Label the arrows

A checkout flow calls `pricing`, creates the order, charges the card, reserves stock, sends an email and updates loyalty points. Assign a communication style and a failure strategy to each step.

**Answer**

Pricing: synchronous, time-out with a cached fallback. Order creation: synchronous, fail with an error if it fails. Card authorization and stock reservation: saga steps, ordered so cheap and likely failures come first, with compensations (void authorization, release stock); capture is the pivot. Email and loyalty: consumers of an `OrderPlaced` event, idempotent, failing forward with retries and a dead-letter queue. See [communication and workflow](#15_Building_Microservices/17_Bringing_It_All_Together/concepts/communication-and-workflow).

## Trace a change to production

Describe how a one-line change to the `tax` service reaches all users safely, naming each gate.

**Answer**

Commit to a short-lived branch and merge to main after a quick review. The pipeline runs unit tests, lint and dependency scans, builds one image tagged by commit and digest, runs service tests and verifies consumer contracts (`can-i-deploy`). The same image deploys to staging, then to production dark, then through a canary (5%, 25%, 100%) with automated comparison of error rate and latency, rolling back automatically if they degrade. For a tax rule change, a parallel run comparing old and new results could precede the canary. See [build and deployment](#15_Building_Microservices/17_Bringing_It_All_Together/concepts/build-and-deployment) and [testing and observability](#15_Building_Microservices/17_Bringing_It_All_Together/concepts/testing-and-observability).

## Review this design

A proposed design has: a shared `customers` database used by 6 services; a central API gateway team that writes aggregation code for web, iOS and partners; retries of 3 attempts at every layer; and an end-to-end test suite of 400 tests that gates every deploy. List the problems and fixes.

**Answer**

Shared database: common coupling that blocks independent deployment; give `customers` one owner and share data through APIs or events. Central aggregation team: a bottleneck; move to BFFs owned by each client team, keeping edge concerns in an off-the-shelf gateway. Retries at every layer: retry storms; retry at one layer with backoff, jitter and budgets, plus circuit breakers. 400 gating end-to-end tests: slow, flaky, lockstep; replace most with service and contract tests, keep a few owned journeys. See [communication and workflow](#15_Building_Microservices/17_Bringing_It_All_Together/concepts/communication-and-workflow), [security and resiliency](#15_Building_Microservices/17_Bringing_It_All_Together/concepts/security-and-resiliency) and [scaling and user interfaces](#15_Building_Microservices/17_Bringing_It_All_Together/concepts/scaling-and-user-interfaces).

## Checklist for a new service

Write the checklist a new service must pass before its first production release.

```python
checklist = ["owner and on-call in catalog", "pipeline: build once, contract tests", "structured logs + trace IDs",
             "RED metrics + SLO", "time-outs, breakers, bounded pools", "mTLS + token validation",
             "secrets from manager", "backward-compatible API published"]
print(len(checklist), "items")
# Output:
# 8 items
```

**Answer**

The snippet lists a reasonable set: ownership and on-call, a pipeline that builds once and runs contract tests, standard telemetry (logs, metrics, traces) with an SLO, architectural safety (time-outs, circuit breakers, bounded pools), security (mTLS, token validation, secrets from a manager) and a published, compatible interface. Most items should come from the service template so the checklist is mostly confirmation. See [organization and architecture](#15_Building_Microservices/17_Bringing_It_All_Together/concepts/organization-and-architecture).

## Argue against microservices

A five-person startup with a new product asks whether to start with 12 microservices on Kubernetes. Make the case against, and say what would change your mind.

**Answer**

Five people have no delivery contention to solve; the domain is new, so boundaries will be wrong; and 12 services on Kubernetes add pipelines, observability, network failure modes and operations work that will consume the team. Start with a modular monolith on a managed platform, with clear module boundaries and good telemetry. Revisit when several teams contend for releases, a part needs very different scaling, or the domain has stabilized enough to draw boundaries confidently. See [looking forward and final words](#15_Building_Microservices/17_Bringing_It_All_Together/concepts/looking-forward-and-final-words).
