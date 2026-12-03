# Testing

## Types of tests

Tests serve different purposes, and it helps to classify them before deciding how many of each to write. A widely used model is Brian Marick's testing quadrants. One axis asks whether a test supports the team while building (it guides development) or critiques the finished product (it finds problems). The other asks whether it is business-facing (does it do what users need?) or technology-facing (is it built correctly?). Unit tests are technology-facing and support the team; acceptance tests are business-facing; exploratory and usability testing critique from the business side; performance and security tests critique from the technology side.

The model's main use is to remind you that automated functional tests are only part of the picture. Exploratory testing by people still finds problems automation misses, and properties such as latency and resilience need their own tests. For microservices, the balance shifts: there are more network boundaries to test, end-to-end tests get harder, and testing in production gains importance. In interviews, show that you choose test types by the risk they reduce, and that "more end-to-end tests" is rarely the answer.

```text
                    business-facing
          acceptance tests   |  exploratory testing
          (automated)        |  usability testing
support  --------------------+--------------------  critique
the team  unit tests         |  performance tests
          service tests      |  security / robustness tests
                    technology-facing
```

Classify tests by whether they guide development or critique the product, and by whether they face the business or the technology, so no kind of risk is ignored.

![Types of tests](/content/15_Building_Microservices/09_Testing/diagrams/testing-1-types-of-tests.png)

*Source: [`diagrams/testing.drawio`](/content/15_Building_Microservices/09_Testing/diagrams/testing.drawio), page 1.*

## Test scope and the test pyramid

Test scope is how much of the system one test exercises. Unit tests cover a function or class, with no network or database. Service tests cover one service through its API, with its collaborators replaced by stubs. End-to-end tests drive the whole system, often through the user interface. Mike Cohn's test pyramid suggests many unit tests, fewer service tests and very few end-to-end tests.

The reason is a trade-off. As scope grows, confidence that the system works as a whole goes up, but tests become slower, flakier and harder to diagnose: when an end-to-end test fails, the cause could be in any of ten services. A unit test runs in milliseconds and points to one function. A good test suite catches most bugs in the fast layers and uses the slow ones to check that the pieces fit. The exact ratios matter less than the principle; some teams prefer a "testing trophy" with more service-level tests. In interviews, describe the pyramid, explain the speed and isolation trade-off, and say where you would catch a given kind of bug.

```python
layers = {"unit": (2000, 0.005, 0.0001), "service": (200, 0.8, 0.002), "end-to-end": (15, 45, 0.03)}
for name, (count, seconds, flake_rate) in layers.items():
    total = count * seconds
    p_any_flake = 1 - (1 - flake_rate) ** count
    print(f"{name:<11} {count:>5} tests {total / 60:>5.1f} min  P(some flaky failure) {p_any_flake:.0%}")
# Output:
# unit         2000 tests   0.2 min  P(some flaky failure) 18%
# service       200 tests   2.7 min  P(some flaky failure) 33%
# end-to-end     15 tests  11.2 min  P(some flaky failure) 37%
```

Many fast, narrow tests and few slow, broad ones give quick, precise feedback while still checking that the pieces fit together.

![Test scope and the test pyramid](/content/15_Building_Microservices/09_Testing/diagrams/testing-2-test-scope-and-the-test-pyramid.png)

*Source: [`diagrams/testing.drawio`](/content/15_Building_Microservices/09_Testing/diagrams/testing.drawio), page 2.*

## Unit tests

Unit tests check a single function or class in isolation, usually without any network, file system or database. They are the fastest tests you have: thousands run in seconds, so developers run them on every change. They are the main tool for test-driven development and for refactoring safely, and when one fails, it points straight at the code that broke.

In a microservice, unit tests cover the domain logic: pricing rules, state transitions of an aggregate, validation, mapping between internal models and API representations. Keep that logic in plain code that does not depend on frameworks or I/O, so it is easy to test. Avoid unit tests that only check that one mock called another; they break on every refactoring and catch few real bugs. Test behavior instead: given this input and state, this output or state change follows. In interviews, say what you would unit test in a given service and what you would leave to service tests, and mention that unit tests alone cannot catch integration problems between services.

```python
import io, unittest

def shipping_cents(weight_g, express):
    base = 499 if weight_g <= 2000 else 899
    return base * 2 if express else base

class ShippingTest(unittest.TestCase):
    def test_light_standard(self): self.assertEqual(shipping_cents(500, False), 499)
    def test_heavy_express(self): self.assertEqual(shipping_cents(2500, True), 1798)
    def test_boundary(self): self.assertEqual(shipping_cents(2000, False), 499)

suite = unittest.defaultTestLoader.loadTestsFromTestCase(ShippingTest)
result = unittest.TextTestRunner(stream=io.StringIO()).run(suite)
print(result.testsRun, "tests, ok:", result.wasSuccessful())
# Output:
# 3 tests, ok: True
```

Unit tests check domain logic in isolation in milliseconds, giving precise feedback, but cannot show that services work together.

![Unit tests](/content/15_Building_Microservices/09_Testing/diagrams/testing-3-unit-tests.png)

*Source: [`diagrams/testing.drawio`](/content/15_Building_Microservices/09_Testing/diagrams/testing.drawio), page 3.*

## Service tests

A service test exercises one microservice through its public interface, such as HTTP endpoints or the messages it consumes, with the service running as it would in production, but with its downstream dependencies replaced by stubs. Its own database is usually real, often started in a container with Testcontainers, which spins up PostgreSQL, Kafka or Redis for the duration of the test.

Service tests catch what unit tests cannot: serialization, routing, validation, database queries, migrations, transaction boundaries and configuration. Because the service's collaborators are stubbed, a failure points at this service, and the tests can run in the service's own pipeline without deploying anything else, which preserves independent deployability. They are slower than unit tests (seconds each rather than milliseconds) so you write fewer of them. In interviews, describe service tests as the backbone of microservice testing: they verify the contract you expose while controlling what your dependencies return, including errors and time-outs that are hard to trigger in a shared environment.

```python
import http.server, json, threading, urllib.request

def make_app(price_lookup):                       # the service under test
    class App(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            sku = self.path.rsplit("/", 1)[-1]
            body = json.dumps({"sku": sku, "cents": price_lookup(sku)}).encode()
            self.send_response(200); self.end_headers(); self.wfile.write(body)
        def log_message(self, *a): pass
    return App

server = http.server.HTTPServer(("127.0.0.1", 0), make_app(lambda sku: 1299))   # stubbed pricing
threading.Thread(target=server.serve_forever, daemon=True).start()
with urllib.request.urlopen(f"http://127.0.0.1:{server.server_port}/quote/A1") as r:
    print(r.status, json.loads(r.read()))
server.shutdown()
# Output:
# 200 {'sku': 'A1', 'cents': 1299}
```

Service tests drive one service through its real interface with stubbed collaborators, catching integration bugs while keeping failures local and pipelines independent.

![Service tests](/content/15_Building_Microservices/09_Testing/diagrams/testing-4-service-tests.png)

*Source: [`diagrams/testing.drawio`](/content/15_Building_Microservices/09_Testing/diagrams/testing.drawio), page 4.*

## Mocking or stubbing

Stubs and mocks both replace a real dependency in a test, but they check different things. A stub returns canned answers: "when asked for customer 7, return this JSON". The test then checks the service's own outputs. A mock also records how it was called and the test verifies the interaction: "the email service must be called exactly once with this address". Both are test doubles, a term from Gerard Meszaros.

Prefer stubs for most dependencies. Tests written against stubs check outcomes, so they survive refactoring. Mocks are useful when the interaction is the outcome, such as sending exactly one notification or never calling the payment provider twice, but overusing them ties tests to implementation details, and every internal change breaks them. Python's `unittest.mock`, Mockito for Java and Moq for .NET support both styles. In interviews, define the difference in one sentence each, and say you would mock only where the side effect itself is what you must verify.

```python
from unittest import mock

def notify_shipped(order, email_client):
    if order["status"] == "shipped":
        email_client.send(order["email"], "Your order has shipped")

client = mock.Mock()                          # mock: we verify the interaction itself
notify_shipped({"status": "shipped", "email": "a@example.com"}, client)
notify_shipped({"status": "packed", "email": "b@example.com"}, client)
client.send.assert_called_once_with("a@example.com", "Your order has shipped")
print("send calls:", client.send.call_count)
# Output:
# send calls: 1
```

Stubs return canned answers so tests check outcomes, while mocks verify interactions, which is useful only when the interaction is what matters.

![Mocking or stubbing](/content/15_Building_Microservices/09_Testing/diagrams/testing-5-mocking-or-stubbing.png)

*Source: [`diagrams/testing.drawio`](/content/15_Building_Microservices/09_Testing/diagrams/testing.drawio), page 5.*

## Smarter stub services

In-process test doubles work for unit tests, but service tests run the real service binary, so its dependencies need to be replaced at the network level: a stub HTTP server that answers like the real one. Tools make this easy. WireMock (Java, also as a standalone server or Docker image) matches requests and returns configured responses, including delays and faults. Mountebank supports several protocols. Prism generates a mock server directly from an OpenAPI document. Testcontainers can start any of them for a test.

A smarter stub can be configured per test, record and replay real traffic, simulate latency, return errors, or keep simple state ("after a POST, return the created resource on GET"). That lets you test time-outs, retries and fallbacks deterministically, which is hard against real services. The risk is that stubs drift from the real service's behavior, so the service under test passes against a fiction. Contract tests (later in this topic) close that gap by checking that stubs and providers agree. In interviews, mention fault injection through stubs and the drift problem.

```python
import http.server, threading, time, urllib.request

class SlowPricing(http.server.BaseHTTPRequestHandler):      # stub that simulates latency
    def do_GET(self):
        time.sleep(0.5)
        self.send_response(200); self.end_headers(); self.wfile.write(b'{"cents": 1299}')
    def log_message(self, *a): pass

stub = http.server.HTTPServer(("127.0.0.1", 0), SlowPricing)
threading.Thread(target=stub.serve_forever, daemon=True).start()
try:
    urllib.request.urlopen(f"http://127.0.0.1:{stub.server_port}/price/A1", timeout=0.2)
except OSError as e:
    print("client gave up:", type(e).__name__)              # the time-out path is now testable
# Output:
# client gave up: TimeoutError
```

Network-level stub services such as WireMock let service tests control responses, latency and faults, but they must be kept in line with the real provider.

![Smarter stub services](/content/15_Building_Microservices/09_Testing/diagrams/testing-6-smarter-stub-services.png)

*Source: [`diagrams/testing.drawio`](/content/15_Building_Microservices/09_Testing/diagrams/testing.drawio), page 6.*

## Flaky and brittle end-to-end tests

End-to-end tests deploy many services together and drive real user journeys. They give the most confidence that the system works as a whole, and they are the hardest tests to keep healthy. A flaky test sometimes passes and sometimes fails for the same code, because of timing, shared test data, network hiccups, asynchronous processing that has not finished, or a dependency that was being redeployed. A brittle test breaks because of unrelated changes, such as a renamed button or a slow service.

Flakiness compounds: if each of 50 end-to-end tests fails spuriously 1% of the time, a full run fails for no reason about 40% of the time. Teams then rerun until green and learn to ignore failures, so real bugs get through. The fix is not to tolerate flakiness: quarantine flaky tests immediately, track their failure rates, fix their causes (wait for conditions rather than sleeping, isolate test data), or delete them if their coverage exists elsewhere. Martin Fowler's advice to remove nondeterministic tests quickly applies strongly here. In interviews, quantify the compounding and describe a quarantine process.

```python
for tests in (10, 50, 100):
    p_spurious = 1 - 0.99 ** tests
    print(f"{tests:>3} e2e tests at 1% flake each -> {p_spurious:.0%} of runs fail for no reason")
# Output:
#  10 e2e tests at 1% flake each -> 10% of runs fail for no reason
#  50 e2e tests at 1% flake each -> 39% of runs fail for no reason
# 100 e2e tests at 1% flake each -> 63% of runs fail for no reason
```

End-to-end tests are prone to flakiness that compounds across a suite, so flaky tests must be quarantined, fixed or removed quickly.

![Flaky and brittle end-to-end tests](/content/15_Building_Microservices/09_Testing/diagrams/testing-7-flaky-and-brittle-end-to-end-tests.png)

*Source: [`diagrams/testing.drawio`](/content/15_Building_Microservices/09_Testing/diagrams/testing.drawio), page 7.*

## Who writes end-to-end tests and how long they run

Ownership of end-to-end tests is a recurring problem. If every team adds tests to a shared suite, nobody owns its health, tests accumulate, failures are blamed on others, and the suite becomes a free-for-all. If a separate QA team owns it, developers lose the feedback loop: they hand code over and learn about failures days later, and the testers become a bottleneck. A better model is shared ownership with clear rules: each journey test has an owning team, the teams whose services it covers co-own its health, and failures are triaged like production incidents.

End-to-end suites also tend to get slow. A run that takes an hour or more cannot give fast feedback, and because developers keep committing during the run, a failure may involve several changes. Keep the suite small and focused on a handful of critical journeys (sign up, buy, pay), run independent tests in parallel, and remove tests that duplicate coverage from lower layers. Treat suite duration as a budget, for example 15 minutes. In interviews, propose owners per journey and a hard time budget.

```python
journeys = {"checkout": ("team-pay", 6), "signup": ("team-identity", 4), "search": ("team-discover", 3),
            "legacy admin export": ("nobody", 25)}
budget = 15
kept = {j: v for j, v in journeys.items() if v[0] != "nobody"}
print("runtime:", sum(m for _, m in journeys.values()), "min ->", sum(m for _, m in kept.values()),
      "min after removing unowned tests; budget", budget)
# Output:
# runtime: 38 min -> 13 min after removing unowned tests; budget 15
```

Give each end-to-end journey an owner and keep the whole suite within a strict time budget, or it becomes slow and nobody's responsibility.

![Who writes end-to-end tests and how long they run](/content/15_Building_Microservices/09_Testing/diagrams/testing-8-who-writes-end-to-end-tests-and-how-long-they.png)

*Source: [`diagrams/testing.drawio`](/content/15_Building_Microservices/09_Testing/diagrams/testing.drawio), page 8.*

## The great pile-up and the metaversion

Slow end-to-end suites cause a pile-up. While a 90-minute suite runs, more changes arrive; when it fails, those changes queue behind the fix; the next release then contains a large batch of changes from many teams, which is riskier and harder to debug. Batching is exactly what continuous delivery tries to avoid, so a slow, shared gate quietly reverses its benefits.

A related trap is the metaversion: treating the whole system as one versioned unit, such as "release 4.2 = orders 1.8 + billing 3.1 + search 2.0", because those versions were tested together. It sounds safe, but it means each service can only ship as part of a tested combination, so services are deployed together and become coupled. Before long, teams stop caring about backward compatibility because "we always ship together", and you have a distributed monolith. The alternative is to test each service independently against its contracts and deploy it on its own. In interviews, explain how a shared release gate leads back to lockstep releases.

```python
queue, batch = [], []
for minute in range(0, 180, 15):            # a change lands every 15 minutes
    queue.append(f"change@{minute}")
    if minute % 90 == 0 and minute > 0:     # e2e gate finishes every 90 minutes
        batch = queue[:]
        queue.clear()
print("changes per release batch:", len(batch))
# Output:
# changes per release batch: 7
```

Slow shared test gates batch many changes into risky releases and push teams toward a system-wide version, which erodes independent deployability.

![The great pile-up and the metaversion](/content/15_Building_Microservices/09_Testing/diagrams/testing-9-the-great-pile-up-and-the-metaversion.png)

*Source: [`diagrams/testing.drawio`](/content/15_Building_Microservices/09_Testing/diagrams/testing.drawio), page 9.*

## Lack of independent testability

If a service can only be tested together with others, it cannot be deployed independently with confidence. That is the deeper cost of relying on end-to-end tests: they require a shared environment where every service runs at a matching version, so environments become a scarce resource that teams queue for, and "it works in staging" depends on what everyone else deployed that day.

Aim for each service to be testable on its own: unit tests and service tests in its own pipeline, stubs for its dependencies, and contracts that check those stubs are accurate. Then the decision to deploy depends only on that service's pipeline. Shared environments still have a role for a few smoke tests and exploratory testing, but they should not gate every deployment. A good test of independence: can a team ship a change to production on a day when another team's service in staging is broken? If not, testing is coupling the services. In interviews, connect test strategy directly to independent deployability; interviewers look for that link.

```python
pipelines = {"orders": {"unit", "service", "contract"}, "billing": {"unit", "shared-staging-e2e"}}
for svc, gates in pipelines.items():
    independent = "shared-staging-e2e" not in gates
    print(f"{svc}: {'can ship alone' if independent else 'blocked when staging is broken'}")
# Output:
# orders: can ship alone
# billing: blocked when staging is broken
```

A service that can only be tested alongside others cannot be deployed independently, so each service needs a pipeline that verifies it on its own.

![Lack of independent testability](/content/15_Building_Microservices/09_Testing/diagrams/testing-10-lack-of-independent-testability.png)

*Source: [`diagrams/testing.drawio`](/content/15_Building_Microservices/09_Testing/diagrams/testing.drawio), page 10.*

## Contract tests and consumer-driven contracts

A contract test checks that a provider still meets the expectations its consumers rely on. In consumer-driven contracts (CDCs), each consumer writes down what it uses: "when I GET `/customers/7`, I expect a 200 with fields `id` and `email`". Those expectations are produced from the consumer's own tests, shared with the provider, and run in the provider's pipeline. If a provider change would break any consumer's expectations, the provider's build fails before deployment.

CDCs give you most of what end-to-end tests offered, namely confidence that services work together, without deploying them together. Each check runs in seconds against one service. They also tell providers exactly which fields and behaviors are used, so unused fields can be changed freely. They cover the request and response shape and key behaviors, not full business flows, so a few end-to-end smoke tests may still be valuable. In interviews, explain who writes the contract (the consumer), where it runs (the provider's pipeline) and what failure means (the change would break a real consumer).

```python
contracts = {
    "billing": {"path": "/customers/7", "fields": {"id", "email"}},
    "marketing": {"path": "/customers/7", "fields": {"id", "segment"}},
}
provider_response = {"id": 7, "email": "a@example.com", "name": "Ana"}   # segment was removed

for consumer, c in contracts.items():
    missing = c["fields"] - provider_response.keys()
    print(consumer, "ok" if not missing else f"BROKEN, missing {sorted(missing)}")
# Output:
# billing ok
# marketing BROKEN, missing ['segment']
```

Consumer-driven contracts let each consumer state what it relies on and run those checks in the provider's pipeline, replacing most end-to-end tests.

![Contract tests and consumer-driven contracts](/content/15_Building_Microservices/09_Testing/diagrams/testing-11-contract-tests-and-consumer-driven-contracts.png)

*Source: [`diagrams/testing.drawio`](/content/15_Building_Microservices/09_Testing/diagrams/testing.drawio), page 11.*

## Pact, other options and the final word on end-to-end tests

Pact is the best-known CDC tool. A consumer test runs against a Pact mock server and records the interactions into a pact file (JSON). The file is published to a Pact Broker (or the hosted PactFlow), and the provider's pipeline replays each interaction against the real provider and verifies the responses. The `can-i-deploy` command asks the broker whether a given version has been verified against the versions running in an environment. Pact supports many languages, and message (event) contracts as well as HTTP. Spring Cloud Contract is a provider-driven alternative popular in the Spring ecosystem, and schema-level checks (`buf breaking`, oasdiff) complement both.

Contracts are also about conversations: writing them forces consumer and provider teams to talk about what is really used, and a failing contract starts a discussion rather than an outage. The final word on end-to-end tests: keep a few for critical journeys, own them, keep them fast, and do not let them gate every deploy; rely on unit tests, service tests, contracts and production monitoring for the rest. In interviews, mention `can-i-deploy` as the link between contracts and deployment.

```sh
# Illustrative Pact CLI steps (need a Pact Broker; not run here)
pact-broker publish ./pacts --consumer-app-version "$GIT_SHA" --branch main
pact-broker can-i-deploy --pacticipant billing --version "$GIT_SHA" --to-environment production
```

Pact records consumer expectations, verifies them in the provider's pipeline and answers "can I deploy?", which lets a few end-to-end tests suffice.

![Pact, other options and the final word on end-to-end tests](/content/15_Building_Microservices/09_Testing/diagrams/testing-12-pact-other-options-and-the-final-word-on-end-to.png)

*Source: [`diagrams/testing.drawio`](/content/15_Building_Microservices/09_Testing/diagrams/testing.drawio), page 12.*

## Developer experience

As the number of services grows, running the system locally gets hard. A laptop that ran one monolith and one database cannot comfortably run 30 services, their databases and a broker. Developers then either test against stubs, which can drift, or against shared environments, which are slow and contended. Either way, the feedback loop slows down, and productivity drops.

Several approaches help. Run only the service you are working on, plus stubs or recorded responses for its dependencies. Use Docker Compose for a small, realistic slice of the system. Develop against a remote cluster with tools such as Telepresence or mirrord, which route traffic between a local process and the cluster, or Tilt and Skaffold, which rebuild and redeploy on save. Some companies give each developer an ephemeral namespace with the services they need. Measure it: how long from saving a file to seeing the change running? In interviews, mention that developer experience is a real cost of microservices and that platform teams often own the tooling that keeps it acceptable.

```yaml
# Illustrative docker-compose.yml: one service under development plus its direct needs
services:
  orders:
    build: ./services/orders
    ports: ["8080:8080"]
    environment:
      DATABASE_URL: postgresql://postgres:pg@db:5432/orders
      PRICING_URL: http://pricing-stub:8080
    depends_on: [db, pricing-stub]
  db:
    image: postgres:17
    environment: {POSTGRES_PASSWORD: pg, POSTGRES_DB: orders}
  pricing-stub:
    image: wiremock/wiremock:3.9.1
```

Many services make local development slow, so give developers stubs, small compose setups or remote-cluster tooling and measure the edit-to-running loop.

![Developer experience](/content/15_Building_Microservices/09_Testing/diagrams/testing-13-developer-experience.png)

*Source: [`diagrams/testing.drawio`](/content/15_Building_Microservices/09_Testing/diagrams/testing.drawio), page 13.*

## Testing in production

No pre-production environment matches production exactly: data, traffic patterns, scale and configuration all differ. So some testing has to happen in production. Types include smoke tests run right after a deployment, synthetic transactions that continuously perform fake user journeys (a test account places a test order every minute), canary releases, A/B tests, parallel runs, chaos experiments and real user monitoring.

Making it safe is the key design question. Mark test traffic so it can be filtered from reports and billing, for example with a header or dedicated test accounts. Make sure fake orders are never shipped or charged, using flags that downstream services respect or sandbox payment accounts. Limit blast radius by starting with a small share of traffic or internal users. Have a fast rollback path and monitoring that tells you when something is wrong. Testing in production does not replace pre-production testing; it covers what pre-production cannot. In interviews, give one concrete safeguard for each kind of production test you propose.

```python
orders = [{"id": 1, "test": False, "cents": 4200}, {"id": 2, "test": True, "cents": 100},
          {"id": 3, "test": False, "cents": 900}]
revenue = sum(o["cents"] for o in orders if not o["test"])        # reports exclude test traffic
to_ship = [o["id"] for o in orders if not o["test"]]              # fulfilment ignores test orders
print(revenue, to_ship)
# Output:
# 5100 [1, 3]
```

Test in production with smoke tests, synthetic transactions and canaries, and make it safe by marking test traffic and limiting blast radius.

![Testing in production](/content/15_Building_Microservices/09_Testing/diagrams/testing-14-testing-in-production.png)

*Source: [`diagrams/testing.drawio`](/content/15_Building_Microservices/09_Testing/diagrams/testing.drawio), page 14.*

## Mean time to repair over mean time between failures

Mean time between failures (MTBF) measures how rarely things break; mean time to repair (MTTR, sometimes mean time to restore) measures how quickly you recover. Traditional release processes optimize MTBF: more testing, more sign-offs, fewer releases. Beyond a point that has diminishing returns, because some failures only appear in production, and long release cycles make each release bigger and its failures harder to diagnose.

For many systems, investing in fast detection and recovery pays off more: good monitoring and alerting, quick rollbacks, small deployments, feature toggles you can switch off, and practiced incident response. The DORA research treats time to restore service as one of its four key delivery metrics for this reason. This is not an excuse to skip testing; it is about balance. A payment service may justify heavy pre-release testing; a recommendation widget may be better served by fast rollback. In interviews, calculate both sides: an outage that is detected and rolled back in 5 minutes may cost less than delaying all releases by a week.

```python
def downtime_minutes_per_month(failures_per_month, minutes_to_repair):
    return failures_per_month * minutes_to_repair

print("rare but slow to fix:", downtime_minutes_per_month(0.5, 240), "min/month")
print("more frequent, fast rollback:", downtime_minutes_per_month(2, 6), "min/month")
# Output:
# rare but slow to fix: 120.0 min/month
# more frequent, fast rollback: 12 min/month
```

Optimizing how fast you detect and repair failures often reduces total impact more than adding test gates that only make failures rarer.

![Mean time to repair over mean time between failures](/content/15_Building_Microservices/09_Testing/diagrams/testing-15-mean-time-to-repair-over-mean-time-between.png)

*Source: [`diagrams/testing.drawio`](/content/15_Building_Microservices/09_Testing/diagrams/testing.drawio), page 15.*

## Cross-functional testing: performance and robustness

Cross-functional requirements, sometimes called nonfunctional requirements, cover properties such as latency, throughput, availability, security and accessibility. They need their own tests. Performance tests are critical in microservices because a request now crosses several network hops: load-test the service with tools such as k6, Gatling, Locust or JMeter, and measure percentiles (p95, p99), not averages. Run them regularly against a realistic environment and compare with targets, such as "p99 under 300 ms at 500 requests per second", so regressions are caught early.

Robustness tests check behavior when things go wrong: a dependency that is slow, returns errors or disappears; a broker that redelivers messages; a full disk. Use stub services or fault-injection tools (Toxiproxy, service mesh fault injection) to trigger these conditions in a controlled way and verify time-outs, retries and fallbacks. In summary, test microservices mostly in isolation with unit, service and contract tests, keep end-to-end tests few, owned and fast, and add production testing, performance and robustness tests. In interviews, state cross-functional targets as numbers.

```python
import statistics

latencies_ms = [42, 45, 47, 51, 55, 58, 60, 64, 70, 72, 80, 95, 110, 140, 210, 260, 310, 480, 900, 1500]
q = statistics.quantiles(latencies_ms, n=100, method="inclusive")
print(f"mean {statistics.mean(latencies_ms):.0f} ms, p50 {q[49]:.0f} ms, p95 {q[94]:.0f} ms, p99 {q[98]:.0f} ms")
print("p99 target 300 ms:", "met" if q[98] <= 300 else "missed")
# Output:
# mean 232 ms, p50 76 ms, p95 930 ms, p99 1386 ms
# p99 target 300 ms: missed
```

Test cross-functional properties explicitly: load-test against percentile targets and inject faults to prove time-outs, retries and fallbacks work.

![Cross-functional testing: performance and robustness](/content/15_Building_Microservices/09_Testing/diagrams/testing-16-cross-functional-testing-performance-and.png)

*Source: [`diagrams/testing.drawio`](/content/15_Building_Microservices/09_Testing/diagrams/testing.drawio), page 16.*
