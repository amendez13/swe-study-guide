# Deployment

How a logical service becomes running instances: the principles of deployment, the platform options from bare metal to functions, Kubernetes and its ecosystem, and progressive delivery.

## Key points

- **Logical to physical** — several instances across zones, several environments; stateless instances.
- **Databases** — logical ownership per service; shared or dedicated servers trade isolation and cost; read replicas.
- **Isolated execution** — one container per instance with CPU and memory limits.
- **Automation and IaC** — reproducible environments from code (Terraform/OpenTofu, Pulumi, CloudFormation).
- **Zero downtime** — rolling or blue-green; readiness probes, graceful draining, version compatibility.
- **Desired state and GitOps** — controllers reconcile; Git holds the declared state; Argo CD and Flux.
- **Machines and VMs** — strong isolation, poor density for small services; micro-VMs close the gap.
- **Containers** — namespaces and cgroups, shared kernel; OCI images; non-root and small images.
- **Application servers and PaaS** — shared processes fit poorly; PaaS trades control for no operations.
- **FaaS and Wasm** — event-driven, scale to zero; cold starts and limits; Wasm as a fast sandbox.
- **Choosing** — most managed option that fits; containers and orchestration when control is needed.
- **Kubernetes** — pods, Deployments, Services, Gateway API; namespaces, RBAC, quotas; Helm, operators, Knative.
- **Progressive delivery** — deploy is not release; toggles, canaries with automated analysis, parallel runs.

## Example

A canary gate that compares error rates:

```python
def gate(base_errors, base_total, canary_errors, canary_total, max_ratio=2.0, min_requests=500):
    if canary_total < min_requests:
        return "wait"
    ratio = (canary_errors / canary_total) / (base_errors / base_total)
    return "promote" if ratio <= max_ratio else "rollback"

print(gate(40, 20000, 1, 300), gate(40, 20000, 2, 1000), gate(40, 20000, 9, 1000))
# Output:
# wait promote rollback
```

The gate waits for enough canary traffic, then promotes or rolls back by comparing error rates.

## Prerequisites

- [Topic 7](#15_Building_Microservices/07_Build): artifacts and pipelines.
- Helpful: [repeatable deploys](#09_System_Design_Interview/25_Observability/concepts/repeatable-deploys) and [load balancers, service discovery and service meshes](#14_Designing_Data_Intensive_Applications/05_Encoding_and_Evolution/concepts/load-balancers-service-discovery-and-service-meshes) in other courses.
