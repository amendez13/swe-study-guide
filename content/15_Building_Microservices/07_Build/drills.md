# Build — Drills

Answer each drill before reading its answer.

## Are they doing CI?

A team has a Jenkins server that builds every branch. Developers work on feature branches for two to three weeks, then merge. When `main` is red, the team logs a ticket for next sprint. Are they doing continuous integration? What would you change first?

**Answer**

No. They have a CI server, but they integrate every few weeks and tolerate a broken mainline. First, make a red `main` the top priority (stop and fix, or revert). Then shrink branches to a day or two, using feature toggles to hide unfinished work, so everyone integrates daily. See [continuous integration](#15_Building_Microservices/07_Build/concepts/continuous-integration) and [branching models](#15_Building_Microservices/07_Build/concepts/branching-models).

## Delivery or deployment?

Team A's pipeline puts every passing change into a "ready" state and a product manager clicks "release" twice a week. Team B's pipeline releases every passing change to production automatically, using a canary step. Name each practice and give one prerequisite for Team A to move to Team B's model.

**Answer**

Team A practices continuous delivery; Team B practices continuous deployment. Before removing the manual gate, Team A needs automated tests it trusts, production monitoring with alerts tied to the release, and a fast automated rollback (a canary with automatic analysis covers several of these). See [continuous delivery versus continuous deployment](#15_Building_Microservices/07_Build/concepts/continuous-delivery-versus-continuous-deployment).

## Spot the rebuild

The pipeline builds the Docker image in the staging job, runs tests, then the production job runs `docker build` again from the same commit and deploys it. Production breaks with a library error that staging never showed. Why, and what is the fix?

**Answer**

Production ran a different artifact: the second build pulled a newer base image or dependency version than the one tested. Build once, push the image to a registry tagged with the commit SHA, and deploy the same image digest to staging and production; inject environment-specific configuration at deploy time. See [artifact creation](#15_Building_Microservices/07_Build/concepts/artifact-creation).

## Order the pipeline stages

Put these stages in a sensible order and say which run on every commit: performance tests (25 min), unit tests (2 min), deploy to staging (5 min), lint and dependency scan (1 min), service tests with a real database (8 min), production canary (15 min).

**Answer**

Lint and scan, unit tests, service tests, deploy to staging, performance tests, production canary. The first three run on every commit and give feedback in about 11 minutes; slower stages run on the artifact that passed them. Cheap, fast checks come first so most failures are found quickly. See [build pipelines and continuous delivery](#15_Building_Microservices/07_Build/concepts/build-pipelines-and-continuous-delivery).

## Compute the affected services

In a monorepo, `orders` and `billing` depend on `libs/money`; `search` depends on nothing shared. A commit changes `libs/money/fx.py` and `docs/README.md`. Which services must be rebuilt and tested?

```python
deps = {"orders": ["libs/money"], "billing": ["libs/money"], "search": []}
changed = ["libs/money/fx.py", "docs/README.md"]
print(sorted(s for s, libs in deps.items() if any(c.startswith(l + "/") for c in changed for l in libs)))
# Output:
# ['billing', 'orders']
```

**Answer**

`orders` and `billing`, because they depend on the changed library; `search` is unaffected and the docs change triggers nothing. Tools such as Bazel, Pants, Nx or Turborepo compute this from the dependency graph and reuse cached results for everything else. See [monorepo](#15_Building_Microservices/07_Build/concepts/monorepo).

## The atomic commit myth

In a monorepo, one commit renames a field in the `pricing` API and updates its consumer `checkout`. A developer says this is safe because "the commit is atomic". What goes wrong at deploy time?

**Answer**

The two services still deploy separately. If `pricing` deploys first, the old `checkout` reads the old field name and breaks; if `checkout` deploys first, it reads a field `pricing` does not send yet. An atomic commit is not an atomic deploy. Make the change in expand-and-contract steps: add the new field, update `checkout`, then remove the old one. See [monorepo](#15_Building_Microservices/07_Build/concepts/monorepo).

## Choose a repository model

An organization has 3 teams and 40 services today, plans 12 teams in two years, and has no build-tooling specialists. Each team owns clear areas. Which repository model would you recommend?

**Answer**

One repository per team (or per service), not a single organization-wide monorepo. Team repositories give easy cross-service changes within a team and clear ownership between teams, without needing Bazel-level tooling. Use path-filtered pipelines so each service still builds and deploys alone, and automate shared-library upgrades with Renovate or Dependabot. See [monorepo tooling, scope and choosing an approach](#15_Building_Microservices/07_Build/concepts/monorepo-tooling-scope-and-choosing-an-approach) and [one repository per service (multirepo)](#15_Building_Microservices/07_Build/concepts/one-repository-per-service-multirepo).

## Escape the giant build

All 25 services build from one repository in a single 50-minute job, and every merge redeploys all of them. What is the first improvement?

**Answer**

Make builds selective: give each service its own pipeline triggered only by changes to its path (and its dependencies), producing its own artifact and deployment. That cuts feedback time to that service's build and stops unrelated services from being redeployed, which restores independent deployability. See [one giant repo, one giant build](#15_Building_Microservices/07_Build/concepts/one-giant-repo-one-giant-build).
