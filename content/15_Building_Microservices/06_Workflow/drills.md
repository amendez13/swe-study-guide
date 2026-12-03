# Workflow — Drills

Answer each drill before reading its answer.

## Same service or saga?

Two pieces of data must change together: (a) an invoice and its line items; (b) a hotel booking in `reservations` and a loyalty-points award in `loyalty`; (c) a bank transfer's debit and credit when both accounts are in the same ledger service. For each, use a local transaction or a saga?

**Answer**

(a) Local transaction: they are one aggregate and belong in one service. (b) Saga: points can lag the booking, and a failed award can be retried (fail forward) without touching the booking. (c) Local transaction inside the ledger service, which is exactly why ledgers keep both sides of a transfer together. See [ACID transactions inside one service](#15_Building_Microservices/06_Workflow/concepts/acid-transactions-inside-one-service) and [sagas](#15_Building_Microservices/06_Workflow/concepts/sagas).

## Predict the in-doubt participant

A coordinator runs 2PC across `orders` and `inventory`. Both vote yes. The coordinator writes "commit" to its log and crashes before telling anyone. What state are the participants in, and what happens to customers trying to buy the same items?

**Answer**

Both participants are prepared and in doubt: they cannot commit or abort on their own, so they keep holding locks on the affected rows until the coordinator recovers and resends the decision (or an operator resolves it). Other transactions that need those rows block or time out, so customers cannot buy those items. This blocking is the main reason to avoid 2PC between services. See [two-phase commit](#15_Building_Microservices/06_Workflow/concepts/two-phase-commit).

## Write the compensations

A saga for a car-rental booking runs: (1) reserve a car, (2) authorize the card, (3) issue a digital key to the customer's phone, (4) send a confirmation email. Give a compensation for each step, and say which step should be the pivot.

**Answer**

(1) Release the reservation. (2) Void the authorization. (3) Revoke the digital key. (4) No real compensation; send a correction if needed. Steps 1 and 2 are cheap to undo and likely to fail (no cars, card declined), so they go first. Issuing the key is the pivot: after it, failures such as a failed email roll forward with retries. All compensations must be idempotent. See [saga rollbacks and compensating actions](#15_Building_Microservices/06_Workflow/concepts/saga-rollbacks-and-compensating-actions) and [mixing fail-backward and fail-forward](#15_Building_Microservices/06_Workflow/concepts/mixing-fail-backward-and-fail-forward).

## Reorder the steps

A marketplace saga runs: capture payment, then check the seller still has stock, then run a fraud check. 6% of orders fail the stock check and 2% fail the fraud check, and each failure costs a refund fee. Reorder the steps.

**Answer**

Fraud check and stock reservation first (they fail often and are cheap to undo), then authorize the payment, and capture only once everything else has succeeded. This turns most failures into a released reservation or a voided authorization instead of a refund. See [reordering steps to reduce rollbacks](#15_Building_Microservices/06_Workflow/concepts/reordering-steps-to-reduce-rollbacks).

## Find the stuck saga

A choreographed onboarding saga sometimes stops halfway, and support cannot tell where. Events carry no shared ID. What do you add?

**Answer**

Put a saga or correlation ID on every event in the flow, and build a small projection (a table keyed by saga ID that records each event as it is seen), or use distributed tracing, so support can query the state of one onboarding. Add a time-out check that alerts when a saga has not progressed within its expected time. If the process keeps growing, consider moving to an orchestrated saga on a workflow engine. See [choreographed sagas](#15_Building_Microservices/06_Workflow/concepts/choreographed-sagas).

## Fix the non-idempotent compensation

The compensation below runs twice after a time-out and gives the customer a double refund. Fix it.

```python
refunds = {}
def refund(payment_id, cents):
    if payment_id in refunds:
        return refunds[payment_id]            # return the original result
    refunds[payment_id] = f"refunded {cents}"
    return refunds[payment_id]

print(refund("pay-3", 1500), "|", refund("pay-3", 1500), "|", len(refunds))
# Output:
# refunded 1500 | refunded 1500 | 1
```

**Answer**

The original code issued a new refund on every call. Key the compensation by the payment (or by an idempotency key for the saga step) and return the stored result on repeats; in production, store the key with a unique constraint in the same transaction as the refund record, and pass it to the payment provider as its idempotency key. See [saga rollbacks and compensating actions](#15_Building_Microservices/06_Workflow/concepts/saga-rollbacks-and-compensating-actions).

## Orchestrate or choreograph?

Choose for each process: (a) a three-step "user signed up, create a profile, add to newsletter" flow; (b) a 14-step mortgage approval with human review, timers of up to 30 days and frequent rule changes.

**Answer**

(a) Choreography: short, stable and loosely coupled; each service reacts to `UserSignedUp`. (b) Orchestration on a durable workflow engine (for example Temporal, Camunda or AWS Step Functions): long-running timers, human tasks, many branches and frequent changes are far easier to manage and observe when the process is explicit in one place. See [orchestrated sagas](#15_Building_Microservices/06_Workflow/concepts/orchestrated-sagas) and [BPM tools and durable workflow engines](#15_Building_Microservices/06_Workflow/concepts/bpm-tools-and-durable-workflow-engines).

## Explain the visible intermediate state

During a saga that creates a tenant and then starts its subscription, a customer briefly sees their new workspace with a "no plan" error. Why does this happen, and how do you design around it?

**Answer**

Sagas are not isolated: the tenant's local transaction has committed and is visible before the subscription step runs. Model the intermediate state explicitly: create the tenant as `PENDING`, have the UI show "setting up your workspace" for pending tenants, and switch to `ACTIVE` as the saga's last step. See [sagas versus distributed transactions](#15_Building_Microservices/06_Workflow/concepts/sagas-versus-distributed-transactions).
