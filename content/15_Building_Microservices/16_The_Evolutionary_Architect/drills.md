# The Evolutionary Architect — Drills

Answer each drill before reading its answer.

## Architectural or not?

Which of these decisions deserve architectural attention, and why? (a) which date library the `invoices` service uses; (b) whether events use Avro or JSON across the company; (c) whether `orders` and `billing` become one service or two; (d) the internal package structure of `search`.

**Answer**

(b) and (c): both are expensive to reverse and affect several teams; event formats are shared contracts, and service boundaries shape releases, ownership and data for years. (a) and (d) are local to one service, cheap to change and best left to the owning team. See [what is software architecture?](#15_Building_Microservices/16_The_Evolutionary_Architect/concepts/what-is-software-architecture) and [defining system boundaries](#15_Building_Microservices/16_The_Evolutionary_Architect/concepts/defining-system-boundaries).

## Trace the practice to a goal

A team asks why they must publish an OpenAPI document for every HTTP service. Write the chain from practice to principle to goal.

**Answer**

Practice: publish an OpenAPI document to the service catalog and check it for breaking changes in CI. Principle: interfaces are explicit and backward compatible. Goal: teams can ship independently and quickly, without coordinating releases. If the team has a better way to meet the principle (for example gRPC with `.proto` files and `buf breaking`), it can propose that practice instead. See [strategic goals, principles and practices](#15_Building_Microservices/16_The_Evolutionary_Architect/concepts/strategic-goals-principles-and-practices).

## Write a fitness function

The principle is "services do not call each other synchronously more than two hops deep from the edge". Sketch a fitness function and say where it runs.

```python
calls = {"gateway": ["orders"], "orders": ["pricing"], "pricing": ["tax"], "tax": []}

def depth(svc):
    return 0 if not calls[svc] else 1 + max(depth(c) for c in calls[svc])

print("max sync depth from gateway:", depth("gateway"), "-> FAIL" if depth("gateway") > 2 else "-> PASS")
# Output:
# max sync depth from gateway: 3 -> FAIL
```

**Answer**

Build the synchronous call graph from distributed traces (or from declared dependencies in the catalog), compute the longest chain from the edge, and fail when it exceeds two. Run it periodically against production traces and report violations to the owning teams; a pipeline version can check declared dependencies before deployment. See [guiding an evolutionary architecture](#15_Building_Microservices/16_The_Evolutionary_Architect/concepts/guiding-an-evolutionary-architecture).

## Replace the approval board

Every new service needs approval from a monthly architecture review board. Teams wait up to five weeks, and some build features into existing services to avoid the board. What would you put in place instead?

**Answer**

An advice process: the team proposing a new service writes a short ADR, seeks advice from affected teams and from the architect or platform team, and then decides. A weekly or on-demand forum reviews decisions with cross-team impact. A service template with the required standard built in, and fitness functions in the pipeline, enforce the non-negotiables automatically. The architect's role shifts to coaching and watching boundaries. See [architecture in a stream-aligned organization](#15_Building_Microservices/16_The_Evolutionary_Architect/concepts/architecture-in-a-stream-aligned-organization).

## Define the required standard

List no more than six things every service must do in your organization, covering monitoring, interfaces and safety.

**Answer**

For example: (1) structured JSON logs with trace IDs and standard fields; (2) RED metrics with standard labels and health/readiness endpoints; (3) trace context propagation, including through queues; (4) published OpenAPI or `.proto` or AsyncAPI contracts checked for breaking changes; (5) time-outs and circuit breakers on all outbound calls, with bounded concurrency; (6) an owner, on-call rotation and SLO recorded in the catalog. Keep it short so it can be automated and enforced. See [the required standard: monitoring and interfaces](#15_Building_Microservices/16_The_Evolutionary_Architect/concepts/the-required-standard-monitoring-and-interfaces) and [architectural safety](#15_Building_Microservices/16_The_Evolutionary_Architect/concepts/architectural-safety).

## Template or framework?

The platform team's service template has grown into a shared library, `company-chassis`, that every service imports. A security fix in it now requires all 90 services to upgrade and redeploy within a week, and a breaking change last month caused outages. What went wrong?

**Answer**

The template turned into a heavy shared framework, which couples every service to its release cycle: a form of lockstep deployment. Keep the template thin and generative (it creates code that the service then owns), keep shared libraries small and focused on infrastructure, version them with backward compatibility, and automate upgrades with Renovate or Dependabot. Move cross-cutting runtime behavior that must change everywhere at once, such as mTLS, into the platform or a service mesh. See [governance, exemplars and tailored templates](#15_Building_Microservices/16_The_Evolutionary_Architect/concepts/governance-exemplars-and-tailored-templates).

## Read the exception log

The exception log shows 11 approved exceptions to "use Kafka for all events": 9 of them are for small internal notifications where teams used Amazon SQS. What do you conclude?

**Answer**

The rule probably does not fit a common case. Rather than keep approving exceptions, revisit the principle: for example, "use Kafka for domain events other teams consume; SQS is allowed for internal work queues within a team". Update the paved road and templates accordingly, and close the now-redundant exceptions. See [technical debt and exception handling](#15_Building_Microservices/16_The_Evolutionary_Architect/concepts/technical-debt-and-exception-handling).

## Prioritize the debt

A team has three debt items: (a) a deprecated logging library that still works; (b) a shared table with `billing` that forces joint releases about twice a month; (c) a slow test suite that adds 25 minutes to every pipeline run. Which first, and why?

**Answer**

Weigh the ongoing cost. (b) creates cross-team coupling and coordinated releases, which undermines independent deployability, so it is usually the top priority. (c) taxes every change the team makes and is often cheap to improve, so do it early or in parallel. (a) costs little today; schedule it before the library's end of support. Record items in a debt register with their cost so product owners can weigh them against features. See [technical debt and exception handling](#15_Building_Microservices/16_The_Evolutionary_Architect/concepts/technical-debt-and-exception-handling) and [making change possible](#15_Building_Microservices/16_The_Evolutionary_Architect/concepts/making-change-possible).
