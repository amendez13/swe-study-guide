# User Interfaces

How user interfaces fit a microservice architecture: who owns them, how to split the frontend into independently released parts, and how to aggregate backend data for each channel with gateways, BFFs or GraphQL.

## Key points

- **Many channels** — web, mobile, partners, kiosks; services expose capabilities, aggregation happens at the edge.
- **Ownership** — a dedicated frontend team brings expertise but becomes a bottleneck.
- **Stream-aligned teams** — own screens end to end; share specialists, a design system and tooling.
- **Monolithic frontend** — simple and consistent; contention when many teams share it.
- **Micro frontends** — independent parts composed at build time, server or edge, or in the browser.
- **Page-based** — each team owns whole pages; the simplest split.
- **Widget-based** — teams share a page; shared dependencies, independent failure, performance budgets.
- **Widget communication** — documented browser events, not direct imports.
- **Constraints** — app stores and slow upgrades; long backward compatibility; few round trips.
- **Central aggregating gateway** — one team, all clients, mixed concerns; keep it thin or avoid it.
- **BFF** — one aggregation backend per user experience, owned by its client team; no business rules.
- **GraphQL** — clients select fields; federation spreads schema ownership; control query cost.
- **Hybrid** — choose patterns per channel with a clear owner for each piece.

## Example

A BFF that trims a backend response to what one screen needs:

```python
order = {"id": "o-9", "total_cents": 4200, "status": "paid", "lines": [1, 2, 3], "audit": {"by": "sys"}}
def watch_bff(o):
    return {"id": o["id"], "status": o["status"]}
print(watch_bff(order))
# Output:
# {'id': 'o-9', 'status': 'paid'}
```

The client receives only the fields it displays, shaped for its screen.

## Prerequisites

- [Topic 5](#15_Building_Microservices/05_Implementing_Microservice_Communication/concepts/graphql): GraphQL and API gateways.
- [Topic 1](#15_Building_Microservices/01_What_Are_Microservices/concepts/alignment-of-architecture-and-organization): aligning architecture and teams.
- Helpful: [api gateway](#09_System_Design_Interview/10_Networking_and_Communication/concepts/api-gateway) in the system-design course.
