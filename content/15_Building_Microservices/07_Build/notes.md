# Build

How code becomes deployable artifacts: continuous integration, branching, pipelines, continuous delivery and deployment, artifacts, and how repositories and builds map to services.

## Key points

- **Continuous integration** — merge to mainline at least daily, automated tests, fix a broken build first.
- **Branching** — short-lived branches and feature toggles; long branches defer integration risk.
- **Pipelines** — fast stages first; every stage adds confidence; one pipeline per service.
- **Continuous delivery** — every passing change is releasable on demand.
- **Continuous deployment** — every passing change is released automatically.
- **Tooling and environments** — pipelines as code; each environment has a purpose; configuration differs, code does not.
- **Artifacts** — build once, tag by commit and digest, keep configuration outside, sign and record an SBOM.
- **Giant build** — slows feedback and causes lockstep releases; move to selective builds.
- **Multirepo** — clear builds and ownership; friction for cross-service changes.
- **Monorepo** — easy cross-service changes; atomic commit is not atomic deploy; CODEOWNERS for ownership.
- **Monorepo tooling** — Bazel, Pants, Nx, Turborepo; many organizations choose a repository per team.

## Example

Build once and promote the same image digest:

```python
import hashlib

digest = "sha256:" + hashlib.sha256(b"orders@3f9c2e1").hexdigest()[:12]
deployed = {env: digest for env in ("staging", "production")}
print(len(set(deployed.values())) == 1, digest)
# Output:
# True sha256:663f99018d9f
```

Every environment runs the identical artifact that passed the tests.

## Prerequisites

- [Topic 1](#15_Building_Microservices/01_What_Are_Microservices/concepts/independent-deployability): independent deployability.
- Helpful: [continuous integration](#09_System_Design_Interview/25_Observability/concepts/continuous-integration) and [repeatable deploys](#09_System_Design_Interview/25_Observability/concepts/repeatable-deploys) in the system-design course.
