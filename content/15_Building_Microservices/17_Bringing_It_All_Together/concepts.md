# Bringing It All Together

## What microservices are and moving to them

A microservice is an independently deployable service, modeled around a business capability, that owns its data and hides its internals behind an explicit interface ([topic 1](#15_Building_Microservices/01_What_Are_Microservices/concepts/microservices-at-a-glance)). Everything else in this course protects one property: a team can change and release its service without coordinating with other teams. Microservices buy that property, plus targeted scaling and failure isolation, at the cost of distributed-systems complexity, so they suit organizations with many teams or uneven scaling needs better than small teams with a changing domain.

Good boundaries come from information hiding, high cohesion and low coupling, and domain-driven design gives practical tools for finding them: ubiquitous language, aggregates, bounded contexts and event storming ([topic 2](#15_Building_Microservices/02_How_to_Model_Microservices/concepts/bounded-contexts-hidden-and-shared-models)). Moving to microservices starts with a goal and proceeds incrementally: extract one piece, use the strangler fig pattern and parallel runs, and treat the data split as the hard part ([topic 3](#15_Building_Microservices/03_Splitting_the_Monolith/concepts/strangler-fig-pattern)). In an interview, open any microservice discussion by asking what problem the split should solve, and say how you would know it worked.

```text
question                              where it was covered
------------------------------------  ---------------------------------------
why split at all?                     topic 1: benefits, pain points, fit
where are the boundaries?             topic 2: coupling, cohesion, DDD
how do we get there safely?           topic 3: goals, strangler fig, data split
```

Microservices exist to make independent change possible, boundaries come from the business domain, and migration should be goal-driven and incremental.

![What microservices are and moving to them](/content/15_Building_Microservices/17_Bringing_It_All_Together/diagrams/bringing-it-together-1-what-microservices-are-and-moving-to-them.png)

*Source: [`diagrams/bringing-it-together.drawio`](/content/15_Building_Microservices/17_Bringing_It_All_Together/diagrams/bringing-it-together.drawio), page 1.*

## Communication and workflow

Choose a communication style per interaction: synchronous request-response when the caller needs an answer now, asynchronous messaging when it does not, events for facts that many services may care about, and common data for large batch hand-offs ([topic 4](#15_Building_Microservices/04_Microservice_Communication_Styles/concepts/styles-of-communication-and-mixing-them)). Then pick technology that makes backward compatibility easy and interfaces explicit: REST with OpenAPI, gRPC with Protocol Buffers, GraphQL at the edge, and Kafka or RabbitMQ for messages, with schemas checked for breaking changes in the pipeline ([topic 5](#15_Building_Microservices/05_Implementing_Microservice_Communication/concepts/catching-breaking-changes-early)).

Business processes that span services cannot rely on one database transaction, and two-phase commit between services couples them too tightly. Model them as sagas: local transactions with compensating actions, ordered so failures happen early, with a pivot after which you fail forward. Orchestrate long or complex flows, ideally on a durable workflow engine such as Temporal, and choreograph short, stable ones with correlation IDs ([topic 6](#15_Building_Microservices/06_Workflow/concepts/sagas)). In interviews, label every arrow in your diagram with its style and say what happens when it fails.

```python
arrows = [("checkout", "pricing", "sync", "fallback: cached price"),
          ("checkout", "orders", "sync", "fail: show error"),
          ("orders", "*", "event OrderPlaced", "redelivery: idempotent consumers"),
          ("orders", "fulfilment", "saga step", "compensate: release stock")]
for src, dst, style, failure in arrows:
    print(f"{src:>9} -> {dst:<10} {style:<18} {failure}")
# Output:
#  checkout -> pricing    sync               fallback: cached price
#  checkout -> orders     sync               fail: show error
#    orders -> *          event OrderPlaced  redelivery: idempotent consumers
#    orders -> fulfilment saga step          compensate: release stock
```

Choose a communication style per interaction, keep interfaces explicit and compatible, and coordinate cross-service work with sagas rather than distributed transactions.

![Communication and workflow](/content/15_Building_Microservices/17_Bringing_It_All_Together/diagrams/bringing-it-together-2-communication-and-workflow.png)

*Source: [`diagrams/bringing-it-together.drawio`](/content/15_Building_Microservices/17_Bringing_It_All_Together/diagrams/bringing-it-together.drawio), page 2.*

## Build and deployment

Each service needs its own fast path to production: continuous integration with short-lived branches, a pipeline that builds an artifact once and promotes it through environments, and continuous delivery so every passing change is releasable ([topic 7](#15_Building_Microservices/07_Build/concepts/artifact-creation)). Whether code lives in one repository per service, a repository per team or a monorepo matters less than whether each service still builds and deploys on its own; remember that an atomic commit is not an atomic deploy.

Deployment turns one logical service into several isolated instances across zones and environments. Automate everything with infrastructure as code, deploy without downtime using readiness checks and rolling or blue-green updates, and manage desired state declaratively, for example with Kubernetes and GitOps. Prefer the most managed platform your services fit, from PaaS and functions to managed Kubernetes. Separate deployment from release with feature toggles and canaries, and let metrics decide whether a rollout continues ([topic 8](#15_Building_Microservices/08_Deployment/concepts/separating-deployment-from-release-and-progressive-delivery)). In interviews, trace one change from commit to 100% of traffic, naming each gate and how it would roll back.

```text
commit -> CI (unit, lint, scan) -> artifact sha256:... -> service + contract tests
       -> deploy staging -> deploy prod (dark) -> canary 5% -> 25% -> 100%
                                         rollback at any step: route traffic back / flip toggle
```

Give each service its own pipeline that builds once and promotes the same artifact, automate deployment fully, and release progressively with automated checks.

![Build and deployment](/content/15_Building_Microservices/17_Bringing_It_All_Together/diagrams/bringing-it-together-3-build-and-deployment.png)

*Source: [`diagrams/bringing-it-together.drawio`](/content/15_Building_Microservices/17_Bringing_It_All_Together/diagrams/bringing-it-together.drawio), page 3.*

## Testing and observability

Test services mostly in isolation: unit tests for domain logic, service tests through the real interface with stubbed collaborators, and consumer-driven contract tests so providers know when they would break a consumer ([topic 9](#15_Building_Microservices/09_Testing/concepts/contract-tests-and-consumer-driven-contracts)). Keep end-to-end tests few, owned and fast, because they are flaky, slow and push teams toward lockstep releases. Some testing must happen in production, made safe by marking test traffic and limiting blast radius, and fast recovery often matters more than one more pre-release gate.

Production is where you learn how the system really behaves, so build observability in from the start: aggregated structured logs, metrics with controlled cardinality, and distributed traces, all connected by a trace ID and instrumented with OpenTelemetry ([topic 10](#15_Building_Microservices/10_From_Monitoring_to_Observability/concepts/distributed-tracing-how-it-works)). Define SLOs from the user's perspective, spend error budgets deliberately, alert on burn rate rather than noise, and monitor business outcomes such as orders per minute. In interviews, connect testing and observability: what you cannot test before release, you must be able to see and roll back quickly after it.

```python
confidence_sources = {"unit": "logic", "service": "one service's interface", "contract": "service pairs",
                      "e2e (few)": "critical journeys", "production telemetry": "real behavior"}
for source, covers in confidence_sources.items():
    print(f"{source:<21} -> {covers}")
# Output:
# unit                  -> logic
# service               -> one service's interface
# contract              -> service pairs
# e2e (few)             -> critical journeys
# production telemetry  -> real behavior
```

Get confidence from isolated tests and contracts before release, and from connected logs, metrics, traces and SLOs after it.

![Testing and observability](/content/15_Building_Microservices/17_Bringing_It_All_Together/diagrams/bringing-it-together-4-testing-and-observability.png)

*Source: [`diagrams/bringing-it-together.drawio`](/content/15_Building_Microservices/17_Bringing_It_All_Together/diagrams/bringing-it-together.drawio), page 4.*

## Security and resiliency

More services mean more endpoints, credentials and traffic to protect. Apply least privilege and defense in depth, automate security checks in every pipeline, and treat credentials as things that will leak: short-lived, narrowly scoped and quickly revocable ([topic 11](#15_Building_Microservices/11_Security/concepts/rotation-revocation-and-limiting-scope)). Move toward zero trust where data is sensitive: mutual TLS between services, tokens that carry the end user's identity, and fine-grained authorization in the service that owns the data, which avoids the confused deputy problem. Encrypt data in transit and at rest, with keys managed in a KMS.

Assume failure is constant. Set resilience targets per service from the business cost of failure, degrade gracefully when optional dependencies fail, and apply the stability patterns: time-outs everywhere, controlled retries with backoff and jitter, bulkheads, circuit breakers, redundancy across zones and idempotent operations ([topic 12](#15_Building_Microservices/12_Resiliency/concepts/circuit-breakers)). Choose consistency or availability per piece of data, test your assumptions with chaos experiments and game days, and learn from incidents without blame. In interviews, for every dependency you draw, say how it is secured and what happens when it is slow or down.

```text
for each dependency ask:
  who may call it, and how is that proven?        (mTLS identity, token, policy)
  what does it see about the end user?             (claims passed, object-level checks)
  what if it is slow?                              (time-out, deadline, bulkhead)
  what if it is down?                              (fallback, breaker, queue, degrade)
  what if a request is repeated?                   (idempotency key)
```

Secure every service as if the network were hostile and design every dependency as if it will fail, then verify both with automation and experiments.

![Security and resiliency](/content/15_Building_Microservices/17_Bringing_It_All_Together/diagrams/bringing-it-together-5-security-and-resiliency.png)

*Source: [`diagrams/bringing-it-together.drawio`](/content/15_Building_Microservices/17_Bringing_It_All_Together/diagrams/bringing-it-together.drawio), page 5.*

## Scaling and user interfaces

Scale along the axis that relieves the bottleneck you measured: vertical scaling for quick headroom, horizontal duplication for stateless request load, data partitioning for data volume and writes, and functional decomposition for parts with different needs ([topic 13](#15_Building_Microservices/13_Scaling/concepts/the-four-axes-of-scaling)). Start small, combine axes as load grows, use CQRS and event sourcing only where read and write shapes truly differ, cache in as few places as possible with clear freshness rules, and autoscale within limits that protect downstream systems.

User interfaces are where capabilities from many services meet users on many channels. Decide who owns each part of the interface: stream-aligned teams that own their screens avoid the bottleneck of a central frontend team, supported by a design system ([topic 14](#15_Building_Microservices/14_User_Interfaces/concepts/toward-stream-aligned-teams)). Split web frontends by page first and by widget only when several teams share a page. Aggregate backend calls with backends for frontends owned by each client team, or with a federated GraphQL graph, rather than one central gateway that every team must change. In interviews, scale and aggregate per channel, and keep business rules out of gateways and BFFs.

```python
layers = ["CDN (public pages)", "web BFF (per team)", "services (business rules)", "data (partitioned when needed)"]
print(" -> ".join(layers))
# Output:
# CDN (public pages) -> web BFF (per team) -> services (business rules) -> data (partitioned when needed)
```

Scale the measured bottleneck along the right axis, cache sparingly, and give each user interface channel aggregation owned by the team that builds it.

![Scaling and user interfaces](/content/15_Building_Microservices/17_Bringing_It_All_Together/diagrams/bringing-it-together-6-scaling-and-user-interfaces.png)

*Source: [`diagrams/bringing-it-together.drawio`](/content/15_Building_Microservices/17_Bringing_It_All_Together/diagrams/bringing-it-together.drawio), page 6.*

## Organization and architecture

Architecture and organization must match. Conway's law means systems copy communication structures, so design teams around business capabilities, keep them small and autonomous within clear limits, and give each service one owning team that also runs it ([topic 15](#15_Building_Microservices/15_Organizational_Structures/concepts/conway-s-law)). Support those teams with platform teams that provide a self-service paved road, enabling teams and communities of practice that spread skills, and internal open source for changes other teams need. Watch for shared services, slow reviews, orphaned services and boundaries that cross time zones.

The architect's job in this world is to keep the system changeable: focus on boundaries and shared contracts, connect strategic goals to a few principles and concrete practices, check them with fitness functions, record decisions in ADRs, grow other people's design skills, and govern through a short required standard (monitoring, interfaces, architectural safety), exemplars, thin templates and paved roads ([topic 16](#15_Building_Microservices/16_The_Evolutionary_Architect/concepts/the-required-standard-monitoring-and-interfaces)). In interviews for senior roles, expect questions about people and process as much as technology, and answer them with the same trade-off thinking.

```text
want                                 organize                          govern with
-----------------------------------  --------------------------------  ------------------------------
independent delivery                 stream-aligned teams own services  contracts, CI checks
consistent operations                platform team, paved road          required standard, templates
shared skills across teams           enabling teams, communities        exemplars, ADRs, coaching
```

Design teams and architecture together, and let architects guide evolution through principles, standards and platforms rather than central approval.

![Organization and architecture](/content/15_Building_Microservices/17_Bringing_It_All_Together/diagrams/bringing-it-together-7-organization-and-architecture.png)

*Source: [`diagrams/bringing-it-together.drawio`](/content/15_Building_Microservices/17_Bringing_It_All_Together/diagrams/bringing-it-together.drawio), page 7.*

## Further reading

This course used public documentation and well-known references throughout, and they are good next steps. For design and boundaries: Eric Evans's *Domain-Driven Design* and Vaughn Vernon's *Implementing Domain-Driven Design*; Alberto Brandolini's material on event storming. For data and distributed systems: *Designing Data-Intensive Applications*, which has its own course on this site. For delivery and organizations: *Accelerate* (Forsgren, Humble and Kim), *Continuous Delivery* (Humble and Farley) and *Team Topologies* (Skelton and Pais). For operations: Google's *Site Reliability Engineering* and *The Site Reliability Workbook*, both free online. For architecture: *Building Evolutionary Architectures* (Ford, Parsons, Kua and Sadalage) and Martin Fowler's articles on microservices, the strangler fig and feature toggles.

Primary documentation is just as valuable and more current than any book: Kubernetes concepts, the gRPC and Protocol Buffers guides, OpenAPI and AsyncAPI specifications, Kafka and RabbitMQ documentation, OpenTelemetry, Istio and Envoy, Temporal, Pact, HashiCorp Vault, the OWASP API Security Top 10, the NIST Cybersecurity Framework and the GOV.UK Service Manual. In interviews, being able to say where a fact comes from, and that it may be version-specific, is a mark of seniority.

```text
area             start with
---------------  -------------------------------------------------------------
boundaries       Domain-Driven Design; event storming material
data             Designing Data-Intensive Applications (course 14 on this site)
delivery         Accelerate; Continuous Delivery
teams            Team Topologies
operations       Site Reliability Engineering; The Site Reliability Workbook
architecture     Building Evolutionary Architectures; Fowler's articles
```

Go deeper with the classic books on domain design, data, delivery, teams, operations and architecture, and with the primary documentation of the tools you use.

![Further reading](/content/15_Building_Microservices/17_Bringing_It_All_Together/diagrams/bringing-it-together-8-further-reading.png)

*Source: [`diagrams/bringing-it-together.drawio`](/content/15_Building_Microservices/17_Bringing_It_All_Together/diagrams/bringing-it-together.drawio), page 8.*

## Looking forward and final words

The technology around microservices keeps changing. Platforms take on more of the undifferentiated work: managed Kubernetes, serverless containers, service meshes without sidecars, and internal developer platforms built on tools such as Backstage. Durable workflow engines make sagas easier. WebAssembly may become a lighter unit of deployment. AI assistants increasingly help write, review and operate code. None of this changes the core ideas: independent deployability, boundaries that follow the business, owned data, explicit contracts, designing for failure and teams aligned with what they own.

The final message of this course is to treat microservices as one option with real costs, not a goal. Start with a clear reason, move in small steps, measure whether each step helped, and be willing to stop or merge services when the cost outweighs the benefit. Many successful systems are well-structured monoliths; many others are hundreds of services. What they share is that the architecture fits the organization, the problem and the people. In interviews, that balanced judgment, explaining when not to use microservices as clearly as when to use them, is what distinguishes a senior engineer.

```python
def next_step(goal_defined, last_step_helped, cost_rising):
    if not goal_defined:
        return "define the goal and how to measure it"
    if last_step_helped and not cost_rising:
        return "take the next small step"
    if not last_step_helped:
        return "stop, learn, consider merging back"
    return "pause and invest in platform and tooling"

print(next_step(True, True, False))
print(next_step(True, False, True))
# Output:
# take the next small step
# stop, learn, consider merging back
```

Tools will change, but the core ideas will not: choose microservices for a clear reason, move in small measured steps, and let the architecture fit the organization and its people.

![Looking forward and final words](/content/15_Building_Microservices/17_Bringing_It_All_Together/diagrams/bringing-it-together-9-looking-forward-and-final-words.png)

*Source: [`diagrams/bringing-it-together.drawio`](/content/15_Building_Microservices/17_Bringing_It_All_Together/diagrams/bringing-it-together.drawio), page 9.*
