# Build

## Continuous integration

Continuous integration (CI) means everyone integrates their changes into the shared mainline frequently, at least daily, and every integration is verified by an automated build and test run. The goal is fast feedback: a conflict or a regression is found within minutes of being introduced, while the change is still small and fresh in the author's mind. A CI server (GitHub Actions, GitLab CI, Jenkins, Buildkite, CircleCI) runs the checks, but owning a CI server is not the same as doing CI.

Three practical questions tell you whether a team really does CI. Does each developer merge to mainline at least once a day? Is there a test suite that gives confidence the change works? When the mainline build breaks, is fixing it the team's top priority, ahead of new work? If changes sit on branches for two weeks, the CI server only checks code nobody has integrated yet. For microservices, CI is per service: each service has its own fast build, so a change to one does not wait for the tests of thirty others. In interviews, describe CI as a practice with measurable habits, not as a tool.

```python
from datetime import date

merges = {"ana": [date(2026, 12, d) for d in (1, 2, 3)], "ben": [date(2026, 11, 18)]}
today = date(2026, 12, 3)
for dev, days in merges.items():
    gap = (today - max(days)).days
    print(f"{dev}: last merge {gap} days ago -> {'integrating' if gap <= 1 else 'not doing CI'}")
# Output:
# ana: last merge 0 days ago -> integrating
# ben: last merge 15 days ago -> not doing CI
```

Continuous integration is the habit of merging small changes to mainline at least daily, verified automatically, with a broken build fixed first.

![Continuous integration](/content/15_Building_Microservices/07_Build/diagrams/build-1-continuous-integration.png)

*Source: [`diagrams/build.drawio`](/content/15_Building_Microservices/07_Build/diagrams/build.drawio), page 1.*

## Branching models

How a team uses branches decides whether CI is possible. Trunk-based development keeps everyone close to the mainline: changes are committed directly or through short-lived branches that live for hours or a day or two, and incomplete features are hidden behind feature toggles rather than kept on branches. Research published in the DORA State of DevOps reports links trunk-based development with higher delivery performance.

Long-lived branches, such as feature branches that last weeks or the release and develop branches of GitFlow, delay integration. The longer a branch lives, the larger and riskier the eventual merge, and the less the CI build on mainline tells you about what will ship. Be careful about branches in general: they feel safe because they isolate work, but that isolation is exactly what hides integration problems. Pull requests are compatible with trunk-based development if they are small and reviewed quickly. In interviews, recommend short-lived branches plus feature toggles, and explain the link between branch age and merge risk. GitFlow still has a place for software released in versions to customers, such as libraries or installed products.

```python
branches = {"fix-tax-rounding": 0.5, "new-checkout": 19.0, "bump-deps": 1.0}   # age in days
for name, age in branches.items():
    status = "ok" if age <= 2 else "risky: integrate or hide behind a toggle"
    print(f"{name:<18}{age:>5.1f} d  {status}")
# Output:
# fix-tax-rounding    0.5 d  ok
# new-checkout       19.0 d  risky: integrate or hide behind a toggle
# bump-deps           1.0 d  ok
```

Keep branches short-lived and integrate through the trunk, hiding unfinished work behind toggles, because long branches defer integration risk.

![Branching models](/content/15_Building_Microservices/07_Build/diagrams/build-2-branching-models.png)

*Source: [`diagrams/build.drawio`](/content/15_Building_Microservices/07_Build/diagrams/build.drawio), page 2.*

## Build pipelines and continuous delivery

A build pipeline breaks the path from commit to production into stages. Early stages are fast and run on every commit: compile, unit tests, linting, a security scan. Later stages are slower and more thorough: service tests against real dependencies, performance tests, deployment to a staging environment. Each stage gives more confidence, and a failure stops the change from progressing. Fast stages first means most problems are caught in minutes.

Continuous delivery (CD) is the practice of keeping every change in a releasable state: each commit that passes the pipeline could go to production, and the decision to release is a business choice, not a technical project. That requires the pipeline to model every step a change goes through, including manual approvals where they exist, so you can see where any build is. For microservices, each service gets its own pipeline, owned by its team. In interviews, describe a pipeline with stages and their purpose, and explain that CD is about being able to release at any time, not necessarily releasing every commit.

```python
stages = [("compile + unit", 3, True), ("lint + scan", 1, True), ("service tests", 8, True),
          ("deploy staging", 4, False), ("perf tests", 20, True)]
elapsed = 0
for name, minutes, passed in stages:
    elapsed += minutes
    print(f"{elapsed:>3} min  {name:<15}{'pass' if passed else 'FAIL: stop pipeline'}")
    if not passed:
        break
# Output:
#   3 min  compile + unit pass
#   4 min  lint + scan    pass
#  12 min  service tests  pass
#  16 min  deploy staging FAIL: stop pipeline
```

A build pipeline runs fast checks first and slower ones later, and continuous delivery keeps every passing change ready to release.

![Build pipelines and continuous delivery](/content/15_Building_Microservices/07_Build/diagrams/build-3-build-pipelines-and-continuous-delivery.png)

*Source: [`diagrams/build.drawio`](/content/15_Building_Microservices/07_Build/diagrams/build.drawio), page 3.*

## Continuous delivery versus continuous deployment

The two terms are often confused. Continuous delivery means every change that passes the pipeline is releasable, but a human may decide when to release it. Continuous deployment means every change that passes the pipeline is released to production automatically, with no manual gate. Continuous deployment needs strong automated tests, good monitoring and quick rollback, because nobody looks at a change before customers see it.

Which to choose depends on risk and confidence. Many teams practice continuous deployment for most services and keep a manual approval for a few high-risk ones, such as payment processing, or for regulated changes that need sign-off. Either way, the pipeline is the same up to the last step. Deploying often in small batches reduces risk per deployment, and techniques such as canary releases and feature toggles (topic 8) separate deployment from release. In interviews, define both terms precisely and explain what you would need in place (tests, observability, rollback) before removing the manual gate.

```python
def release(change, tests_pass, mode, approved=False):
    if not tests_pass:
        return f"{change}: blocked"
    if mode == "continuous deployment" or approved:
        return f"{change}: in production"
    return f"{change}: releasable, waiting for approval"

print(release("c1", True, "continuous delivery"))
print(release("c1", True, "continuous delivery", approved=True))
print(release("c2", True, "continuous deployment"))
# Output:
# c1: releasable, waiting for approval
# c1: in production
# c2: in production
```

Continuous delivery keeps every passing change releasable on demand, while continuous deployment releases every passing change automatically.

![Continuous delivery versus continuous deployment](/content/15_Building_Microservices/07_Build/diagrams/build-4-continuous-delivery-versus-continuous-deployment.png)

*Source: [`diagrams/build.drawio`](/content/15_Building_Microservices/07_Build/diagrams/build.drawio), page 4.*

## Pipeline tooling, trade-offs and environments

Pipeline tools range from hosted CI services (GitHub Actions, GitLab CI, CircleCI, Buildkite) to self-hosted Jenkins and Tekton, plus CD-specific tools such as Argo CD, Flux and Spinnaker. Good tools let teams define pipelines as code in their repository, model every stage including manual ones, and show where each build is. Pipelines defined in code are reviewed, versioned and reused through templates or shared workflows.

Each environment a change passes through (development, test, staging, production) is a trade-off. Environments closer to production give more confidence but are slower and more expensive to create; a full copy of production for every service is often impractical. Feedback from early, cheap environments is fast but less realistic. Decide which risks each environment reduces and drop the ones that add delay without catching problems. Configuration must differ between environments (endpoints, credentials, sizes), but the deployed code must not. In interviews, explain what each environment is for, and mention ephemeral preview environments per pull request as a modern option.

```yaml
# Illustrative GitHub Actions workflow for one service
name: orders
on:
  push:
    paths: ["services/orders/**"]
jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - run: make -C services/orders test
      - run: make -C services/orders image TAG=${{ github.sha }}
```

Define pipelines as code, give each environment a clear purpose, and balance realism against speed and cost.

![Pipeline tooling, trade-offs and environments](/content/15_Building_Microservices/07_Build/diagrams/build-5-pipeline-tooling-trade-offs-and-environments.png)

*Source: [`diagrams/build.drawio`](/content/15_Building_Microservices/07_Build/diagrams/build.drawio), page 5.*

## Artifact creation

An artifact is the deployable output of a build: a container image, a JAR, a zip for AWS Lambda, an OS package. Build it once, early in the pipeline, and deploy that exact artifact to every environment. Rebuilding for each environment risks shipping something different from what you tested, because dependencies, base images or compiler versions may change between builds.

Some practical rules follow. Tag artifacts with the commit SHA (and optionally a semantic version), and refer to container images by digest (`sha256:...`) in production, since tags can be moved. Keep environment-specific configuration out of the artifact; inject it at deploy time through environment variables, mounted config or a configuration service. Store artifacts in a registry (Amazon ECR, Google Artifact Registry, GitHub Container Registry, Artifactory). Generate a software bill of materials (SBOM) and sign images (for example with Sigstore cosign) so you can trace what is running and verify where it came from. In interviews, say "build once, promote the same artifact", and explain why rebuilding per environment undermines testing.

```python
import hashlib

def build(source, base_image):
    return "sha256:" + hashlib.sha256((source + base_image).encode()).hexdigest()[:12]

tested = build("orders@3f9c2e1", "python:3.13-slim@2026-12-01")
rebuilt = build("orders@3f9c2e1", "python:3.13-slim@2026-12-03")   # base image moved
print("staging:", tested)
print("prod (promoted):", tested, "| prod (rebuilt):", rebuilt, "| same?", tested == rebuilt)
# Output:
# staging: sha256:ef9af1d543dd
# prod (promoted): sha256:ef9af1d543dd | prod (rebuilt): sha256:2a34aa186f75 | same? False
```

Build each artifact once, tag it by commit and digest, keep configuration outside it, and promote the same artifact through every environment.

![Artifact creation](/content/15_Building_Microservices/07_Build/diagrams/build-6-artifact-creation.png)

*Source: [`diagrams/build.drawio`](/content/15_Building_Microservices/07_Build/diagrams/build.drawio), page 6.*

## One giant repo, one giant build

The simplest mapping of code to builds is one repository and one build for everything, producing all services at once. It is easy to set up and is often where teams start when they split a monolith. Every commit triggers a build of every service, and every service is deployed from that build.

It works against microservices. A one-line change to one service waits for the tests of all services and produces new versions of all of them, so teams are tempted to deploy everything together, and independent deployability erodes. Build times grow with the number of services, so feedback slows. One flaky test in any service blocks everyone. And it is hard to tell which services actually changed in a given build. If you are here, the next step is to make builds selective: build and deploy only what changed, which leads to either a well-tooled monorepo or one repository per service. In interviews, recognize this pattern as a transitional state, not a target.

```python
services = ["orders", "billing", "search", "catalog", "accounts"]
build_minutes = {"orders": 6, "billing": 9, "search": 12, "catalog": 5, "accounts": 4}
changed = {"billing"}
print("giant build:", sum(build_minutes.values()), "min, redeploys", len(services), "services")
print("selective build:", sum(build_minutes[s] for s in changed), "min, redeploys", len(changed), "service")
# Output:
# giant build: 36 min, redeploys 5 services
# selective build: 9 min, redeploys 1 service
```

A single build for all services slows feedback and encourages lockstep releases, so treat it as a stepping stone toward selective builds.

![One giant repo, one giant build](/content/15_Building_Microservices/07_Build/diagrams/build-7-one-giant-repo-one-giant-build.png)

*Source: [`diagrams/build.drawio`](/content/15_Building_Microservices/07_Build/diagrams/build.drawio), page 7.*

## One repository per service (multirepo)

In the multirepo pattern, each service has its own repository and its own build. The mapping is clear: a commit to the `billing` repository builds and deploys `billing` and nothing else. Ownership is clear too, because repository permissions match team ownership, and each team can choose its own tools within the organization's standards.

The costs appear when work crosses services. Reusing code means publishing libraries to a package registry and upgrading them in each repository, which is slow but makes coupling explicit. A change that spans three services needs three pull requests, merged and deployed in the right order. If such changes are frequent, that is a sign the boundaries are wrong, but some cross-cutting work, such as a security patch to a shared base image, is unavoidable; tools like Renovate or Dependabot automate the many small upgrade pull requests. Multirepo suits organizations with many independent teams, especially when teams own clearly separated services. In interviews, mention that the friction for cross-service changes is partly a feature: it discourages coupling.

```python
repos = {"billing": "team-pay", "invoices": "team-pay", "search": "team-discover"}
change = ["billing", "invoices", "search"]                   # a cross-cutting change
prs = [f"PR in {r} (owner {repos[r]})" for r in change]
print(len(prs), "pull requests:", prs)
# Output:
# 3 pull requests: ['PR in billing (owner team-pay)', 'PR in invoices (owner team-pay)', 'PR in search (owner team-discover)']
```

One repository per service gives clear builds and ownership, at the cost of friction for changes and code reuse that span services.

![One repository per service (multirepo)](/content/15_Building_Microservices/07_Build/diagrams/build-8-one-repository-per-service-multirepo.png)

*Source: [`diagrams/build.drawio`](/content/15_Building_Microservices/07_Build/diagrams/build.drawio), page 8.*

## Monorepo

In a monorepo, the code for many services lives in one repository, but each service still has its own build and deployment. Google, Meta and Microsoft run very large monorepos; many smaller companies use one per team or per product. Cross-service changes are one commit and one review, shared code is used directly without publishing packages, and refactoring across services is easy to see.

A key subtlety: an atomic commit is not an atomic deploy. A commit that changes `billing` and its consumer `invoices` together still deploys them separately, in some order, at some time, so the change must be backward compatible anyway. The build must map changed paths to the services that need rebuilding, including services that depend on a changed shared library. Ownership needs explicit rules: a `CODEOWNERS` file on GitHub or GitLab requires review from the owning team for each path. Without that, anyone can change anything, and the boundaries between services blur. In interviews, raise the atomic-deploy point; it catches many people out.

```python
deps = {"orders": {"libs/money"}, "billing": {"libs/money"}, "search": set()}
changed_paths = ["libs/money/round.py", "services/search/api.py"]

def affected(paths):
    out = set()
    for p in paths:
        parts = p.split("/")
        if parts[0] == "services":
            out.add(parts[1])
        out |= {s for s, libs in deps.items() if any(p.startswith(lib + "/") for lib in libs)}
    return sorted(out)

print(affected(changed_paths))
# Output:
# ['billing', 'orders', 'search']
```

A monorepo makes cross-service changes and code sharing easy, but each service still deploys separately, so changes must stay backward compatible.

![Monorepo](/content/15_Building_Microservices/07_Build/diagrams/build-9-monorepo.png)

*Source: [`diagrams/build.drawio`](/content/15_Building_Microservices/07_Build/diagrams/build.drawio), page 9.*

## Monorepo tooling, scope and choosing an approach

Large monorepos need build tools that understand dependencies and cache results: Bazel (from Google), Pants and Buck2 for polyglot code, and Nx or Turborepo for JavaScript and TypeScript. They build only what a change affects and reuse cached outputs across machines, which keeps CI times flat as the repository grows. Git itself needs care at scale: sparse checkout, partial clone and file-system monitoring help.

How mono is mono? Few organizations put everything in one repository. A common middle ground is one repository per team, holding all of that team's services: the team gets easy changes across its own services, while boundaries between teams stay explicit. Choosing an approach: a monorepo suits a single team or a few closely collaborating teams, or an organization willing to invest in build tooling; multirepo suits many independent teams and makes coupling visible. Both work; consistency within the organization matters more than the choice. In summary, practice real CI, keep branches short, build artifacts once in a pipeline, and pick a repository model that preserves independent builds and deploys.

```text
CODEOWNERS (illustrative, one repo per team "payments")
/services/billing/    @org/team-pay
/services/invoices/   @org/team-pay
/libs/money/          @org/team-pay @org/platform

choice guide
- 1 team, a few services                -> team monorepo
- many teams, strong ownership needs    -> multirepo or per-team repos
- whole org, heavy investment in tools  -> org monorepo + Bazel/Nx
```

Monorepos need dependency-aware build tooling, many organizations choose a repository per team, and consistency matters more than which model you pick.

![Monorepo tooling, scope and choosing an approach](/content/15_Building_Microservices/07_Build/diagrams/build-10-monorepo-tooling-scope-and-choosing-an-approach.png)

*Source: [`diagrams/build.drawio`](/content/15_Building_Microservices/07_Build/diagrams/build.drawio), page 10.*
