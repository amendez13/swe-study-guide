# The Evolutionary Architect

What an architect does in a microservice organization: keep the system changeable, focus on boundaries, link goals to principles and practices, guide evolution with fitness functions, share decisions with teams, set a short required standard, govern through paved roads, and manage debt and exceptions.

## Key points

- **The role** — continuous work with teams, not up-front plans.
- **Architecture** — decisions that are expensive to reverse, and shared understanding of them.
- **Making change possible** — cheap likely changes, reversible decisions; one-way versus two-way doors.
- **Evolutionary vision** — set goals, principles, standards and platforms; teams decide inside services.
- **Boundaries** — where attention pays off: between services, teams and the outside world.
- **Social construct and habitability** — architecture lives in people's understanding; keep code livable.
- **Goals, principles, practices** — short principles, concrete practices, each traced to a goal.
- **Real-world example** — GOV.UK Service Standard, shared components, peer assessment.
- **Guiding evolution** — fitness functions and ADRs.
- **Stream-aligned organizations** — advice process, forums, technology radar.
- **Building a team** — grow others' design skills; most decisions led by teams.
- **Required standard** — monitoring, interfaces and architectural safety for every service.
- **Governance** — exemplars, thin templates, paved roads that earn adoption.
- **Debt and exceptions** — visible registers; many exceptions mean the rule should change.

## Example

An architecture decision record in its minimal form:

```python
adr = {"id": "ADR-014", "title": "Use Avro with a schema registry for domain events",
       "status": "accepted", "context": "5 teams consume order events; JSON changes broke consumers twice",
       "decision": "Avro + BACKWARD compatibility in the registry", "consequences": "codegen step in pipelines"}
print(f"{adr['id']} [{adr['status']}] {adr['title']}")
# Output:
# ADR-014 [accepted] Use Avro with a schema registry for domain events
```

A short record of context, decision and consequences explains the choice to future teams.

## Prerequisites

- [Topic 15](#15_Building_Microservices/15_Organizational_Structures): team structures and the paved road.
- [Topic 12](#15_Building_Microservices/12_Resiliency): the stability patterns behind architectural safety.
- [Topic 10](#15_Building_Microservices/10_From_Monitoring_to_Observability/concepts/chaos-engineering-and-standardization): telemetry standards.
