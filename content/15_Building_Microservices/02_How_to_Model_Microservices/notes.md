# How to Model Microservices

How to find service boundaries: information hiding, cohesion and coupling, the four types of coupling, the parts of domain-driven design that matter for microservices, and other drivers for boundaries.

## Key points

- **Good boundary** — most changes stay inside one service.
- **Information hiding** — hide decisions likely to change; expose a small, deliberate contract.
- **Cohesion** — what changes together lives together; measure it from version control.
- **Coupling** — how far a change ripples; high cohesion lowers it.
- **Domain coupling** — legitimate business dependency; keep it small. Temporal coupling can be removed with async messaging.
- **Pass-through coupling** — forwarding data you do not use; call directly, hide, or pass opaquely.
- **Common coupling** — shared mutable data; give it one owner.
- **Content coupling** — reaching into another service's internals; always go through the owner's API.
- **Ubiquitous language** — business words in code and APIs.
- **Aggregates** — unit of consistency with a root guarding invariants; reference others by ID; never split across services.
- **Bounded contexts** — one model per context; hidden internals and a small shared model.
- **Mapping** — one service per context first; contexts nest; split on evidence.
- **Event storming** — events on a timeline with domain experts reveal contexts.
- **Alternatives** — volatility, data, technology and organization; record exceptions.

## Example

Find which services change together in tickets to spot low cohesion:

```python
from collections import Counter
from itertools import combinations

tickets = [["pricing", "cart"], ["pricing", "cart", "checkout"], ["catalog"], ["pricing", "cart"]]
print(Counter(p for t in tickets for p in combinations(sorted(t), 2)).most_common(1))
# Output:
# [(('cart', 'pricing'), 3)]
```

Logic that keeps changing in both `cart` and `pricing` probably belongs in one of them.

## Prerequisites

- [Topic 1](#15_Building_Microservices/01_What_Are_Microservices): independent deployability and owned state.
- Helpful: [service boundaries](#09_System_Design_Interview/12_Microservices_and_System_Decomposition/concepts/service-boundaries) in the system-design course.
