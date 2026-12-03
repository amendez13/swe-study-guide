# Building Microservices

Learn how to design, split, connect, ship, test, observe, secure and scale a system of microservices, and how to argue for or against them in a design review or a senior interview. The topics follow the chapter order of *Building Microservices*, 2nd edition (Sam Newman, O'Reilly). All explanations, examples, snippets and drills are original and lean on the public documentation of the systems they name: Kubernetes, Docker, gRPC, OpenAPI, GraphQL, Kafka, RabbitMQ, Temporal, Istio, Envoy, Consul, Vault, OpenTelemetry, Prometheus, Pact, Spring, .NET and PostgreSQL.

## How to use this course

1. Read a concept card. Each card defines the idea, explains how it works in real systems, weighs the trade-offs, says what an interviewer will probe, and ends with a one-sentence recap.
2. Run the snippet on the card and change one thing to see what breaks.
3. Open the Drills tab and answer each drill before you read its answer. Drills link back to the card they test.
4. Use the Notes tab as a one-page review before an interview.

## Course plan

- [Part 1 · Foundation](#15_Building_Microservices/01_What_Are_Microservices), topics 1–4
  - [1. What are microservices?](#15_Building_Microservices/01_What_Are_Microservices): key ideas, monolith types, enabling technology, benefits, pain points
  - [2. How to model microservices](#15_Building_Microservices/02_How_to_Model_Microservices): information hiding, cohesion, types of coupling, just enough DDD
  - [3. Splitting the monolith](#15_Building_Microservices/03_Splitting_the_Monolith): goals, incremental migration, strangler fig, data decomposition
  - [4. Microservice communication styles](#15_Building_Microservices/04_Microservice_Communication_Styles): sync and async, request-response, events, common data
- [Part 2 · Implementation](#15_Building_Microservices/05_Implementing_Microservice_Communication), topics 5–13
  - [5. Implementing microservice communication](#15_Building_Microservices/05_Implementing_Microservice_Communication): RPC, REST, GraphQL, brokers, schemas, change, discovery, meshes
  - [6. Workflow](#15_Building_Microservices/06_Workflow): transactions, two-phase commit, sagas, orchestration and choreography
  - [7. Build](#15_Building_Microservices/07_Build): CI, pipelines, artifacts, multirepo versus monorepo
  - [8. Deployment](#15_Building_Microservices/08_Deployment): deployment principles, containers, FaaS, Kubernetes, progressive delivery
  - [9. Testing](#15_Building_Microservices/09_Testing): test scope, stubs, end-to-end pain, contract tests, testing in production
  - [10. From monitoring to observability](#15_Building_Microservices/10_From_Monitoring_to_Observability): logs, metrics, traces, SLOs, alerting
  - [11. Security](#15_Building_Microservices/11_Security): credentials, zero trust, data in transit and at rest, authN and authZ, JWTs
  - [12. Resiliency](#15_Building_Microservices/12_Resiliency): time-outs, retries, bulkheads, circuit breakers, CAP, chaos engineering
  - [13. Scaling](#15_Building_Microservices/13_Scaling): four axes of scaling, CQRS, caching, autoscaling
- [Part 3 · People](#15_Building_Microservices/14_User_Interfaces), topics 14–16
  - [14. User interfaces](#15_Building_Microservices/14_User_Interfaces): frontend ownership, micro frontends, gateways, BFFs, GraphQL
  - [15. Organizational structures](#15_Building_Microservices/15_Organizational_Structures): Conway's law, ownership models, platforms, internal open source
  - [16. The evolutionary architect](#15_Building_Microservices/16_The_Evolutionary_Architect): principles, practices, paved roads, technical debt
- [Part 4 · Bringing it all together](#15_Building_Microservices/17_Bringing_It_All_Together), topic 17: a one-page synthesis of the course

## How the chapters build on each other

```text
1 What they are ─► 2 Modeling boundaries ─► 3 Splitting ─► 4 Communication styles
                                                                   │
        ┌──────────────────────────────────────────────────────────┘
        ▼
5 Implementing communication ─► 6 Workflow
        │
        ├─► 7 Build ─► 8 Deployment ─► 9 Testing ─► 10 Observability
        │
        └─► 11 Security ─► 12 Resiliency ─► 13 Scaling
                                                │
        ┌───────────────────────────────────────┘
        ▼
14 User interfaces ─► 15 Organizations ─► 16 Evolutionary architect ─► 17 Synthesis
```

Part 1 explains what a microservice is and where its boundaries should go. Part 2 is the engineering: how services talk, coordinate, ship, fail and grow. Part 3 is about the people and teams that own the services, because the architecture only works when the organization matches it.

## Runnable examples

Most snippets need only Python 3 and its standard library. Save a snippet as `snippet.py` and run `python3 snippet.py`; the expected output is in the `# Output:` comment at the end. Distributed behavior such as retries, circuit breakers, sagas, consumer groups and canary analysis is simulated in small Python programs, so you never need a cluster to try an idea.

Some cards show configuration you can read and adapt but not run on its own: Kubernetes YAML, Docker Compose files, Istio or Envoy settings, OpenAPI and Protocol Buffers definitions, and shell commands that need a real tool such as `kubectl` or `docker`. Those blocks are marked as illustrative in the text. A throwaway PostgreSQL for the few SQL examples is one command away:

```sh
docker run --rm -d --name ms-pg -e POSTGRES_PASSWORD=pg -p 5432:5432 postgres:17
docker exec -it ms-pg psql -U postgres
```
