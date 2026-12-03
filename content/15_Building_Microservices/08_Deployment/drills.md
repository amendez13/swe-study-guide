# Deployment — Drills

Answer each drill before reading its answer.

## Find the rollout outage

A Kubernetes Deployment rolls out a new version of `orders`. For about 20 seconds after each new pod starts, clients get connection errors, even though the old pods are fine. The pods have no probes configured. What is happening and what do you add?

**Answer**

Without a readiness probe, Kubernetes marks a pod ready as soon as its container starts and sends it traffic while the application is still booting, and old pods may be stopped before the new ones can serve. Add a readiness probe on a health endpoint that returns success only once the service can handle requests, and make the service handle `SIGTERM` by draining in-flight requests before exiting. See [zero-downtime deployment](#15_Building_Microservices/08_Deployment/concepts/zero-downtime-deployment).

## Shared server or not?

Twelve services each have their own schema on one managed PostgreSQL instance. The `analytics-export` service runs heavy queries every hour, and during those runs checkout latency triples. Data ownership rules are respected. What is the problem, and what are two fixes?

**Answer**

A noisy neighbor: logical ownership is fine, but the services share CPU, I/O and connections on one server. Move `analytics-export` to its own database server, or point its heavy reads at a read replica (or a reporting store fed by events) so it no longer competes with checkout. See [the database: deployment and scaling](#15_Building_Microservices/08_Deployment/concepts/the-database-deployment-and-scaling).

## Pick a platform

A team of five is building eight HTTP services with modest, steady traffic and no special runtime needs. A colleague wants to set up a self-managed Kubernetes cluster. What do you recommend and why?

**Answer**

A managed platform with the least operational work that fits, such as Google Cloud Run, AWS App Runner or ECS on Fargate. Five people should spend their time on the product, not on operating a cluster. Revisit managed Kubernetes if the number of services, teams or special needs grows. See [which deployment option is right for you](#15_Building_Microservices/08_Deployment/concepts/which-deployment-option-is-right-for-you).

## Explain the drift

An engineer fixed an incident by running `kubectl scale deployment billing --replicas=8`. An hour later the replicas went back to 3 and the incident returned. The cluster uses Argo CD. Why, and what should the engineer have done?

**Answer**

Argo CD reconciles the cluster to the desired state in Git, where `replicas: 3` is declared, so it reverted the manual change. The engineer should change the replica count (or the autoscaler limits) in the Git repository through a quick pull request, or temporarily pause auto-sync with a note, then fix it in Git. See [desired state management and GitOps](#15_Building_Microservices/08_Deployment/concepts/desired-state-management-and-gitops).

## Choose a release strategy

For each change choose a canary, a parallel run, or a feature toggle: (a) a new recommendation algorithm whose effect on click-through is unknown; (b) a rewrite of the payroll tax calculation; (c) a new checkout page that marketing wants to switch on at 09:00 on launch day.

**Answer**

(a) A canary (or an A/B test behind a toggle) with click-through and error metrics compared to the baseline. (b) A parallel run: compute both results, serve the old one, and investigate every mismatch before switching. (c) A feature toggle: deploy days earlier with the page hidden, then flip the flag at 09:00, with instant rollback. See [canary releases and parallel runs](#15_Building_Microservices/08_Deployment/concepts/canary-releases-and-parallel-runs) and [separating deployment from release and progressive delivery](#15_Building_Microservices/08_Deployment/concepts/separating-deployment-from-release-and-progressive-delivery).

## Judge the canary

A canary at 5% shows these numbers after 15 minutes. Should the rollout continue?

```python
base_err, base_p99 = 12 / 30000, 310       # errors / requests, p99 in ms
can_err, can_p99 = 2 / 1500, 330
print(f"error ratio {can_err / base_err:.1f}x, p99 +{can_p99 - base_p99} ms")
# Output:
# error ratio 3.3x, p99 +20 ms
```

**Answer**

Not yet. The canary's error rate is 3.3 times the baseline, though it is based on only 2 errors, so the sample is too small to be sure. Keep the canary at 5% longer (or roll back if your policy treats any large ratio as failure), and look at what the two errors were. Latency is within normal variation. Automated analysis in Argo Rollouts or Flagger should use thresholds and minimum sample sizes for exactly this reason. See [canary releases and parallel runs](#15_Building_Microservices/08_Deployment/concepts/canary-releases-and-parallel-runs).

## Function or container?

Which workloads fit AWS Lambda well, and which do not? (a) resizing images uploaded to S3; (b) a WebSocket chat server holding connections for hours; (c) a nightly report that takes 40 minutes; (d) a low-traffic webhook receiver.

**Answer**

Good fits: (a) event-triggered, short and spiky, and (d) low, bursty traffic where scale-to-zero saves money. Poor fits: (b) long-lived connections (use containers, or a managed WebSocket gateway that invokes functions per message), and (c) exceeds Lambda's 15-minute limit (use a container job or a workflow that splits the work). See [function as a service and WebAssembly](#15_Building_Microservices/08_Deployment/concepts/function-as-a-service-and-webassembly).

## Harden the container

Review this Dockerfile for a production service and list three improvements.

```dockerfile
FROM python:latest
COPY . /app
RUN pip install -r /app/requirements.txt
CMD python /app/server.py
```

**Answer**

Pin the base image to a specific slim version or digest (`python:3.13-slim@sha256:...`) so builds are reproducible; create and switch to a non-root user; copy `requirements.txt` and install dependencies before copying the source so layers cache well, and add a `.dockerignore` so secrets and `.git` are not copied in. Also use the exec form of `CMD` so the process receives `SIGTERM` directly. See [containers and Docker](#15_Building_Microservices/08_Deployment/concepts/containers-and-docker).
