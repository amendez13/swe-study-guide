# Organizational Structures — Drills

Answer each drill before reading its answer.

## Predict the architecture

A company forms three teams for a new product: a React team, a Java API team and a database team. Using Conway's law, predict the system's structure and the cost of a typical feature. What team structure would you propose instead?

**Answer**

You will likely get a three-layer system (UI, API, database) whose boundaries follow the teams, and every feature will need changes and coordination across all three. Propose stream-aligned teams around business capabilities (for example onboarding, billing, reporting), each owning its UI, services and data, with a platform team for shared infrastructure and a design system for consistency. See [Conway's law](#15_Building_Microservices/15_Organizational_Structures/concepts/conway-s-law) and [small teams in a large organization](#15_Building_Microservices/15_Organizational_Structures/concepts/small-teams-in-a-large-organization).

## Split the big team

A team of 16 owns 11 services and is on call for all of them. Lead time is growing and on-call is exhausting. What do you change?

```python
print(16 * 15 // 2, "communication paths;", round(11 / 16 * 6, 1), "services per 6 people")
# Output:
# 120 communication paths; 4.1 services per 6 people
```

**Answer**

Split into two teams of about 8 (or three smaller teams) along service boundaries that match business areas, so each team owns a coherent subset of about 5 services and has its own on-call rotation. Check whether some of the 11 services should be merged, since a team owning many tiny services carries extra operational load. See [team size](#15_Building_Microservices/15_Organizational_Structures/concepts/team-size).

## Strong or collective?

A 25-team organization lets anyone push to any service repository with one approval from anyone. Services are drifting in style, and incidents often involve changes made by people outside the owning team. What model would you move to?

**Answer**

Strong team ownership across the organization: each service has an owning team recorded in a catalog, `CODEOWNERS` requires that team's review, and the owner is on call. Keep collective ownership inside each team. Let other teams contribute through internal open-source pull requests that owners review promptly, so ownership does not become a bottleneck. See [strong ownership](#15_Building_Microservices/15_Organizational_Structures/concepts/strong-ownership) and [collective ownership and balancing models](#15_Building_Microservices/15_Organizational_Structures/concepts/collective-ownership-and-balancing-models).

## Platform or gatekeeper?

The platform team requires a ticket and a two-week wait to create a new service, and rejects any language not on its list. Teams have started deploying services on their own cloud accounts to avoid it. What went wrong, and how should the platform work?

**Answer**

The platform acts as a gatekeeper rather than a product, so teams route around it, which loses consistency and security. Make creating a service self-service (a template that sets up repo, pipeline, dashboards and alerts in minutes), treat the supported stack as a paved road that is easy rather than mandatory, let teams go off the road while owning the extra support, and measure the platform by adoption and lead time. See [the platform team and the paved road](#15_Building_Microservices/15_Organizational_Structures/concepts/the-platform-team-and-the-paved-road).

## Relieve the owner bottleneck

Twelve teams need changes in the `notifications` service, owned by a team of four that has a three-month backlog. What options do you have?

**Answer**

Internal open source: other teams submit pull requests, and the owners review them promptly against contribution guidelines with good automated tests. Make it pluggable: define extension points (templates, channel adapters) so teams add their own modules without changing the core. If most changes come from one area, consider moving ownership to that team. Each keeps one team responsible for the core. See [internal open source](#15_Building_Microservices/15_Organizational_Structures/concepts/internal-open-source) and [pluggable, modular microservices](#15_Building_Microservices/15_Organizational_Structures/concepts/pluggable-modular-microservices).

## Fix review latency

Pull requests in a team wait a median of 22 hours for a first review, and the average change is 900 lines. Lead time is mostly waiting. Suggest three changes.

**Answer**

Make reviews a priority over starting new work and agree a target for first response (for example within 4 working hours); keep changes small (under about 200 lines) by splitting work and using feature toggles; and pair or work as an ensemble on complex changes so review happens as code is written. Track review wait time as a team metric. See [change reviews](#15_Building_Microservices/15_Organizational_Structures/concepts/change-reviews).

## Find the orphans

After a reorganization, which checks would you run to find orphaned services, and what do you do with each one?

**Answer**

Compare the service catalog's owners against the current list of teams; flag services with no owner, a disbanded owner, no deploys or dependency updates in months, or no on-call rotation. For each, assign it to the team closest to its domain, merge it into a related service, or retire it if nothing depends on it (check traffic first). Give it standard automation so a new owner can patch and deploy it. See [the orphaned service](#15_Building_Microservices/15_Organizational_Structures/concepts/the-orphaned-service).

## Draw boundaries across offices

A product will be built by teams in Lisbon and in Singapore (7 hours apart in winter, almost no overlap). How do you divide the work?

**Answer**

Give each location whole business areas and their services (for example Lisbon owns checkout and payments, Singapore owns catalog and search), so most communication a service needs stays within one time zone. Connect the areas through explicit contracts, written design documents and ADRs, and never split one service's ownership across the two sites. Plan any necessary meetings in the small overlap or rotate the inconvenience. See [geographical distribution](#15_Building_Microservices/15_Organizational_Structures/concepts/geographical-distribution) and [Conway's law in reverse and the people](#15_Building_Microservices/15_Organizational_Structures/concepts/conway-s-law-in-reverse-and-the-people).
