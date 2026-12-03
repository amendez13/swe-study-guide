# Testing — Drills

Answer each drill before reading its answer.

## Place the bug

Where in the test pyramid should each bug be caught? (a) a discount rule rounds 0.5 cents the wrong way; (b) the service's JSON uses `createdAt` but the OpenAPI document says `created_at`; (c) a new query is missing an index and times out with 2 million rows; (d) the checkout flow breaks because the billing team removed a field that checkout reads.

**Answer**

(a) Unit test of the discount function. (b) Service test that calls the real endpoint and validates the response against the schema. (c) Performance test with a realistic data volume (and a query-plan check in a service test). (d) A consumer-driven contract test from checkout, run in billing's pipeline, which fails before billing deploys. None of these needs an end-to-end test. See [test scope and the test pyramid](#15_Building_Microservices/09_Testing/concepts/test-scope-and-the-test-pyramid) and [contract tests and consumer-driven contracts](#15_Building_Microservices/09_Testing/concepts/contract-tests-and-consumer-driven-contracts).

## Stub or mock?

For each dependency of an `invoicing` service under test, would you use a stub or a mock? (a) `customers` returns billing addresses; (b) `email` must send exactly one invoice per order; (c) `fx-rates` returns exchange rates.

**Answer**

(a) Stub: the test cares about the invoice produced, not how the address was fetched. (b) Mock: sending exactly one email is the behavior you must verify. (c) Stub, with fixed rates so results are deterministic. Overusing mocks would make the tests break whenever internal call patterns change. See [mocking or stubbing](#15_Building_Microservices/09_Testing/concepts/mocking-or-stubbing).

## Test the time-out path

`checkout` must fall back to a cached shipping price if `shipping` takes more than 300 ms. How do you test that deterministically in a service test?

**Answer**

Run `checkout` against a stub `shipping` service (WireMock, Prism or a small HTTP server) configured to delay its response by, say, 1 second, and assert that `checkout` responds within about 300 ms using the cached price, and records a metric or log for the fallback. Another test configures the stub to return 503 to check the error path. See [smarter stub services](#15_Building_Microservices/09_Testing/concepts/smarter-stub-services).

## Diagnose the red suite

A shared end-to-end suite of 80 tests fails on about half of all runs. Rerunning usually makes it pass. Teams have started merging on red. What is the likely cause, and what do you do this week?

```python
print(f"{1 - 0.992 ** 80:.0%}")
# Output:
# 47%
```

**Answer**

Flakiness compounding: with each test failing spuriously about 0.8% of the time, roughly 47% of runs fail for no reason. This week: quarantine tests with a measurable flake rate so they no longer block merges, assign an owner to each quarantined test, and fix causes (sleeps replaced by waiting on conditions, isolated test data) or delete tests whose coverage exists lower in the pyramid. Make a red main build a stop-the-line event again. See [flaky and brittle end-to-end tests](#15_Building_Microservices/09_Testing/concepts/flaky-and-brittle-end-to-end-tests).

## Spot the metaversion

A release manager publishes "Platform 7.3 = orders 2.4, billing 5.1, search 1.9, accounts 3.0", tested together in staging, and production may only run tested platform versions. What problem does this create over time?

**Answer**

It is a metaversion: services can only ship as part of a tested combination, so they effectively deploy together, releases batch up many changes, and teams stop maintaining backward compatibility because "we always ship together". The system drifts into a distributed monolith. Replace it with independent pipelines verified by service and contract tests, and use `can-i-deploy` style checks against what is actually running. See [the great pile-up and the metaversion](#15_Building_Microservices/09_Testing/concepts/the-great-pile-up-and-the-metaversion).

## Write the consumer contract

`mobile-bff` calls `GET /orders/{id}` on `orders` and reads only `id`, `status` and `total.amount`. The orders team wants to rename `total` to `grand_total` and remove the unused `legacy_ref` field. Which change does the contract catch, and what should the orders team do?

**Answer**

The contract lists only the fields `mobile-bff` reads, so removing `legacy_ref` passes and renaming `total` fails `orders`' build. The orders team should add `grand_total` alongside `total`, ask `mobile-bff` to move (its updated contract then stops requiring `total`), and remove `total` once all contracts allow it. See [contract tests and consumer-driven contracts](#15_Building_Microservices/09_Testing/concepts/contract-tests-and-consumer-driven-contracts) and [Pact, other options and the final word on end-to-end tests](#15_Building_Microservices/09_Testing/concepts/pact-other-options-and-the-final-word-on-end-to-end-tests).

## Make the synthetic order safe

You want a synthetic transaction that places a real order every minute in production to check the checkout journey. List three safeguards.

**Answer**

Use a dedicated test customer and mark the order as test traffic (a flag or header that every service propagates); have fulfilment, email and analytics ignore or filter test orders; use a sandbox payment method or a zero-value product so no money moves; and alert when the synthetic check fails, since that is its purpose. See [testing in production](#15_Building_Microservices/09_Testing/concepts/testing-in-production).

## Trade test gates for recovery

A team's release process adds a two-week manual regression phase that catches about one serious bug per quarter. Their rollback takes four hours. Suggest a different balance and justify it with numbers.

**Answer**

Shorten or remove the manual phase and invest in fast recovery: automated canary analysis, one-command rollback (target under 10 minutes) and feature toggles. If the escaped bug would now cause about 10 minutes of impact instead of four hours, the total impact drops sharply, and the team gains two weeks of lead time per release. Keep heavier gates only for genuinely high-risk services. See [mean time to repair over mean time between failures](#15_Building_Microservices/09_Testing/concepts/mean-time-to-repair-over-mean-time-between-failures).
