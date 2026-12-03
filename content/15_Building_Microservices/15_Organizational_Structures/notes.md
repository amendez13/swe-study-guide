# Organizational Structures

How team design and architecture shape each other: Conway's law and its evidence, team size and autonomy, ownership models, platforms and enabling teams, shared services and contributions, reviews, orphans, geography and people.

## Key points

- **Loosely coupled organizations** — teams can change and deploy without routine outside approval.
- **Conway's law** — systems copy communication structures; use it deliberately.
- **Evidence** — mirroring hypothesis study, Windows Vista study, Amazon and Netflix practice.
- **Team size** — about 5 to 9 people; communication paths grow with the square of size.
- **Large organizations** — stream-aligned, platform, enabling and complicated-subsystem teams.
- **Autonomy** — within organizational limits, backed by skills and platforms.
- **Strong ownership** — one team decides, reviews and runs a service; the default across teams.
- **Collective ownership** — fine inside a team; erodes across an organization.
- **Enabling teams and communities** — coaching and shared practices without central control.
- **Platform and paved road** — self-service internal products; the easy way, not a mandate.
- **Shared services** — hard-to-split concept, wrong boundary or overloaded owner.
- **Internal open source** — contributions by pull request, core committers review.
- **Pluggable services** — change owner, per-variant instances, plug-in points.
- **Reviews** — small and prompt; pair or ensemble programming.
- **Orphans** — ownership in a catalog, audits, reassign or retire.
- **Geography** — whole services per location; written interfaces.
- **Inverse Conway and people** — shape teams to shape systems; support people through change.

## Example

Flag services owned by teams that no longer exist:

```python
catalog = {"orders": "checkout", "rates": "treasury", "pdf": "docs"}
teams = {"checkout", "treasury"}
print([s for s, t in catalog.items() if t not in teams])
# Output:
# ['pdf']
```

Running this after every reorganization catches orphaned services early.

## Prerequisites

- [Topic 1](#15_Building_Microservices/01_What_Are_Microservices/concepts/alignment-of-architecture-and-organization): architecture and organization alignment.
- [Topic 14](#15_Building_Microservices/14_User_Interfaces/concepts/toward-stream-aligned-teams): stream-aligned teams for user interfaces.
