# The Evolutionary Architect

## What's in a name: the architect's role

The job title "architect" is borrowed from building design, and the comparison misleads. A building's architect produces a detailed plan up front, and the building is then constructed to that plan and changes little for decades. Software changes all the time: requirements shift, load grows, technologies come and go, and the system is never finished. An architect who hands down a detailed design and walks away produces documents that are out of date within months.

In software, the title covers very different roles: enterprise architects who set direction across a whole company, solution architects who design one system with a client, and engineers who are informally "the architect" of their team's services. What they should share is responsibility for the system's overall shape and its ability to change, more than for the details of any one component. Many organizations now spread this responsibility across senior engineers rather than giving it to a separate group. In interviews, describe architecture as a continuous activity done with teams, not a phase that ends with a diagram.

```text
building architect                     software architect
-------------------------------------  ---------------------------------------------
detailed plan before construction      direction that evolves with the system
little change after completion         constant change; never "done"
plan is followed by builders           decisions made with the teams that build
```

The building metaphor suggests fixed up-front plans, but software architecture is a continuous activity that keeps a changing system able to change.

![What's in a name: the architect's role](/content/15_Building_Microservices/16_The_Evolutionary_Architect/diagrams/evolutionary-architect-1-what-s-in-a-name-the-architect-s-role.png)

*Source: [`diagrams/evolutionary-architect.drawio`](/content/15_Building_Microservices/16_The_Evolutionary_Architect/diagrams/evolutionary-architect.drawio), page 1.*

## What is software architecture?

There is no single accepted definition. A useful one: software architecture is the set of decisions that are hard to change later, and that shape how the system is built, operated and evolved. For microservices, those include where service boundaries are, how services communicate, how data is owned, what every service must provide to be operable, and the technology and platform choices that many services depend on.

Another useful view is that architecture is the shared understanding of the important parts of the system among the people who build it. If no engineer can explain how a request flows from the edge to the database, the system has an architecture, but nobody controls it. That makes communication part of the work: diagrams such as those in the C4 model (context, containers, components, code), architecture decision records, and conversations. Not every decision is architectural. Which library a service uses to parse JSON can change cheaply inside the service; a decision about the event format five services consume cannot. In interviews, distinguish expensive-to-reverse decisions from cheap ones and spend design effort on the former.

```python
decisions = {"JSON library inside orders": 1, "event schema used by 5 services": 8,
             "service boundary between orders and billing": 9, "log format convention": 6}
architectural = sorted((d for d, cost in decisions.items() if cost >= 6), key=decisions.get, reverse=True)
print("needs architectural attention:", architectural)
# Output:
# needs architectural attention: ['service boundary between orders and billing', 'event schema used by 5 services', 'log format convention']
```

Software architecture is the set of decisions that are expensive to reverse and the shared understanding of them, so focus design effort where change is costly.

![What is software architecture?](/content/15_Building_Microservices/16_The_Evolutionary_Architect/diagrams/evolutionary-architect-2-what-is-software-architecture.png)

*Source: [`diagrams/evolutionary-architect.drawio`](/content/15_Building_Microservices/16_The_Evolutionary_Architect/diagrams/evolutionary-architect.drawio), page 2.*

## Making change possible

A system that cannot change will eventually fail its users: the business moves, and the software cannot follow. The architect's main job is therefore to keep the system changeable. That means reducing the cost of likely changes rather than predicting the future in detail. You cannot know which features come next, but you can make sure a typical feature touches one service, that services can be deployed independently, that interfaces can evolve without breaking consumers, and that the platform makes building, testing and releasing cheap.

It also means accepting that some decisions will be wrong and making them reversible where you can. Prefer choices that can be undone: one service on a new database before migrating ten; a feature behind a toggle; a strangler-fig migration rather than a rewrite. Distinguish reversible decisions (try, measure, adjust) from irreversible ones (take more time, involve more people). Amazon's well-known framing of "two-way door" versus "one-way door" decisions makes the same point. In interviews, say how your design makes the next likely change cheap and which of your decisions are one-way doors.

```python
options = [
    ("migrate all 10 services to the new database at once", "one-way", 10),
    ("move 1 low-risk service first, measure, continue", "two-way", 1),
]
for name, door, blast in options:
    print(f"{door:<8} blast radius {blast:>2} services: {name}")
# Output:
# one-way  blast radius 10 services: migrate all 10 services to the new database at once
# two-way  blast radius  1 services: move 1 low-risk service first, measure, continue
```

Keep the system changeable by making likely changes cheap and decisions reversible where possible, and take more care with the few that are not.

![Making change possible](/content/15_Building_Microservices/16_The_Evolutionary_Architect/diagrams/evolutionary-architect-3-making-change-possible.png)

*Source: [`diagrams/evolutionary-architect.drawio`](/content/15_Building_Microservices/16_The_Evolutionary_Architect/diagrams/evolutionary-architect.drawio), page 3.*

## An evolutionary vision for the architect

An evolutionary architect accepts that the system will change in ways nobody can plan and works to guide that change rather than control it. Instead of designing every service, they set direction and constraints: the goals the system serves, the principles teams follow, the rules every service must meet, and the platform that makes the right thing easy. Within those, teams decide for themselves how their services work.

This shifts attention to the spaces between services, where decisions affect many teams: communication protocols, data ownership, contracts, observability standards, security rules. Inside a service, the team knows best. The architect stays close to the work, pairing with teams, reviewing designs, and spending time in the code, so their guidance reflects reality. They also watch how the system actually evolves and adjust principles when they no longer serve the goals. Neal Ford, Rebecca Parsons and Patrick Kua's book *Building Evolutionary Architectures* develops this view, including automated fitness functions. In interviews, describe the architect as setting the frame and supporting teams within it.

```text
architect focuses on (between services)     teams decide (within their services)
------------------------------------------  -----------------------------------------
protocols, contracts, event standards        internal design and code structure
data ownership rules                         storage schema and indexes
observability and security requirements      libraries, frameworks on the paved road
platform and paved road                      release timing and testing approach
```

An evolutionary architect guides change by setting goals, principles, standards and platforms, and leaves decisions inside each service to its team.

![An evolutionary vision for the architect](/content/15_Building_Microservices/16_The_Evolutionary_Architect/diagrams/evolutionary-architect-4-an-evolutionary-vision-for-the-architect.png)

*Source: [`diagrams/evolutionary-architect.drawio`](/content/15_Building_Microservices/16_The_Evolutionary_Architect/diagrams/evolutionary-architect.drawio), page 4.*

## Defining system boundaries

Where the architect's attention pays off most is at the boundaries: between services, between teams, and between the system and the outside world. Decisions there are expensive to change and affect many people; decisions inside a service are cheap and local. A badly drawn boundary leads to chatty interfaces, coordinated releases and confused ownership for years, while a poor internal design can be refactored by one team in a week.

Practical work at the boundaries includes reviewing proposed new services and splits (does the boundary match a business capability and a team?), keeping a map of services and their dependencies, watching for coupling signals such as services that always deploy together or teams that constantly change each other's code, and setting rules for how services talk (sync or async, which formats, how errors and versions are handled). The architect does not need to approve every endpoint, but should make sure each team understands the effect of its interfaces on others. In interviews, show where you would invest review effort: new boundaries and shared contracts, not internal code.

```python
deploys = [{"orders", "billing"}, {"orders", "billing"}, {"search"}, {"orders", "billing", "email"}, {"catalog"}]
pairs = {}
for d in deploys:
    for a in d:
        for b in d:
            if a < b:
                pairs[(a, b)] = pairs.get((a, b), 0) + 1
print("boundary to review:", max(pairs, key=pairs.get), pairs[max(pairs, key=pairs.get)], "joint deploys")
# Output:
# boundary to review: ('billing', 'orders') 3 joint deploys
```

Concentrate architectural attention on boundaries between services, teams and the outside world, where decisions are expensive and affect many people.

![Defining system boundaries](/content/15_Building_Microservices/16_The_Evolutionary_Architect/diagrams/evolutionary-architect-5-defining-system-boundaries.png)

*Source: [`diagrams/evolutionary-architect.drawio`](/content/15_Building_Microservices/16_The_Evolutionary_Architect/diagrams/evolutionary-architect.drawio), page 5.*

## A social construct and habitability

Architecture is a social construct: it exists in the agreements, understanding and habits of the people who build the system, as much as in the code. A principle nobody knows about has no effect; a convention everyone follows is part of the architecture even if it was never written down. So much of the architect's work is social: explaining the reasoning behind decisions, listening to teams, building agreement, and noticing when practice has drifted from what was intended.

Habitability, a term from Richard Gabriel's essays on software patterns, describes how comfortable a codebase is for the people who live in it: whether developers can understand it, find their way around and change it with confidence. A system with an elegant diagram but confusing code, inconsistent conventions and opaque tooling is not habitable, and people working in it will make poor changes. Architects should care about the developer's daily experience: clear service templates, consistent structure across services, good documentation, fast builds and readable code. In interviews, mention that architecture succeeds only when the people building the system understand it and find it pleasant to work in.

```python
survey = {"I can find where a feature lives": 3.1, "builds are fast enough": 2.4,
          "services follow the same conventions": 2.2, "docs answer my questions": 3.6}   # 1-5 scale
worst = sorted(survey, key=survey.get)[:2]
print("habitability priorities:", worst)
# Output:
# habitability priorities: ['services follow the same conventions', 'builds are fast enough']
```

Architecture lives in people's shared understanding, so explain decisions and keep the system habitable for the developers who work in it every day.

![A social construct and habitability](/content/15_Building_Microservices/16_The_Evolutionary_Architect/diagrams/evolutionary-architect-6-a-social-construct-and-habitability.png)

*Source: [`diagrams/evolutionary-architect.drawio`](/content/15_Building_Microservices/16_The_Evolutionary_Architect/diagrams/evolutionary-architect.drawio), page 6.*

## Strategic goals, principles and practices

A principled approach links technical decisions to what the organization is trying to achieve. Strategic goals come from the business: expand into three new countries next year, cut onboarding time for customers, reduce infrastructure cost by 20%. The architect usually does not set them but must understand them. Principles are rules that guide decisions toward those goals, such as "each service owns its data", "prefer managed services over self-hosted", or "every interface must be backward compatible for 90 days". Keep the list short, fewer than about ten, so people remember them.

Practices are the concrete, detailed ways principles are carried out: "use the shared pipeline template", "publish OpenAPI documents to the catalog", "run consumer-driven contract tests". Practices are more technology-specific and change more often; principles change rarely. Combine them so every practice traces back to a principle and every principle to a goal; this lets teams understand why, and lets them propose a better practice that still meets the principle. In interviews, present a design together with the principle it follows and the goal behind it.

```text
strategic goal                    principle                              practice
--------------------------------  -------------------------------------  -----------------------------------
launch in 3 new countries         country rules are pluggable, not forks  tax and address modules as plug-ins
teams ship independently          services own their data                 no shared schemas; events via Kafka
cut infra cost 20%                prefer managed and autoscaled           Cloud Run or HPA with sensible max
```

Link practices to principles and principles to strategic goals, so every technical rule has a visible reason that teams can understand and improve on.

![Strategic goals, principles and practices](/content/15_Building_Microservices/16_The_Evolutionary_Architect/diagrams/evolutionary-architect-7-strategic-goals-principles-and-practices.png)

*Source: [`diagrams/evolutionary-architect.drawio`](/content/15_Building_Microservices/16_The_Evolutionary_Architect/diagrams/evolutionary-architect.drawio), page 7.*

## A real-world example of principles and practices

A public example of principles and practices at scale is the UK Government Digital Service (GDS). Its Service Standard sets 14 points that every public-facing government service must meet, such as "make the service simple to use", "use and contribute to open standards, common components and patterns", "make new source code open" and "operate a reliable service". The Technology Code of Practice adds technology-focused principles, for example using cloud first, making things open and avoiding lock-in. Services are assessed against the standard at key stages, by peers rather than a remote authority.

The practices sit underneath: the GOV.UK Design System provides components and patterns that make the "simple to use" point easier to meet, GOV.UK Notify and GOV.UK Pay are shared platforms that teams can adopt instead of building their own, and published guidance explains how to meet each point. The example shows the structure working: a short list of principles, practices and shared components that make following them easy, and peer review to keep everyone aligned. In interviews, a concrete example like this shows you understand how principles become day-to-day behavior.

```text
level        GOV.UK example
-----------  ---------------------------------------------------------------
goal         public services that are simple, reliable and cost-effective
principles   Service Standard (14 points), Technology Code of Practice
practices    GOV.UK Design System, Notify, Pay, published service manual
governance   peer service assessments at key stages
```

The UK Government Digital Service shows principles and practices working at scale: a short standard, shared components and platforms, and peer assessment.

![A real-world example of principles and practices](/content/15_Building_Microservices/16_The_Evolutionary_Architect/diagrams/evolutionary-architect-8-a-real-world-example-of-principles-and-practices.png)

*Source: [`diagrams/evolutionary-architect.drawio`](/content/15_Building_Microservices/16_The_Evolutionary_Architect/diagrams/evolutionary-architect.drawio), page 8.*

## Guiding an evolutionary architecture

Principles drift unless something checks them. Fitness functions, from *Building Evolutionary Architectures*, are automated checks that measure whether the system still has a property you care about. Some run in the pipeline: dependency rules (ArchUnit for Java, import-linter for Python), a check that no service connects to another's database, contract tests, maximum response time in a performance test. Others run in production: SLO compliance, cost per transaction, the number of services that deploy together.

Fitness functions make architecture testable and give fast feedback when a change pushes the system in the wrong direction. Combine them with lightweight decision records: an architecture decision record (ADR) is a short document stating a decision, its context, the alternatives and the consequences, stored next to the code. ADRs explain why things are the way they are, long after the people who decided have moved on. Revisit decisions when their context changes. In interviews, give one or two fitness functions you would add for a key architectural property, and mention ADRs for recording decisions.

```python
imports = {"orders": ["orders.db", "billing.api"], "billing": ["billing.db"], "reports": ["orders.db", "billing.db"]}

def no_foreign_db_access(imports):                   # fitness function: services own their data
    return [(svc, mod) for svc, mods in imports.items() for mod in mods
            if mod.endswith(".db") and not mod.startswith(svc + ".")]

violations = no_foreign_db_access(imports)
print("PASS" if not violations else f"FAIL: {violations}")
# Output:
# FAIL: [('reports', 'orders.db'), ('reports', 'billing.db')]
```

Guide an evolving architecture with automated fitness functions that check its key properties and with short decision records that explain why choices were made.

![Guiding an evolutionary architecture](/content/15_Building_Microservices/16_The_Evolutionary_Architect/diagrams/evolutionary-architect-9-guiding-an-evolutionary-architecture.png)

*Source: [`diagrams/evolutionary-architect.drawio`](/content/15_Building_Microservices/16_The_Evolutionary_Architect/diagrams/evolutionary-architect.drawio), page 9.*

## Architecture in a stream-aligned organization

In an organization of autonomous, stream-aligned teams, a central architecture group that makes every decision becomes a bottleneck and loses touch with the code. Architecture still matters, but it is distributed. Each team makes architectural decisions for its own services; the architect, or a small group of senior engineers, focuses on cross-team concerns and helps teams make good decisions rather than making decisions for them.

Common mechanisms include an advice process, where anyone can make an architectural decision as long as they seek advice from those affected and from people with expertise, and record it in an ADR; an architecture forum where teams present decisions with cross-team impact and get feedback; and a technical vision document or radar that lists recommended, allowed and discouraged technologies. Some organizations have a principal engineer or architect embedded with a group of teams instead of a separate department. In interviews, describe how decisions get made without a central approval board, and what stops teams from making incompatible choices on shared concerns.

```text
decision                                   who decides             mechanism
-----------------------------------------  ----------------------  ----------------------------
internal design of the search service      search team             team ADR
new event format consumed by 4 teams       proposing team          advice process + forum review
adopting a new database technology         proposing team          advice from platform + radar
company-wide auth protocol                 architecture group      RFC with wide consultation
```

In stream-aligned organizations, teams make their own architectural decisions through advice processes and ADRs, while architects focus on cross-team concerns and coaching.

![Architecture in a stream-aligned organization](/content/15_Building_Microservices/16_The_Evolutionary_Architect/diagrams/evolutionary-architect-10-architecture-in-a-stream-aligned-organization.png)

*Source: [`diagrams/evolutionary-architect.drawio`](/content/15_Building_Microservices/16_The_Evolutionary_Architect/diagrams/evolutionary-architect.drawio), page 10.*

## Building a team

An architect's influence scales through people. One person cannot review every design or answer every question, so a large part of the job is growing others: helping engineers in each team learn to make good architectural decisions, understand trade-offs and see the system-wide effects of their choices. Over time, each team should have people who think architecturally, and the architect becomes a coach and connector more than a decision-maker.

Practical ways to do this include involving engineers in design discussions and letting them lead some, pairing on hard design problems, reviewing ADRs with feedback rather than verdicts, running architecture katas (practice design exercises), and sharing the reasoning behind decisions, not just the outcomes. Giving people real responsibility, with support, is how they grow. This also reduces the bus factor: knowledge of the system's shape should not live in one head. In interviews, especially for senior and staff roles, describe how you have grown others' design skills; interviewers often probe this as much as technical knowledge.

```python
adrs_last_quarter = {"architect": 6, "team-pay": 1, "team-search": 0, "team-checkout": 1}
team_share = 1 - adrs_last_quarter["architect"] / sum(adrs_last_quarter.values())
print(f"decisions led by teams: {team_share:.0%} (goal: most of them)")
# Output:
# decisions led by teams: 25% (goal: most of them)
```

An architect's reach depends on growing others, so coach engineers to make good design decisions until most decisions are led by the teams themselves.

![Building a team](/content/15_Building_Microservices/16_The_Evolutionary_Architect/diagrams/evolutionary-architect-11-building-a-team.png)

*Source: [`diagrams/evolutionary-architect.drawio`](/content/15_Building_Microservices/16_The_Evolutionary_Architect/diagrams/evolutionary-architect.drawio), page 11.*

## The required standard: monitoring and interfaces

Autonomy needs a floor: a small set of things every service must do, so that the system as a whole can be operated, secured and evolved. Call it the required standard. It should be short, enforced through templates and automation where possible, and based on what helps the whole system rather than personal preferences.

Monitoring is the first area: every service must emit the same basic telemetry so that people can understand any service during an incident without learning its quirks. That means structured logs with standard fields and trace IDs, standard metrics such as request rate, errors and duration with agreed labels, health and readiness endpoints, and trace propagation. Interfaces are the second: a small number of agreed communication styles and formats (for example REST with OpenAPI and Kafka with Avro), consistent error formats, versioning rules and documentation in the catalog. Every additional protocol makes the whole system harder to understand and operate. In interviews, list what you would require of every service, and keep the list short enough to be enforced.

```python
REQUIRED = {"structured_logs", "trace_propagation", "red_metrics", "health_endpoint", "openapi_published"}
services = {"orders": REQUIRED | {"slo_defined"}, "legacy-fx": {"health_endpoint", "red_metrics"}}
for svc, has in services.items():
    missing = sorted(REQUIRED - has)
    print(f"{svc}: {'meets standard' if not missing else 'missing ' + ', '.join(missing)}")
# Output:
# orders: meets standard
# legacy-fx: missing openapi_published, structured_logs, trace_propagation
```

Every service must meet a short required standard for monitoring and interfaces, so the whole system stays operable and understandable.

![The required standard: monitoring and interfaces](/content/15_Building_Microservices/16_The_Evolutionary_Architect/diagrams/evolutionary-architect-12-the-required-standard-monitoring-and-interfaces.png)

*Source: [`diagrams/evolutionary-architect.drawio`](/content/15_Building_Microservices/16_The_Evolutionary_Architect/diagrams/evolutionary-architect.drawio), page 12.*

## Architectural safety

The third part of the required standard is architectural safety: each service must protect the system from itself and from its dependencies. One badly behaved service should not be able to take down others. That means every service sets time-outs on outbound calls, uses circuit breakers or equivalent protection for critical dependencies, limits its own concurrency and resource use, handles bad input without crashing, and returns errors in a consistent, meaningful way.

It also covers behavior that keeps services safe to call: idempotent handling of retried requests where appropriate, respecting rate limits, not retrying aggressively, and failing fast when overloaded rather than queuing indefinitely. These are the stability patterns from topic 12, turned into required behavior, often provided by shared libraries, the service template or a service mesh. Test them: fault-injection tests in the pipeline, chaos experiments in production. In interviews, describe architectural safety as a non-negotiable standard rather than a team preference, because a single unsafe service is everyone's problem.

```python
outbound_calls = [{"svc": "orders", "to": "pricing", "timeout_ms": 500, "breaker": True},
                  {"svc": "orders", "to": "fraud", "timeout_ms": None, "breaker": False},
                  {"svc": "search", "to": "catalog", "timeout_ms": 300, "breaker": True}]
unsafe = [f"{c['svc']} -> {c['to']}" for c in outbound_calls if not c["timeout_ms"] or not c["breaker"]]
print("unsafe calls:", unsafe)
# Output:
# unsafe calls: ['orders -> fraud']
```

Architectural safety requires every service to protect the system with time-outs, circuit breakers, resource limits and fail-fast behavior, as a non-negotiable standard.

![Architectural safety](/content/15_Building_Microservices/16_The_Evolutionary_Architect/diagrams/evolutionary-architect-13-architectural-safety.png)

*Source: [`diagrams/evolutionary-architect.drawio`](/content/15_Building_Microservices/16_The_Evolutionary_Architect/diagrams/evolutionary-architect.drawio), page 13.*

## Governance, exemplars and tailored templates

Governance means making sure the system meets its standards and moves toward its goals. Done badly, it is an approval board that slows everything; done well, it makes compliance the easiest path. Two tools help. Exemplars are real services, in production, that follow the principles and standards well; teams can read their code and copy patterns from something proven, not from a slide. Keep a few up to date and point new teams at them.

A tailored microservice template, sometimes called a chassis or service skeleton, is a starting codebase for a new service that already includes the required standard: logging, metrics, tracing, health checks, configuration, a pipeline, a Dockerfile and resilience defaults. Tools such as Backstage software templates or Cookiecutter generate it. Caution is warranted: if the template becomes a heavy shared framework that every service must upgrade in lockstep, you have created coupling; if it is forced on teams, it will be resented and worked around. Keep it thin, let services diverge after creation, and maintain it like a product. In interviews, propose templates and exemplars as governance that helps rather than blocks.

```text
service template (illustrative skeleton)
orders/
├── Dockerfile               non-root, pinned base image
├── .github/workflows/ci.yml shared pipeline steps
├── src/observability.py     JSON logs, OTel tracing, RED metrics
├── src/http_client.py       time-outs, retries with jitter, circuit breaker
├── src/health.py            /healthz and /readyz
└── catalog-info.yaml        owner, lifecycle, API links
```

Govern through exemplars and thin service templates that build the standard in, keeping them optional enough that they do not become a coupling framework.

![Governance, exemplars and tailored templates](/content/15_Building_Microservices/16_The_Evolutionary_Architect/diagrams/evolutionary-architect-14-governance-exemplars-and-tailored-templates.png)

*Source: [`diagrams/evolutionary-architect.drawio`](/content/15_Building_Microservices/16_The_Evolutionary_Architect/diagrams/evolutionary-architect.drawio), page 14.*

## The paved road at scale

The paved road (topic 15) is how governance scales across many teams: the supported, easy way to build, deploy and run services, provided by the platform. At scale, make the paved road clearly better than the alternatives: faster to start, with security, observability and compliance built in, and with support from the platform team. Teams then choose it because it saves them work, not because they are told to.

The paved road has to evolve as needs change, guided by feedback from teams and by the goals and principles. When many teams leave it in the same direction, that is a signal that the road should move. Leaving the road must remain possible, with clear expectations: the team takes on the work the road would have done for it, such as patching, monitoring integration and security reviews. Measure adoption, onboarding time for new services and the number of off-road services as indicators of whether the road works. In interviews, describe a paved road that earns adoption, and how you would learn from teams who leave it.

```python
services = {"on paved road": 74, "off road (approved, self-supported)": 9, "off road (unknown)": 3}
total = sum(services.values())
for k, n in services.items():
    print(f"{k:<38}{n / total:>5.0%}")
# Output:
# on paved road                           86%
# off road (approved, self-supported)     10%
# off road (unknown)                       3%
```

At scale, the paved road should win adoption by being easier and safer, evolve from team feedback, and leave room to step off with clear responsibilities.

![The paved road at scale](/content/15_Building_Microservices/16_The_Evolutionary_Architect/diagrams/evolutionary-architect-15-the-paved-road-at-scale.png)

*Source: [`diagrams/evolutionary-architect.drawio`](/content/15_Building_Microservices/16_The_Evolutionary_Architect/diagrams/evolutionary-architect.drawio), page 15.*

## Technical debt and exception handling

Technical debt is the gap between how the system is and how it should be, given what you now know: shortcuts taken to ship sooner, designs that no longer fit, outdated dependencies. Some debt is a reasonable trade-off; unmanaged debt slows every change. Make it visible: keep a register of significant debt items, with their cost (how much they slow work or add risk), and decide together with product owners which to pay down. Small, continuous repayment, as part of normal feature work, usually works better than big rewrite projects. Different teams may hold different levels of debt as long as it does not leak across boundaries.

Exception handling, in the architectural sense, means dealing with cases where a team deviates from a principle or standard. Record each exception (an ADR works well), with the reason and an expiry or review date. A few exceptions are healthy; many exceptions to the same rule mean the rule should change. To summarize this topic: architecture is a continuous, social activity that keeps the system changeable; focus on boundaries; link goals, principles and practices; guide with fitness functions; distribute decisions; grow people; enforce a short required standard; govern with exemplars, templates and paved roads; and manage debt and exceptions openly. In interviews, show how you would track and decide on both.

```python
exceptions = [("no shared DB", "reports", "2026-09-30"), ("no shared DB", "legacy-billing", "2026-06-30"),
              ("no shared DB", "audit-export", "2027-03-31"), ("Kafka for events", "iot-ingest", "2027-01-31")]
from collections import Counter
by_rule = Counter(rule for rule, _, _ in exceptions)
today = "2026-12-03"
print("expired:", [svc for _, svc, until in exceptions if until < today])
print("rules to revisit:", [r for r, n in by_rule.items() if n >= 3])
# Output:
# expired: ['reports', 'legacy-billing']
# rules to revisit: ['no shared DB']
```

Make technical debt and exceptions to principles visible, review them regularly, and treat many exceptions to one rule as a sign the rule should change.

![Technical debt and exception handling](/content/15_Building_Microservices/16_The_Evolutionary_Architect/diagrams/evolutionary-architect-16-technical-debt-and-exception-handling.png)

*Source: [`diagrams/evolutionary-architect.drawio`](/content/15_Building_Microservices/16_The_Evolutionary_Architect/diagrams/evolutionary-architect.drawio), page 16.*
