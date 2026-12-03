# Testing

How to test a system of microservices without coupling their releases: test types and scope, service tests with stubs, the problems of end-to-end tests, consumer-driven contracts, developer experience, testing in production and cross-functional tests.

## Key points

- **Types of tests** — guide development or critique the product; business-facing or technology-facing.
- **Scope** — unit, service, end-to-end; broader means more confidence but slower and flakier.
- **Unit tests** — domain logic in milliseconds; test behavior, not mock calls.
- **Service tests** — one service through its API with stubbed collaborators and a real database (Testcontainers).
- **Stubs and mocks** — stubs return canned answers; mocks verify interactions; prefer stubs.
- **Smarter stubs** — WireMock, Prism, mountebank; latency and fault injection; watch for drift.
- **End-to-end problems** — flakiness compounds, unclear ownership, slow runs, pile-ups, metaversions, no independent testability.
- **Contracts** — consumers state what they use; providers verify in their pipeline; Pact and `can-i-deploy`.
- **Developer experience** — stubs, small compose setups, remote-cluster tools; measure the loop.
- **Testing in production** — smoke tests, synthetic transactions, canaries; mark test traffic, limit blast radius.
- **MTTR over MTBF** — fast detection and rollback often beat more gates.
- **Cross-functional** — percentile-based performance tests and fault-injection robustness tests.

## Example

A minimal consumer contract check against a provider response:

```python
contract = {"id", "status", "total"}
response = {"id": 9, "status": "paid", "total": {"amount": 1200}, "legacy_ref": "x"}
print("contract satisfied:", contract <= response.keys())
# Output:
# contract satisfied: True
```

The provider may add or remove any field the consumer does not list.

## Prerequisites

- [Topic 7](#15_Building_Microservices/07_Build): pipelines and continuous integration.
- [Topic 5](#15_Building_Microservices/05_Implementing_Microservice_Communication/concepts/catching-breaking-changes-early): schema compatibility checks.
- Helpful: [fault injection and deterministic simulation testing](#14_Designing_Data_Intensive_Applications/09_The_Trouble_with_Distributed_Systems/concepts/fault-injection-and-deterministic-simulation-testing) in the DDIA course.
