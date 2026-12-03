# Organizational Structures

## Loosely coupled organizations

Independent deployability is only useful if the people who own a service can also decide and act independently. If a team can technically release its service at any time, but needs sign-off from an architecture board, a shared QA team and a change advisory board, the system is loosely coupled and the organization is not, so delivery stays slow. The research summarized in the book *Accelerate* (Forsgren, Humble and Kim) found that teams that can make large-scale changes to their systems, and deploy on demand, without permission from or coordination with people outside the team, have higher delivery performance.

A loosely coupled organization gives teams clear ownership of a set of services, the authority and skills to change and run them, and few hand-offs to other teams for routine work. It still has shared standards and coordination, but those happen through clear interfaces (APIs, contracts, platforms, published guidelines) rather than through approvals for every change. In interviews, link microservice benefits explicitly to organizational design: architecture alone does not produce independent delivery; the organization must match it.

```python
release_steps = {
    "tightly coupled org": ["team", "architecture board", "QA team", "change advisory board", "ops team"],
    "loosely coupled org": ["team"],
}
for org, steps in release_steps.items():
    print(f"{org}: {len(steps)} groups involved, {len(steps) - 1} hand-offs per release")
# Output:
# tightly coupled org: 5 groups involved, 4 hand-offs per release
# loosely coupled org: 1 groups involved, 0 hand-offs per release
```

Independent services pay off only when the teams that own them can decide, change and deploy without routine approvals from other groups.

![Loosely coupled organizations](/content/15_Building_Microservices/15_Organizational_Structures/diagrams/organizational-structures-1-loosely-coupled-organizations.png)

*Source: [`diagrams/organizational-structures.drawio`](/content/15_Building_Microservices/15_Organizational_Structures/diagrams/organizational-structures.drawio), page 1.*

## Conway's law

Melvin Conway observed in 1968 that organizations which design systems tend to produce designs that copy their own communication structures. If three teams build a compiler, you tend to get a three-pass compiler. The reason is practical: interfaces between components require communication between the people who build them, so component boundaries settle where communication boundaries already are, and components owned by one group become tightly integrated because communication inside a group is cheap.

Understanding Conway's law means treating it as a force, not a rule to obey or break. Ignore it, and the architecture drifts toward the org chart regardless of the diagrams. Use it, and you can design teams so that the architecture you want is the natural result. For microservices, that means aligning each service with one team, keeping the communication a service needs within that team, and making cross-team communication happen through deliberate interfaces. In interviews, explain the mechanism (communication cost shapes interfaces), not just the slogan, and show how it affects the boundaries you propose.

```python
teams = {"frontend": ["ui"], "backend": ["api", "logic"], "dba": ["schema"]}
layers = [component for comps in teams.values() for component in comps]
print("org chart:", list(teams), "-> system layers:", layers)
print("a feature crosses", len(teams), "teams and", len(layers), "components")
# Output:
# org chart: ['frontend', 'backend', 'dba'] -> system layers: ['ui', 'api', 'logic', 'schema']
# a feature crosses 3 teams and 4 components
```

Conway's law says system structure follows the organization's communication structure, so team design is also architecture design.

![Conway's law](/content/15_Building_Microservices/15_Organizational_Structures/diagrams/organizational-structures-2-conway-s-law.png)

*Source: [`diagrams/organizational-structures.drawio`](/content/15_Building_Microservices/15_Organizational_Structures/diagrams/organizational-structures.drawio), page 2.*

## Evidence for Conway's law

There is research behind the idea. A study from Harvard Business School by Alan MacCormack, John Rusnak and Carliss Baldwin compared pairs of similar products built by loosely coupled organizations (open-source projects with distributed contributors) and tightly coupled ones (commercial teams in one company), and found the loosely coupled organizations produced more modular code, a result called the mirroring hypothesis. A 2008 Microsoft Research study of Windows Vista (Nagappan, Murphy and Basili) found that metrics about organizational structure, such as how many engineers and how many organizational units touched a component, predicted its failure-proneness better than traditional code metrics did.

Industry practice points the same way. Amazon's "two-pizza teams" (teams small enough to be fed by two pizzas) own services end to end, with the "you build it, you run it" principle that Werner Vogels described in 2006. Netflix organized small teams around services with a strong culture of ownership. These are not controlled experiments, but they are consistent. In interviews, cite one study and one industry example to support an organizational recommendation.

```text
source                               finding
-----------------------------------  ---------------------------------------------------
MacCormack, Rusnak, Baldwin (HBS)    loosely coupled orgs build more modular products
Nagappan, Murphy, Basili (MSR 2008)  org structure metrics predicted Vista defects best
Amazon (2006 interview, Vogels)      small teams that build and run their own services
```

Studies of open-source versus commercial projects and of Windows Vista, plus practice at companies such as Amazon, support the link between organization and system structure.

![Evidence for Conway's law](/content/15_Building_Microservices/15_Organizational_Structures/diagrams/organizational-structures-3-evidence-for-conway-s-law.png)

*Source: [`diagrams/organizational-structures.drawio`](/content/15_Building_Microservices/15_Organizational_Structures/diagrams/organizational-structures.drawio), page 3.*

## Team size

Small teams work better for owning services. Communication paths grow roughly with the square of team size: n people have n(n-1)/2 possible pairs, so a team of 5 has 10 and a team of 15 has 105. Larger teams spend more time coordinating, split into informal sub-groups, and lose the shared understanding that ownership needs. Common guidance puts effective teams at roughly 5 to 9 people; *Team Topologies* (Skelton and Pais) recommends around that range and stresses keeping a team's cognitive load manageable.

Team size and service ownership interact. A small team can own several services, as long as the total is something they can understand, change and support on call. If a team owns more services than it can keep in its head, quality and response times suffer, and either the services should be merged or the team should hand some over. In interviews, give team size numbers with the communication reasoning, and connect them to how many services a team can own: an example answer is "one team of 6 owning 3 to 5 services".

```python
for size in (5, 9, 15, 30):
    print(f"team of {size:>2}: {size * (size - 1) // 2:>3} communication paths")
# Output:
# team of  5:  10 communication paths
# team of  9:  36 communication paths
# team of 15: 105 communication paths
# team of 30: 435 communication paths
```

Keep teams small, around 5 to 9 people, because communication paths grow with the square of team size, and give each team only as many services as it can understand.

![Team size](/content/15_Building_Microservices/15_Organizational_Structures/diagrams/organizational-structures-4-team-size.png)

*Source: [`diagrams/organizational-structures.drawio`](/content/15_Building_Microservices/15_Organizational_Structures/diagrams/organizational-structures.drawio), page 4.*

## Small teams in a large organization

Large organizations cannot simply be one big team, so they are built from many small ones. The question is how those teams relate. If teams are organized by technical layer, every feature needs several of them; if they are organized around business capabilities, each can deliver most features alone. *Team Topologies* names four team types that help: stream-aligned teams own a flow of business change end to end; platform teams provide internal services that reduce others' load; enabling teams coach and help other teams adopt new skills; complicated-subsystem teams own parts that need deep specialist knowledge, such as a video codec or a pricing engine.

Groups of teams that work in the same business area can be clustered, for example several teams in a "payments" area with a shared lead, so coordination within the area is easy and coordination across areas goes through clear interfaces. Some companies call these tribes, areas or domains. The structure should be revisited as the system and business change. In interviews, describe team types and how they interact, and avoid assuming that a reorganization alone fixes delivery.

```text
team type              owns / does                              example
---------------------  ---------------------------------------  ------------------------
stream-aligned         end-to-end flow of business change       checkout, search
platform               internal products other teams self-serve deployment, observability
enabling               coaching, short-term help                testing, accessibility
complicated-subsystem  deep specialist component                fraud model, codec
```

Large organizations are made of small teams, ideally stream-aligned ones supported by platform, enabling and specialist teams, clustered by business area.

![Small teams in a large organization](/content/15_Building_Microservices/15_Organizational_Structures/diagrams/organizational-structures-5-small-teams-in-a-large-organization.png)

*Source: [`diagrams/organizational-structures.drawio`](/content/15_Building_Microservices/15_Organizational_Structures/diagrams/organizational-structures.drawio), page 5.*

## On autonomy

Autonomy means a team can make decisions about its services, including design, technology within agreed limits, release timing and priorities, without asking permission. Autonomous teams move faster, take ownership of quality and operations, and are usually more motivated. Daniel Pink's work on motivation lists autonomy, mastery and purpose as key drivers, and many engineering organizations design around them.

Autonomy is not total independence. It works inside a frame: the organization's goals, the principles and standards every service must meet (topic 16), security and compliance rules, and the contracts with other teams. Too little autonomy and teams wait on approvals; too much and you get dozens of incompatible stacks, nobody able to move between teams and no shared tooling. Autonomy also requires capability: a team cannot own its deployments if it lacks the skills or access, so platform and enabling teams matter. Trust is built incrementally: give a team more freedom as it shows it can handle it. In interviews, describe autonomy with its boundaries and what support teams need to use it well.

```python
decisions = {"release timing": "team", "library choice": "team", "language": "team within paved road",
             "data retention": "org policy", "auth protocol": "org standard"}
for decision, owner in decisions.items():
    print(f"{decision:<15} -> {owner}")
# Output:
# release timing  -> team
# library choice  -> team
# language        -> team within paved road
# data retention  -> org policy
# auth protocol   -> org standard
```

Give teams autonomy over their services within clear organizational limits, and back it with the skills and platforms they need to use it.

![On autonomy](/content/15_Building_Microservices/15_Organizational_Structures/diagrams/organizational-structures-6-on-autonomy.png)

*Source: [`diagrams/organizational-structures.drawio`](/content/15_Building_Microservices/15_Organizational_Structures/diagrams/organizational-structures.drawio), page 6.*

## Strong ownership

In strong ownership, a service belongs to one team, and that team makes or approves every change to it. Other teams who need a change ask the owner, or submit a change that the owner reviews and merges. The owner is responsible for the service's quality, roadmap and operation, including being on call for it.

Strong ownership gives clarity: one team understands the service deeply, decides its direction and answers for it in production. It works best with the principle "you build it, you run it", so the team feels the consequences of its decisions. How far it goes varies: in some organizations it covers code and deployment only; in fuller forms it covers the whole life cycle, including the service's infrastructure, data, budget and on-call. The risk is that owners become bottlenecks when many other teams need changes, which internal open-source practices help with. Most organizations with many microservices use strong ownership as the default. In interviews, define it, state how far it extends in your design and how other teams request changes.

```python
ownership = {"orders": "team-checkout", "payments": "team-pay", "search": "team-discover"}
change = {"service": "payments", "author": "team-checkout"}
owner = ownership[change["service"]]
print("merge directly" if change["author"] == owner else f"open PR for {owner} to review")
# Output:
# open PR for team-pay to review
```

Strong ownership gives each service one team that decides, reviews every change and runs it in production, which brings clarity at the risk of bottlenecks.

![Strong ownership](/content/15_Building_Microservices/15_Organizational_Structures/diagrams/organizational-structures-7-strong-ownership.png)

*Source: [`diagrams/organizational-structures.drawio`](/content/15_Building_Microservices/15_Organizational_Structures/diagrams/organizational-structures.drawio), page 7.*

## Collective ownership and balancing models

In collective ownership, any team can change any service, usually with lighter-weight review. It removes owner bottlenecks and can work well for small organizations where everyone knows the whole system, or inside one team that owns several services. At larger scale it erodes: nobody feels responsible for any one service's design, standards drift, and services accumulate changes from people who will not support them in production, which pulls the system toward a big ball of mud.

Ownership can differ by level. Inside a team, collective ownership of the team's services is common and healthy: any team member can change any of them. Across the organization, strong ownership by teams is usually better. Balancing the two means: strong team ownership as the default, internal open-source contributions for changes that other teams need, and collective ownership inside teams. Revisit the balance as the organization grows: what works for 20 engineers often breaks at 200. In interviews, say which model you use at the team level and at the organization level, and why.

```text
level               model that usually works   why
------------------  -------------------------  -------------------------------------------
inside one team     collective                 everyone knows the team's few services
across teams        strong (team owns)         clear responsibility, sustained design
others need change  internal open source PRs   owner reviews, contributor does the work
```

Use collective ownership inside a team and strong team ownership across the organization, with contributions by pull request to balance speed and responsibility.

![Collective ownership and balancing models](/content/15_Building_Microservices/15_Organizational_Structures/diagrams/organizational-structures-8-collective-ownership-and-balancing-models.png)

*Source: [`diagrams/organizational-structures.drawio`](/content/15_Building_Microservices/15_Organizational_Structures/diagrams/organizational-structures.drawio), page 8.*

## Enabling teams and communities of practice

When every team owns its services end to end, some knowledge must flow across teams: testing techniques, accessibility, security practices, a new framework. Enabling teams do this by working with a stream-aligned team for a while, coaching them and helping them adopt a capability, then moving on. Their success is measured by the other team becoming self-sufficient, not by the enabling team doing the work forever.

Communities of practice (sometimes called guilds or chapters) are voluntary groups of people from different teams who share an interest or role, such as frontend developers, SREs or data engineers. They meet regularly, share experiences, agree on shared practices, maintain guidelines and spot common problems. They spread knowledge without a reporting line, and they are a good place to decide standards that affect many teams, because the people who will live with the decision help make it. They need time allocated and a lightweight structure, or they fade. In interviews, mention both as ways to keep autonomous teams consistent without central control.

```python
community = {"name": "testing CoP", "members": {"team-pay": 2, "team-search": 1, "team-checkout": 2},
             "outputs": ["contract-testing guide", "flaky-test playbook"]}
print(f"{community['name']}: {sum(community['members'].values())} people from "
      f"{len(community['members'])} teams; produced {community['outputs']}")
# Output:
# testing CoP: 5 people from 3 teams; produced ['contract-testing guide', 'flaky-test playbook']
```

Enabling teams coach other teams until they are self-sufficient, and communities of practice spread knowledge and shared standards across teams without central control.

![Enabling teams and communities of practice](/content/15_Building_Microservices/15_Organizational_Structures/diagrams/organizational-structures-9-enabling-teams-and-communities-of-practice.png)

*Source: [`diagrams/organizational-structures.drawio`](/content/15_Building_Microservices/15_Organizational_Structures/diagrams/organizational-structures.drawio), page 9.*

## The platform team and the paved road

A platform team builds and runs internal products that make it easier for stream-aligned teams to deliver: a deployment pipeline template, a Kubernetes environment, observability tooling, a service template, secrets management. Treat the platform as a product: its customers are internal teams, adoption should be earned by being useful, and it needs a roadmap, documentation and feedback channels. Self-service is the goal: a team should create a new service with pipeline, dashboards and alerts in minutes, without opening tickets.

The paved road (Netflix's term; others say golden path) is the supported, easy way of doing common things: the recommended language runtimes, the standard pipeline, the default observability setup. Teams can step off it when they have a good reason, but then they take on the extra support work themselves. This balances autonomy with consistency without mandates. The risk is a platform team that becomes a gatekeeper, forcing tools on teams or blocking changes; that recreates the central bottleneck. In interviews, describe the platform as a product with self-service and an optional paved road, and measure it by adoption and lead time.

```python
paved_road = {"runtime": {"java21", "python3.13", "node22"}, "ci": "shared-pipeline-v3", "observability": "otel-default"}
service = {"name": "fx-rates", "runtime": "rust1.83", "ci": "shared-pipeline-v3", "observability": "otel-default"}
off_road = [k for k in ("runtime",) if service[k] not in paved_road[k]]
print(f"{service['name']}: off the paved road for {off_road}; team supports that part itself")
# Output:
# fx-rates: off the paved road for ['runtime']; team supports that part itself
```

A platform team provides self-service internal products as a paved road that makes the right way easy, without becoming a gatekeeper.

![The platform team and the paved road](/content/15_Building_Microservices/15_Organizational_Structures/diagrams/organizational-structures-10-the-platform-team-and-the-paved-road.png)

*Source: [`diagrams/organizational-structures.drawio`](/content/15_Building_Microservices/15_Organizational_Structures/diagrams/organizational-structures.drawio), page 10.*

## Shared microservices

Sometimes several teams end up working in one service. Three reasons are common. The service is too hard to split: it holds a core concept, such as a customer or product model, that many teams' features need to change, and nobody has found a clean boundary. Cross-cutting changes: features keep needing changes in the same service, which suggests the boundary is wrong or that the service is doing too much. Delivery bottlenecks: a service owned by one team gets so many requests from others that teams start working in it directly to avoid waiting.

Shared services bring back the problems of a shared monolith on a smaller scale: unclear ownership, merge conflicts, and competing priorities. Before accepting it, try the alternatives: split the service along the lines the teams actually work on; move the frequently changed logic out to the teams that need it; or keep one owner and let others contribute through an internal open-source model. If sharing is unavoidable for a while, make the rules explicit: who reviews, who is on call, how priorities are set. In interviews, diagnose which of the three causes applies before proposing a fix.

```python
commits_by_team = {"catalog": {"team-catalog": 40, "team-pricing": 35, "team-search": 30}}
for svc, by_team in commits_by_team.items():
    top_share = max(by_team.values()) / sum(by_team.values())
    print(svc, f"top team share {top_share:.0%}", "-> shared service, diagnose why" if top_share < 0.6 else "-> clear owner")
# Output:
# catalog top team share 38% -> shared service, diagnose why
```

Services shared by several teams usually signal a hard-to-split concept, a wrong boundary or an overloaded owner, and each cause needs a different fix.

![Shared microservices](/content/15_Building_Microservices/15_Organizational_Structures/diagrams/organizational-structures-11-shared-microservices.png)

*Source: [`diagrams/organizational-structures.drawio`](/content/15_Building_Microservices/15_Organizational_Structures/diagrams/organizational-structures.drawio), page 11.*

## Internal open source

Internal open source applies open-source practices inside a company: any engineer can propose a change to any service by pull request, while a small set of core committers, usually the owning team, review, guide and merge changes. Contributors do the work they need; owners keep the design coherent. It turns an owner bottleneck into a review task.

Core committers have real responsibilities: clear contribution guidelines, prompt reviews, explaining decisions, and keeping quality and consistency. Maturity matters: a service that is new and changing quickly is a poor candidate for outside contributions, because its design is not settled and contributors will step on each other; a stable, well-understood service accepts contributions easily. Tooling helps: good README and CONTRIBUTING files, automated tests and linting in the pipeline so reviewers focus on design, `CODEOWNERS` to route reviews, and dev environments that let outsiders run the service locally. Some companies use the term "inner source" and the InnerSource Commons community for these practices. In interviews, propose internal open source to relieve owner bottlenecks without giving up strong ownership.

```text
CONTRIBUTING.md (illustrative)
- open an issue first for anything larger than a bug fix
- run `make test lint` locally; CI must be green
- core committers (@org/team-pay) review within 1 working day
- breaking API changes need an ADR and consumer sign-off
```

Internal open source lets any team contribute changes by pull request while the owning team's core committers review and keep the service coherent.

![Internal open source](/content/15_Building_Microservices/15_Organizational_Structures/diagrams/organizational-structures-12-internal-open-source.png)

*Source: [`diagrams/organizational-structures.drawio`](/content/15_Building_Microservices/15_Organizational_Structures/diagrams/organizational-structures.drawio), page 12.*

## Pluggable, modular microservices

Some services must support many variations: different rules per country, per brand or per customer type. If one team owns the service, every new variant becomes a request in its backlog; if many teams change it, it becomes shared. Several designs help. Changing ownership: hand the service, or a part of it, to the team that drives most of its change. Running multiple variations: deploy separate instances of a service per variant (for example a tax service per region) from a common codebase or template, each owned by the team that needs it.

External contribution through libraries or plug-ins: the owning team defines an extension point, such as a plug-in interface, a rules engine or a configuration format, and other teams provide modules that plug in without editing the core. Payment providers, country-specific tax rules or document templates are classic examples. This lets the owner keep control of the core while others move independently, at the cost of designing and versioning the extension interface carefully. In interviews, propose extension points when a service must vary a lot by market or customer.

```python
class TaxRules:                                   # extension point owned by the core team
    registry = {}
    @classmethod
    def plugin(cls, country):
        def register(fn): cls.registry[country] = fn; return fn
        return register

@TaxRules.plugin("DE")                            # contributed by the DACH team
def de(net_cents): return net_cents * 19 // 100

@TaxRules.plugin("FR")                            # contributed by the France team
def fr(net_cents): return net_cents * 20 // 100

print({c: rule(10_000) for c, rule in TaxRules.registry.items()})
# Output:
# {'DE': 1900, 'FR': 2000}
```

Services with many variations can change owner, run per-variant instances, or expose plug-in points so other teams contribute modules without editing the core.

![Pluggable, modular microservices](/content/15_Building_Microservices/15_Organizational_Structures/diagrams/organizational-structures-13-pluggable-modular-microservices.png)

*Source: [`diagrams/organizational-structures.drawio`](/content/15_Building_Microservices/15_Organizational_Structures/diagrams/organizational-structures.drawio), page 13.*

## Change reviews

Code review catches defects, spreads knowledge and keeps services consistent, but it can also slow delivery badly. Reviews can be synchronous, with reviewer and author together (pair review or pair programming), or asynchronous, through pull requests. Asynchronous review fits distributed teams but adds waiting: a change can sit for a day before anyone looks, then bounce back and forth. Long waits encourage larger pull requests, which are harder to review, which causes longer waits.

Do code reviews promptly: treat a waiting review as more urgent than starting new work, keep changes small, and set expectations such as a first response within a few hours. Google's published study of its code review process found that most changes are small and reviewed within hours, which supports this. Pair programming and ensemble (mob) programming, where a whole team works on one change at one screen, review the code as it is written, so no separate review is needed. They feel slower but often reduce total lead time and spread knowledge quickly. In interviews, describe how your team keeps review latency low and when you would pair or work as an ensemble instead.

```python
prs = [("small", 2.0, 0.5), ("small", 1.5, 0.3), ("large", 26.0, 6.0), ("small", 3.0, 0.4)]   # (size, wait h, review h)
for size in ("small", "large"):
    waits = [w for s, w, _ in prs if s == size]
    print(f"{size} PRs: average wait {sum(waits) / len(waits):.1f} h")
# Output:
# small PRs: average wait 2.2 h
# large PRs: average wait 26.0 h
```

Keep change reviews small and prompt, and use pair or ensemble programming to review as you go, because review waiting time can dominate lead time.

![Change reviews](/content/15_Building_Microservices/15_Organizational_Structures/diagrams/organizational-structures-14-change-reviews.png)

*Source: [`diagrams/organizational-structures.drawio`](/content/15_Building_Microservices/15_Organizational_Structures/diagrams/organizational-structures.drawio), page 14.*

## The orphaned service

An orphaned service is one that nobody owns any more: the team that built it was reorganized, people left, and the service keeps running, quietly, until something breaks. Then nobody knows how it works, how to deploy it, or whom to page. Orphans are common in organizations with many services, especially stable ones that rarely need changes.

Prevent orphans by making ownership part of the system: every service has an owning team recorded in a catalog (Backstage or similar), checked automatically, so a service without a valid owner, or owned by a team that no longer exists, is flagged. When teams change, reassigning their services is part of the reorganization plan. Keep orphans healthy by giving them the same automation as other services (pipelines, dependency updates, dashboards), so they can be patched and deployed by someone new. For services nobody wants, decide explicitly: assign them, merge them into a related service, or retire them. In interviews, mention ownership metadata and periodic audits as part of a microservice platform.

```python
catalog = {"orders": "team-checkout", "fx-rates": "team-treasury", "legacy-pdf": "team-docs"}
existing_teams = {"team-checkout", "team-treasury"}
orphans = [svc for svc, team in catalog.items() if team not in existing_teams]
print("orphaned services:", orphans)
# Output:
# orphaned services: ['legacy-pdf']
```

An orphaned service has no owning team, so record ownership in a catalog, audit it automatically and reassign, merge or retire services when teams change.

![The orphaned service](/content/15_Building_Microservices/15_Organizational_Structures/diagrams/organizational-structures-15-the-orphaned-service.png)

*Source: [`diagrams/organizational-structures.drawio`](/content/15_Building_Microservices/15_Organizational_Structures/diagrams/organizational-structures.drawio), page 15.*

## Learning from published case studies

The chapter this topic follows includes a case study of realestate.com.au, an Australian property-listings company, and how its organization and architecture evolved together. This course does not retell it. The general lesson from such stories, which you can check against any company's public engineering writing, is that architecture and organization co-evolve: as the business adds lines of business, teams are created around them, and the system is reshaped so each team can own its part.

When you read an organizational case study, look for a few things. How are teams aligned: by business line, customer type, technical layer? How much can a team do without others: deploy, change its data, change its interfaces? What do shared groups provide, and do they act as platforms or as gatekeepers? How did the structure change over time, and what triggered the change? What did they get wrong first? Use the answers as patterns, not templates, because company size, regulation and culture differ. In interviews, avoid citing case studies as proof; use them to illustrate a mechanism, then explain whether it fits the situation in front of you.

```text
question to ask of a case study          what a good answer looks like
---------------------------------------  -----------------------------------------
how are teams aligned?                   by business line or customer journey
can a team ship alone?                   yes, routine changes need no other team
what do central groups provide?          self-service platforms, not approvals
what changed over time, and why?         structure adapted as the business grew
```

Organizational case studies show architecture and teams evolving together, and are useful as patterns to test against your own context, not as templates.

![Learning from published case studies](/content/15_Building_Microservices/15_Organizational_Structures/diagrams/organizational-structures-16-learning-from-published-case-studies.png)

*Source: [`diagrams/organizational-structures.drawio`](/content/15_Building_Microservices/15_Organizational_Structures/diagrams/organizational-structures.drawio), page 16.*

## Geographical distribution

Communication cost rises sharply with distance and time zones. A team spread across Berlin and San Francisco has only an hour or two of overlap per day; questions wait overnight, decisions take days, and informal conversations disappear. By Conway's law, that higher communication cost will show up in the system: components owned across locations tend to have rougher interfaces and more misunderstandings.

So align ownership with location where you can: give each location whole services or business areas, so most communication a service needs happens within one time zone, and cross-location communication goes through deliberate interfaces such as APIs, contracts and written decisions. Avoid splitting one service's ownership across distant sites. Fully remote teams can work very well, but they need explicit practices: written design documents, recorded decisions (ADRs), asynchronous-friendly reviews and planned overlap hours. In interviews, when a scenario mentions multiple offices, use location as one of the drivers for boundaries.

```python
def overlap_hours(start_a, end_a, start_b, end_b):            # working hours in UTC
    return max(0, min(end_a, end_b) - max(start_a, start_b))

print("Berlin (8-16 UTC) / San Francisco (17-1 UTC):", overlap_hours(8, 16, 17, 25), "h")
print("Berlin / Bangalore (3.5-11.5 UTC):", overlap_hours(8, 16, 3.5, 11.5), "h")
# Output:
# Berlin (8-16 UTC) / San Francisco (17-1 UTC): 0 h
# Berlin / Bangalore (3.5-11.5 UTC): 3.5 h
```

Distance and time zones raise communication cost, so give each location whole services and connect locations through deliberate interfaces and written decisions.

![Geographical distribution](/content/15_Building_Microservices/15_Organizational_Structures/diagrams/organizational-structures-17-geographical-distribution.png)

*Source: [`diagrams/organizational-structures.drawio`](/content/15_Building_Microservices/15_Organizational_Structures/diagrams/organizational-structures.drawio), page 17.*

## Conway's law in reverse and the people

If organization shapes architecture, you can also change the organization to get the architecture you want: the "inverse Conway maneuver", a term popularized by Thoughtworks around 2015. To move from a layered system to domain services, create teams around the domains first, and the system tends to follow. The reverse also holds weakly: an architecture with clear service boundaries makes it easier to form teams around them. Reorganizations are disruptive, though, so make them for a clear goal and expect a transition period.

People are at the center of all this. Moving to microservices changes how people work: more responsibility for production, broader skills, more autonomy, and sometimes less specialization. Some people will welcome it and some will find it stressful; involve them, explain why, provide training and time to learn, and do not force the change faster than people can absorb it. To summarize this topic: architecture and organization must match; use Conway's law deliberately; keep teams small and autonomous with strong ownership; support them with platforms, enabling teams and communities; manage shared services, contributions and reviews; prevent orphans; respect geography; and bring people along. In interviews, mention people as a first-class part of any migration plan.

```text
want this architecture         form these teams first
-----------------------------  --------------------------------------------
services per business domain   stream-aligned team per domain
shared self-service platform   platform team treating it as a product
specialist pricing engine      complicated-subsystem team for pricing
```

You can change team structure to steer the architecture, but any such change succeeds only if the people involved are supported, trained and brought along.

![Conway's law in reverse and the people](/content/15_Building_Microservices/15_Organizational_Structures/diagrams/organizational-structures-18-conway-s-law-in-reverse-and-the-people.png)

*Source: [`diagrams/organizational-structures.drawio`](/content/15_Building_Microservices/15_Organizational_Structures/diagrams/organizational-structures.drawio), page 18.*
