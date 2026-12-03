# Deployment

## From logical to physical: instances and environments

An architecture diagram shows one box per service. In production, each box becomes several things. A service runs as multiple instances, at least two and usually spread across availability zones, so that one crashed process or one failed zone does not take it down, and so that load can be shared. A load balancer or a Kubernetes Service hides the instances behind one address. Instances must therefore be stateless or keep state outside the process, because any request can reach any instance.

The same service also exists in several environments: perhaps a developer's laptop, a CI environment, staging and production, each with different sizes and configuration. Production may run 12 instances across three zones; staging may run one. That gap is useful for cost but means some problems, such as concurrency bugs and load-balancing issues, only appear in production. In interviews, when you draw a service, say how many instances it runs, where they are placed, how traffic reaches them, and how environments differ. "One box" is a logical view; the physical view is what fails.

```python
instances = [("orders-1", "eu-west-1a"), ("orders-2", "eu-west-1b"), ("orders-3", "eu-west-1c")]
zones_down = {"eu-west-1b"}
alive = [name for name, zone in instances if zone not in zones_down]
print(f"{len(alive)}/{len(instances)} instances serving: {alive}")
# Output:
# 2/3 instances serving: ['orders-1', 'orders-3']
```

One logical service becomes several instances spread across zones and several environments, and the physical layout is what determines resilience.

![From logical to physical: instances and environments](/content/15_Building_Microservices/08_Deployment/diagrams/deployment-1-from-logical-to-physical-instances-and.png)

*Source: [`diagrams/deployment.drawio`](/content/15_Building_Microservices/08_Deployment/diagrams/deployment.drawio), page 1.*

## The database: deployment and scaling

Each service should own its data logically, but that does not require one database server per service. A common setup is a shared database cluster, such as one managed PostgreSQL instance, hosting a separate database or schema per service with separate credentials. That keeps ownership clear and cost low, while giving up some isolation: services share CPU, I/O, connections and maintenance windows, so one service's heavy query can slow others.

Separate database servers per service give full isolation, independent scaling and independent upgrades, at higher cost and operational effort. Managed services (Amazon RDS and Aurora, Cloud SQL, Azure Database) shrink that effort. Scaling reads usually starts with read replicas, which handle reporting or read-heavy endpoints while the primary handles writes; replicas lag, so code must tolerate slightly stale reads. Scaling writes needs partitioning (topic 13). In interviews, separate the logical rule (no service touches another's schema) from the physical choice (shared or dedicated servers), and say when you would move a service to its own server: noisy neighbors, different availability needs, or independent upgrade schedules.

```text
layout                                 isolation   cost   typical use
-------------------------------------  ----------  -----  -----------------------------
one server, one schema per service     low         low    early stage, small services
one server per service                 high        high   critical or heavy services
managed cluster + read replicas        medium      medium read-heavy services, reporting
```

Logical data ownership per service can sit on shared or dedicated database servers, and the physical choice trades isolation against cost.

![The database: deployment and scaling](/content/15_Building_Microservices/08_Deployment/diagrams/deployment-2-the-database-deployment-and-scaling.png)

*Source: [`diagrams/deployment.drawio`](/content/15_Building_Microservices/08_Deployment/diagrams/deployment.drawio), page 2.*

## Isolated execution

Each service instance should run in its own isolated execution environment so that one service cannot affect another. If five services share one host and one process space, a memory leak, CPU spike or dependency conflict in one hurts the others, and you cannot upgrade one service's runtime without touching the rest. Isolation also limits security damage when one service is compromised.

Isolation is a spectrum. Separate physical machines isolate best and cost most. Virtual machines give strong isolation with a separate kernel each. Containers share the host kernel but isolate processes, file systems and network with Linux namespaces, and limit resources with cgroups; they are cheap enough to give each instance its own. On Kubernetes, set CPU and memory requests and limits so the scheduler places pods sensibly and a runaway process is throttled or killed instead of starving its neighbors. In interviews, say that containers are the usual answer, explain resource limits, and mention stronger sandboxes such as gVisor or Kata Containers for untrusted workloads.

```yaml
# Illustrative container resources in a Kubernetes pod spec
containers:
  - name: orders
    image: registry.example.com/orders@sha256:4f1c...
    resources:
      requests: {cpu: "250m", memory: "256Mi"}   # used by the scheduler
      limits: {cpu: "1", memory: "512Mi"}        # over memory limit -> OOMKilled
```

Run each service instance in its own isolated environment, usually a container with resource limits, so one service cannot starve or break another.

![Isolated execution](/content/15_Building_Microservices/08_Deployment/diagrams/deployment-3-isolated-execution.png)

*Source: [`diagrams/deployment.drawio`](/content/15_Building_Microservices/08_Deployment/diagrams/deployment.drawio), page 3.*

## Automation and infrastructure as code

With dozens of services, each with several instances in several environments, manual deployment does not scale. Every step a person does by hand, such as creating a server, editing a config file or running a migration, becomes a source of delay and error. Automation is what makes many services affordable: teams that automated provisioning and deployment end to end can run hundreds of services with small operations teams.

Infrastructure as code (IaC) is the foundation: networks, load balancers, databases, clusters and permissions are described in version-controlled files and created by tools. Terraform (and its open-source fork OpenTofu, created after Terraform moved to the Business Source License in 2023), Pulumi, AWS CloudFormation and the AWS CDK are common. Changes go through review and CI like application code, environments can be recreated from scratch, and drift between what is declared and what exists can be detected. In interviews, say that every environment should be reproducible from code, and that a new service should get its pipeline, infrastructure and dashboards from a template rather than from tickets.

```hcl
# Illustrative Terraform: a queue and its dead-letter queue for one service
resource "aws_sqs_queue" "orders_dlq" {
  name = "orders-dlq"
}

resource "aws_sqs_queue" "orders" {
  name = "orders"
  redrive_policy = jsonencode({
    deadLetterTargetArn = aws_sqs_queue.orders_dlq.arn
    maxReceiveCount     = 5
  })
}
```

Automate every deployment step and describe infrastructure as code, because manual work does not scale to many services and environments.

![Automation and infrastructure as code](/content/15_Building_Microservices/08_Deployment/diagrams/deployment-4-automation-and-infrastructure-as-code.png)

*Source: [`diagrams/deployment.drawio`](/content/15_Building_Microservices/08_Deployment/diagrams/deployment.drawio), page 4.*

## Zero-downtime deployment

Independent deployment only helps if deploying does not cause an outage. Zero-downtime deployment replaces old instances with new ones while traffic keeps flowing. A rolling update starts new instances, waits until they are ready, moves traffic to them and stops old ones a few at a time; Kubernetes Deployments do this by default, controlled by `maxSurge` and `maxUnavailable` (25% each by default). Blue-green deployment brings up a complete new set (green) alongside the old (blue) and switches traffic at once, with instant switch-back.

Two things must be right. Readiness: new instances must only receive traffic when they can serve it, which is what Kubernetes readiness probes are for, and old instances must drain in-flight requests on shutdown (handle `SIGTERM` gracefully). Compatibility: during a rollout, old and new versions run side by side, and both must work with the current database schema and with each other's messages, which is why expand-and-contract schema changes matter. For asynchronous consumers, zero downtime is easier: messages wait in the queue during the switch. In interviews, describe the rollout mechanism, readiness, draining and version compatibility.

```python
old, new, max_unavailable = ["v1"] * 4, [], 1
step = 0
while old:
    new.append("v2")                         # start one new pod, wait for readiness
    old.pop()                                # then stop one old pod
    step += 1
    serving = len(old) + len(new)
    print(f"step {step}: {len(old)} x v1 + {len(new)} x v2, serving {serving}")
# Output:
# step 1: 3 x v1 + 1 x v2, serving 4
# step 2: 2 x v1 + 2 x v2, serving 4
# step 3: 1 x v1 + 3 x v2, serving 4
# step 4: 0 x v1 + 4 x v2, serving 4
```

Zero-downtime deployment swaps instances gradually or all at once while traffic flows, which requires readiness checks, graceful draining and version compatibility.

![Zero-downtime deployment](/content/15_Building_Microservices/08_Deployment/diagrams/deployment-5-zero-downtime-deployment.png)

*Source: [`diagrams/deployment.drawio`](/content/15_Building_Microservices/08_Deployment/diagrams/deployment.drawio), page 5.*

## Desired state management and GitOps

In desired state management, you declare what should be running (service `orders`, image digest X, four replicas, these settings) and a system continuously makes reality match. If an instance dies, a new one is started; if someone changes something by hand, it is reverted. Kubernetes is built this way: controllers compare desired and actual state in a loop. Prerequisites: deployments must be fully automated, services must start without manual steps, and instances must be disposable.

GitOps applies the idea to the whole deployment process. The desired state of each environment lives in a Git repository as Kubernetes manifests, Helm values or Kustomize overlays. An agent inside the cluster, such as Argo CD or Flux (both CNCF graduated projects), pulls from Git and applies changes, and reports drift. Deploying means merging a pull request that changes an image tag; rolling back means reverting it. Git provides the audit trail and review process. The trade-off is another layer to learn, and secrets need special handling (sealed secrets or an external secrets operator). In interviews, contrast push-based pipelines with pull-based GitOps.

```python
desired = {"orders": 4, "billing": 2}
actual = {"orders": 3, "billing": 2, "debug-pod": 1}         # one crashed, one manual extra

def reconcile(desired, actual):
    actions = [f"scale {s} {actual.get(s, 0)} -> {n}" for s, n in desired.items() if actual.get(s, 0) != n]
    actions += [f"delete {s} (not declared)" for s in actual if s not in desired]
    return actions

print(reconcile(desired, actual))
# Output:
# ['scale orders 3 -> 4', 'delete debug-pod (not declared)']
```

Desired state management continuously reconciles reality with a declaration, and GitOps keeps that declaration in Git so deploys are pull requests.

![Desired state management and GitOps](/content/15_Building_Microservices/08_Deployment/diagrams/deployment-6-desired-state-management-and-gitops.png)

*Source: [`diagrams/deployment.drawio`](/content/15_Building_Microservices/08_Deployment/diagrams/deployment.drawio), page 6.*

## Physical machines and virtual machines

Running services directly on physical machines gives the best raw performance and no virtualization overhead, but it is rarely the right unit of deployment for microservices. A machine is too large for one service, and putting many services on one machine without isolation recreates the noisy-neighbor and dependency problems. Bare metal still makes sense for specialized workloads, for very large steady fleets where the cost difference matters, or as the base on which you run containers.

Virtual machines (VMs) split a physical host into isolated guests, each with its own kernel, managed by a hypervisor such as KVM, Xen, Hyper-V or VMware ESXi. Isolation is strong, and clouds made VMs the default unit of compute. But each VM carries a full operating system, so it uses more memory and starts in tens of seconds to minutes, and the hypervisor takes some resources. One small service per VM is wasteful at scale. Lightweight micro-VMs such as AWS Firecracker, which underpins Lambda and Fargate, start in roughly 125 ms and close the gap. In interviews, explain why VMs suit isolation but containers suit density.

```python
host_gib = 64
vm_overhead_gib, container_overhead_gib, service_gib = 1.5, 0.05, 0.5
per_vm = int(host_gib // (vm_overhead_gib + service_gib))
per_container = int(host_gib // (container_overhead_gib + service_gib))
print(f"one service per VM: {per_vm} instances; per container: {per_container} instances")
# Output:
# one service per VM: 32 instances; per container: 116 instances
```

Physical machines are too coarse and VMs isolate well but waste resources per small service, which is why containers became the usual unit.

![Physical machines and virtual machines](/content/15_Building_Microservices/08_Deployment/diagrams/deployment-7-physical-machines-and-virtual-machines.png)

*Source: [`diagrams/deployment.drawio`](/content/15_Building_Microservices/08_Deployment/diagrams/deployment.drawio), page 7.*

## Containers and Docker

A container is an isolated process with its own view of the file system, process table and network, created by the Linux kernel's namespaces and limited by cgroups. Containers share the host kernel, so they start in about a second and add little overhead. That is isolation done differently from VMs: cheaper, but weaker, since a kernel vulnerability can let a process escape to the host. Run containers as a non-root user, drop capabilities, and use sandboxed runtimes (gVisor, Kata Containers) for untrusted code. Windows containers exist too, with process isolation or Hyper-V isolation, but their base images are much larger than typical Linux images and the ecosystem is smaller.

Docker made containers practical with a simple image format, a build file and a registry model. Those formats are now open standards (OCI image and runtime specs), and Kubernetes runs containers through containerd or CRI-O; it removed its built-in Docker support (dockershim) in version 1.24, while Docker-built images still run unchanged. Containers fit microservices well: one image per service, fast start, dense packing and identical behavior across environments. In interviews, mention small base images, non-root users and image scanning.

```dockerfile
# Illustrative Dockerfile for a small Python service
FROM python:3.13-slim
RUN useradd --create-home app
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY src/ src/
USER app
EXPOSE 8080
CMD ["python", "-m", "src.server", "--port", "8080"]
```

Containers isolate processes cheaply by sharing the host kernel, and Docker's image format, now the OCI standard, makes them the natural unit for deploying services.

![Containers and Docker](/content/15_Building_Microservices/08_Deployment/diagrams/deployment-8-containers-and-docker.png)

*Source: [`diagrams/deployment.drawio`](/content/15_Building_Microservices/08_Deployment/diagrams/deployment.drawio), page 8.*

## Application containers and platform as a service

Application containers are servers that host several applications in one process: Java application servers such as WildFly or WebLogic, Tomcat running several WAR files, or IIS hosting several .NET applications. They promised shared management, clustering and lower resource use. For microservices they are a poor fit: services share a JVM or process, so one service's memory leak or class-loading problem affects all; upgrading the server affects all; and isolation, monitoring and scaling per service are weak. Modern Java frameworks such as Spring Boot and Quarkus embed the web server in each service instead.

Platform as a service (PaaS) takes the opposite approach: you hand over your code or container and the platform builds, runs, scales and routes it. Heroku pioneered the model; Google Cloud Run, Azure App Service, AWS App Runner, Fly.io and Render are current examples. A PaaS removes most operational work and is excellent when your services fit its conventions. The trade-offs are less control over networking and runtime, platform limits, possible lock-in and cost at scale. In interviews, suggest a PaaS for small teams that want to focus on code.

```text
option                   isolation per service  ops effort  control  good fit
-----------------------  ---------------------  ----------  -------  ------------------------
application server       weak (shared process)  medium      medium   legacy Java/.NET estates
PaaS (Cloud Run, Heroku) good                   low         low      small teams, standard apps
```

Application servers share one process across services and fit microservices poorly, while a PaaS hides operations entirely in exchange for control.

![Application containers and platform as a service](/content/15_Building_Microservices/08_Deployment/diagrams/deployment-9-application-containers-and-platform-as-a-service.png)

*Source: [`diagrams/deployment.drawio`](/content/15_Building_Microservices/08_Deployment/diagrams/deployment.drawio), page 9.*

## Function as a service and WebAssembly

Function as a service (FaaS), such as AWS Lambda, Azure Functions and Google Cloud Run functions, runs a function in response to an event: an HTTP request, a queue message, a file upload. The provider handles servers, scaling (including to zero) and patching, and you pay per invocation and execution time. It suits spiky, event-driven work and glue code very well.

The limitations are real. Cold starts add latency when a new instance starts, from tens of milliseconds for small Node.js or Python functions to seconds for large JVM ones (Lambda SnapStart reduces this for Java). Execution time is capped (15 minutes on Lambda), memory is limited (up to 10,240 MB on Lambda), and per-region concurrency limits apply (1,000 by default on Lambda, raisable). Local testing and debugging are harder, and fine-grained functions can multiply into many tiny deployables. A practical approach is one function per service, or per aggregate, rather than per operation. WebAssembly (Wasm) is an emerging alternative runtime: Wasm modules start in milliseconds in a sandbox, and platforms such as Fermyon Spin, wasmCloud and Cloudflare Workers run them. In interviews, discuss cold starts and limits.

```python
def handler(event, context=None):            # Lambda-style handler signature
    order = event["detail"]
    return {"statusCode": 200, "body": f"queued invoice for {order['id']}"}

print(handler({"detail": {"id": "o-42"}}))
# Output:
# {'statusCode': 200, 'body': 'queued invoice for o-42'}
```

Function as a service runs event-triggered code with no servers to manage, but cold starts, time and memory limits and fragmentation must be managed.

![Function as a service and WebAssembly](/content/15_Building_Microservices/08_Deployment/diagrams/deployment-10-function-as-a-service-and-webassembly.png)

*Source: [`diagrams/deployment.drawio`](/content/15_Building_Microservices/08_Deployment/diagrams/deployment.drawio), page 10.*

## Which deployment option is right for you

There is no single best option, but there is a sensible order of preference. If it works, do not change it: a working deployment platform is worth a lot. Otherwise, give up as much control as you can afford to: a PaaS or FaaS platform removes the most operational work, so try it first when your services fit its model. If you need more control, use containers on a managed orchestrator (Amazon EKS, Google GKE, Azure AKS) or a simpler managed container service (Amazon ECS with Fargate, Azure Container Apps).

Run your own Kubernetes or VMs when you have a reason: regulatory constraints, special hardware, very large scale where managed overhead costs too much, or a platform team that can carry it. Mixing is fine. Many organizations run most services on containers and some event-driven glue on functions. Whatever you choose, the principles stay the same: isolated execution, automation, infrastructure as code, zero-downtime deployment and desired state management. In interviews, base the choice on team size and skills, number of services and workload shape, not on fashion.

```python
def deployment_option(team_size, services, needs_custom_runtime, spiky_events):
    if spiky_events and not needs_custom_runtime:
        return "FaaS for event handlers"
    if team_size < 10 and not needs_custom_runtime:
        return "PaaS (e.g. Cloud Run, App Runner)"
    if services > 20:
        return "managed Kubernetes (EKS/GKE/AKS)"
    return "managed containers (ECS Fargate, Container Apps)"

print(deployment_option(6, 5, False, False))
print(deployment_option(60, 80, False, False))
# Output:
# PaaS (e.g. Cloud Run, App Runner)
# managed Kubernetes (EKS/GKE/AKS)
```

Prefer the most managed option your services fit, move to containers and orchestration when you need control, and keep deployment principles the same throughout.

![Which deployment option is right for you](/content/15_Building_Microservices/08_Deployment/diagrams/deployment-11-which-deployment-option-is-right-for-you.png)

*Source: [`diagrams/deployment.drawio`](/content/15_Building_Microservices/08_Deployment/diagrams/deployment.drawio), page 11.*

## Container orchestration and Kubernetes concepts

Once you have many containers, something must decide where they run, restart them when they fail, spread them across zones, scale them and route traffic to them. That is container orchestration, and Kubernetes is the dominant orchestrator. It came out of Google's experience with its internal Borg system and was released in 2014.

The core concepts are few. A cluster has a control plane (API server, scheduler, controllers, etcd) and worker nodes. A Pod is one or more containers that share a network identity; it is the unit of scheduling. A Deployment declares how many replicas of a pod template should run and manages rolling updates through ReplicaSets. A Service gives a set of pods a stable virtual IP and DNS name, and load-balances across the ready ones. Ingress, or the newer Gateway API, routes external HTTP traffic. ConfigMaps and Secrets hold configuration. Namespaces group resources. Everything is declared in YAML and reconciled by controllers. In interviews, explain pod, Deployment and Service precisely, and how a rolling update and readiness probe interact.

```yaml
# Illustrative Service giving the orders pods a stable name and port
apiVersion: v1
kind: Service
metadata:
  name: orders            # reachable as orders.<namespace>.svc.cluster.local
spec:
  selector: {app: orders}
  ports:
    - port: 80
      targetPort: 8080
```

Kubernetes schedules pods, keeps Deployments at their declared replica count and gives each set of pods a stable Service name, all through declarative objects.

![Container orchestration and Kubernetes concepts](/content/15_Building_Microservices/08_Deployment/diagrams/deployment-12-container-orchestration-and-kubernetes-concepts.png)

*Source: [`diagrams/deployment.drawio`](/content/15_Building_Microservices/08_Deployment/diagrams/deployment.drawio), page 12.*

## Multitenancy, federation, the CNCF and portability

One Kubernetes cluster can host many teams. Soft multitenancy uses namespaces per team, role-based access control (RBAC), ResourceQuotas and NetworkPolicies, so teams cannot exceed their share or reach each other's pods without permission. It is not strong isolation, since tenants share the control plane and nodes; tools such as vcluster give each team a virtual cluster, and the strongest isolation is separate clusters. Many organizations run several clusters for regions, environments or blast-radius limits. Managing them together was once called federation; the KubeFed project was archived in 2023, and today tools such as Argo CD ApplicationSets, Karmada and Cluster API cover multi-cluster deployment.

Kubernetes sits within the Cloud Native Computing Foundation (CNCF), part of the Linux Foundation, which hosts Kubernetes, Prometheus, Envoy, Argo, Flux, OpenTelemetry and many others. Kubernetes gives some portability across clouds because the API is the same everywhere, but real systems also depend on load balancers, storage classes, identity and managed databases, which differ. In interviews, describe Kubernetes as a common foundation, not as full cloud independence.

```yaml
# Illustrative per-team quota in a shared cluster
apiVersion: v1
kind: ResourceQuota
metadata: {name: team-pay-quota, namespace: team-pay}
spec:
  hard:
    requests.cpu: "20"
    requests.memory: 64Gi
    pods: "200"
```

Kubernetes clusters can be shared with namespaces, RBAC and quotas or split into many clusters, and the CNCF ecosystem gives a common but not fully portable foundation.

![Multitenancy, federation, the CNCF and portability](/content/15_Building_Microservices/08_Deployment/diagrams/deployment-13-multitenancy-federation-the-cncf-and-portability.png)

*Source: [`diagrams/deployment.drawio`](/content/15_Building_Microservices/08_Deployment/diagrams/deployment.drawio), page 13.*

## Helm, operators, CRDs and Knative

Raw Kubernetes YAML is verbose, so tools package it. Helm packages an application as a chart of templated manifests with configurable values, and installs, upgrades and rolls back releases; Kustomize patches plain YAML for each environment. Custom Resource Definitions (CRDs) let you add new object types to the Kubernetes API, and an operator is a controller that manages one such type, encoding operational knowledge: CloudNativePG manages PostgreSQL clusters, Strimzi manages Kafka, cert-manager manages TLS certificates.

Knative builds a serverless layer on Kubernetes: Knative Serving runs containers that scale to zero and back on request, and Knative Eventing routes events to them. Google Cloud Run grew out of the same model. Kubernetes is maturing into a platform for building platforms, and many developers will interact with it through higher-level tools. Should you use it? If you have few services and no platform team, a managed PaaS or container service is usually simpler. If you have many services, need its flexibility and can use a managed control plane, it is a sound choice. In interviews, avoid both "Kubernetes for everything" and "Kubernetes is too complex".

```yaml
# Illustrative Knative Service: scales to zero when idle
apiVersion: serving.knative.dev/v1
kind: Service
metadata: {name: thumbnailer}
spec:
  template:
    metadata:
      annotations:
        autoscaling.knative.dev/min-scale: "0"
        autoscaling.knative.dev/max-scale: "20"
    spec:
      containers:
        - image: registry.example.com/thumbnailer:2.1.0
```

Helm packages applications, operators extend Kubernetes with domain-specific automation through CRDs, and Knative adds scale-to-zero serverless on top.

![Helm, operators, CRDs and Knative](/content/15_Building_Microservices/08_Deployment/diagrams/deployment-14-helm-operators-crds-and-knative.png)

*Source: [`diagrams/deployment.drawio`](/content/15_Building_Microservices/08_Deployment/diagrams/deployment.drawio), page 14.*

## Separating deployment from release and progressive delivery

Deployment means installing a new version in production. Release means exposing it to users. Treating them as one moment makes every deploy a big-bang risk. Separating them lets you deploy at any time with the new behavior hidden or limited, then release gradually and roll back without redeploying. Feature toggles are the simplest tool: the code ships dark, and a flag turns it on for internal users, then a percentage of customers, then everyone (topic 3 covered toggles during migration).

Progressive delivery is the umbrella term for releasing to a growing audience while watching metrics, and stopping or rolling back automatically if they degrade. It combines feature toggles, canary releases, blue-green switching and parallel runs with automated analysis. Tools include Argo Rollouts and Flagger on Kubernetes, service mesh traffic splitting, and feature-flag platforms such as LaunchDarkly or Unleash. Its preconditions are good observability, clear success metrics (error rate, latency, business KPIs) and a fast rollback path. In interviews, explain why separating deployment from release reduces risk and how you would decide automatically whether to continue a rollout.

```python
def is_enabled(flag, user, flags):
    rule = flags[flag]
    return user in rule["allow"] or hash_bucket(user) < rule["percent"]

def hash_bucket(user):
    return sum(map(ord, user)) % 100

flags = {"new-checkout": {"allow": {"qa-team"}, "percent": 10}}
print([is_enabled("new-checkout", u, flags) for u in ("qa-team", "u-01", "u-77")])
# Output:
# [True, False, False]
```

Separate deploying code from releasing features, then release progressively to growing audiences while metrics decide whether to continue.

![Separating deployment from release and progressive delivery](/content/15_Building_Microservices/08_Deployment/diagrams/deployment-15-separating-deployment-from-release-and.png)

*Source: [`diagrams/deployment.drawio`](/content/15_Building_Microservices/08_Deployment/diagrams/deployment.drawio), page 15.*

## Canary releases and parallel runs

A canary release sends a small share of real traffic, say 1% to 5%, to the new version while the rest stays on the old one. You compare error rates, latency and business metrics between the two. If the canary is healthy, the share grows in steps (5%, 25%, 50%, 100%); if not, traffic returns to the old version. Argo Rollouts and Flagger automate the steps and the comparison, using metrics from Prometheus or a monitoring service. A canary needs enough traffic to be statistically meaningful, and both versions must be compatible because they run side by side.

A parallel run, covered in topic 3, sends the same requests to both versions and compares outputs, serving only the old version's result. It suits correctness-critical logic, where a canary would expose real users to wrong answers. To summarize this topic: services become many instances across environments; deploy them with isolated execution, automation, infrastructure as code, zero-downtime rollouts and desired state; choose the most managed platform that fits; and release progressively. In interviews, pair every deployment strategy with how it is observed and rolled back.

```python
baseline = {"requests": 20000, "errors": 40}
canary = {"requests": 1000, "errors": 9}
def error_rate(m): return m["errors"] / m["requests"]
ratio = error_rate(canary) / error_rate(baseline)
print(f"baseline {error_rate(baseline):.2%}, canary {error_rate(canary):.2%}, ratio {ratio:.1f}")
print("rollback" if ratio > 2 else "promote to next step")
# Output:
# baseline 0.20%, canary 0.90%, ratio 4.5
# rollback
```

Canary releases expose a new version to a small, growing share of traffic with automated comparison, and parallel runs verify correctness without exposing users.

![Canary releases and parallel runs](/content/15_Building_Microservices/08_Deployment/diagrams/deployment-16-canary-releases-and-parallel-runs.png)

*Source: [`diagrams/deployment.drawio`](/content/15_Building_Microservices/08_Deployment/diagrams/deployment.drawio), page 16.*
