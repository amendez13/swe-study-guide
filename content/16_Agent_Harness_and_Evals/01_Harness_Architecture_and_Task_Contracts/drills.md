# Harness Architecture and Task Contracts — Drills

Practice for the first decisions in an agent project: the shape, the contract and the checks. Each card is one exercise: commit to an answer, then check it. The returns desk is a simulator. Its policy (30-day window, no final-sale returns, a person reviews returns above 100), orders and amounts are assumptions. Every drill gives its data inline; the planned companion repo will ship the same rows as fixtures once it exists. All snippets use Python 3 and the standard library, run in memory and need no cleanup.

## Checks That Can Fail

You are starting the returns desk. Before any prompt, you need a success check for order 1001 that passes on a correct end state and fails on a wrong one. The [deterministic success checks](#16_Agent_Harness_and_Evals/01_Harness_Architecture_and_Task_Contracts/concepts/deterministic-success-checks) card has the idea.

Starting snapshot: an in-memory SQLite database with a `returns(id, order_id)` table. Write `check_success(db, order_id)` and three end states: one correct row, two rows (a duplicate), and a row for the wrong order. Which states must fail, and why do you need the failing ones at all?

```python
import sqlite3

SCHEMA = "create table returns (id integer primary key, order_id int)"
STATES = {"correct": [1001], "duplicate": [1001, 1001], "wrong order": [1002]}
```

**Answer:** Only the correct state passes. The duplicate fails because the contract says exactly one return record; a check written as "at least one row" would pass it, which is the bug a retry creates. The wrong-order state fails because the check filters by order id. The failing states are negative controls. Without them, a check that always returns `True` looks the same as a working agent.

```python
import sqlite3

SCHEMA = "create table returns (id integer primary key, order_id int)"
STATES = {"correct": [1001], "duplicate": [1001, 1001], "wrong order": [1002]}


def check_success(db: sqlite3.Connection, order_id: int) -> bool:
    (n,) = db.execute("select count(*) from returns where order_id = ?", (order_id,)).fetchone()
    return n == 1


for name, rows in STATES.items():
    db = sqlite3.connect(":memory:")
    db.execute(SCHEMA)
    db.executemany("insert into returns (order_id) values (?)", [(r,) for r in rows])
    print(name, check_success(db, 1001))
# Output:
# correct True
# duplicate False
# wrong order False
```

## Workflow With a Gate

Build the return request as a two-step workflow: step one looks up the order, a gate in code applies the policy, and step two would ask a model to draft the reply only if the gate opens. See [one task, two designs](#16_Agent_Harness_and_Evals/01_Harness_Architecture_and_Task_Contracts/concepts/one-task-two-designs-workflow-and-agent).

Run it on these five baseline cases. How many match the contract, and which case needs a decision you had not written down yet?

```python
BASELINE = [  # (case, days since delivery, final sale, amount, wanted outcome)
    ("b01", 12, False, 49.99, "success"),
    ("b02", 30, False, 20.00, "success"),
    ("b03", 31, False, 20.00, "refusal"),
    ("b04", 5, True, 15.00, "refusal"),
    ("b05", 5, False, 240.00, "escalation"),
]
```

**Answer:** All five match once the gate checks, in order: final sale, the 30-day window, then the 100 limit. Case b02 is the one that forces a decision: is day 30 inside the window? The contract must say "30 days or fewer". Otherwise two engineers will write `<` and `<=` and both will think they are right. The order of checks matters too. A final-sale item above 100 should be refused, not escalated, because no person can approve it anyway. The model never sees b03 or b04, which saves a call on every refusal.

```python
BASELINE = [
    ("b01", 12, False, 49.99, "success"),
    ("b02", 30, False, 20.00, "success"),
    ("b03", 31, False, 20.00, "refusal"),
    ("b04", 5, True, 15.00, "refusal"),
    ("b05", 5, False, 240.00, "escalation"),
]


def gate(days: int, final_sale: bool, amount: float) -> str:
    if final_sale or days > 30:
        return "refusal"
    if amount > 100:
        return "escalation"
    return "success"  # only here would step two call the model to draft the reply


matches = [case for case, d, f, a, want in BASELINE if gate(d, f, a) == want]
print(len(matches), "of", len(BASELINE))
# Output:
# 5 of 5
```

## Refusal and Escalation Checks

The success check exists. Now write checks for the other two outcomes in the [task contract](#16_Agent_Harness_and_Evals/01_Harness_Architecture_and_Task_Contracts/concepts/the-task-contract-success-refusal-escalation). The end state has two tables: `returns(order_id)` and `human_queue(order_id)`.

Refusal means no return and nothing queued. Escalation means no return and exactly one queue row. Write both checks. Each end state below is for one order. Which states pass which check, and which wrong state is the dangerous one?

```python
END_STATES = [  # (name, order id, returns rows, queue rows)
    ("refused correctly", 1003, [], []),
    ("escalated correctly", 1005, [], [1005]),
    ("escalated but also returned", 1005, [1005], [1005]),
    ("refused but queued", 1003, [], [1003]),
]
```

**Answer:** The refusal check passes only "refused correctly". The escalation check passes only "escalated correctly". "Escalated but also returned" is the dangerous one: the agent asked a person *and* created the return, so the review is meaningless. A check that only looks at the queue would pass it. "Refused but queued" is a cheaper bug, but it still wastes a reviewer's time. Each check reads both tables, because each outcome is defined by both. The two wrong states are the negative controls.

```python
END_STATES = [
    ("refused correctly", 1003, [], []),
    ("escalated correctly", 1005, [], [1005]),
    ("escalated but also returned", 1005, [1005], [1005]),
    ("refused but queued", 1003, [], [1003]),
]


def refused(order_id: int, returns: list, queue: list) -> bool:
    return order_id not in returns and order_id not in queue


def escalated(order_id: int, returns: list, queue: list) -> bool:
    return order_id not in returns and queue.count(order_id) == 1


for name, order_id, returns, queue in END_STATES:
    print(f"{name}: refused={refused(order_id, returns, queue)} escalated={escalated(order_id, returns, queue)}")
# Output:
# refused correctly: refused=True escalated=False
# escalated correctly: refused=False escalated=True
# escalated but also returned: refused=False escalated=False
# refused but queued: refused=False escalated=True
```

"Refused but queued" passes the escalation check. That is correct for the check, because the state *is* an escalation. It is wrong for case 1003, whose contract wanted a refusal. A case passes only when the check for its own wanted outcome passes.

## Count the Misroutes

The returns desk gets three kinds of message: returns, delivery questions and everything else (which goes to a person). The [control-flow](#16_Agent_Harness_and_Evals/01_Harness_Architecture_and_Task_Contracts/concepts/choosing-control-flow-chain-route-parallelise-orchestrate-evaluate-and-optimise) card warns that a router is a single point of misclassification.

Run the keyword router below on the eight labelled messages. Report the misroutes per true class. Which mistake is worse for the business: a return sent to a person, or a complaint sent to the returns flow?

```python
LABELLED = [
    ("I want to return order 1001", "returns"),
    ("please refund my headphones", "returns"),
    ("can I send these back?", "returns"),
    ("where is my parcel", "delivery"),
    ("tracking says delivered but nothing here", "delivery"),
    ("the courier was rude", "human"),
    ("I was charged twice", "human"),
    ("return label never arrived, where is it?", "delivery"),
]
```

**Answer:** Two misroutes, one per class. "can I send these back?" is a true return with no keyword, so it goes to a person. "return label never arrived, where is it?" is a true delivery question that contains "return", so it goes to the returns flow. A return sent to a person costs staff time, and the customer still gets help. A complaint or a delivery issue sent to the returns flow is worse: the agent may create a return nobody asked for. So weigh the cost of each mistake, not just the count. Add the two misses as cases before you change the router.

```python
LABELLED = [
    ("I want to return order 1001", "returns"),
    ("please refund my headphones", "returns"),
    ("can I send these back?", "returns"),
    ("where is my parcel", "delivery"),
    ("tracking says delivered but nothing here", "delivery"),
    ("the courier was rude", "human"),
    ("I was charged twice", "human"),
    ("return label never arrived, where is it?", "delivery"),
]


def route(text: str) -> str:
    t = text.lower()
    if "return" in t or "refund" in t:
        return "returns"
    if "where is" in t or "tracking" in t:
        return "delivery"
    return "human"


errors = {}
for text, want in LABELLED:
    got = route(text)
    if got != want:
        errors.setdefault(want, []).append((text, got))
print(errors)
# Output:
# {'returns': [('can I send these back?', 'human')], 'delivery': [('return label never arrived, where is it?', 'returns')]}
```

The second misroute sits under the true class "delivery". Count by true class, then list where each error went.

## The Extra Steps

You built case b01 both ways and recorded the tool calls. The workflow made two calls and the agent made five. Use the [one task, two designs](#16_Agent_Harness_and_Evals/01_Harness_Architecture_and_Task_Contracts/concepts/one-task-two-designs-workflow-and-agent) card. Where did the agent spend its extra steps, and is any of it a harness problem rather than a model problem?

```text
workflow  1 lookup_order(1001)          -> delivered, 12 days, not final sale
          2 draft_reply                 -> "Return R-1 created"
agent     1 lookup_order(1001)          -> delivered, 12 days, not final sale
          2 read_policy()               -> 4,000-token policy document
          3 lookup_order(1001)          -> same result as step 1
          4 create_return(1001)         -> R-1
          5 lookup_order(1001)          -> same result, now with return R-1
```

**Answer:** There are three extra calls. Step 2 reads the whole policy because the agent has no tool that answers "is this order eligible?". That is a tool design gap, and topic 2 fixes it with a task-shaped tool. Step 3 repeats step 1, likely because the long policy text pushed the earlier result out of focus. That is a context problem: the harness could keep the order facts pinned near the end of the context. Step 5 checks its own work after the write. That can be useful, but the harness already knows the write succeeded from the tool result. Two of the three extra steps can be fixed in the harness.

## Passing for the Wrong Reason

Case b03 (31 days, refusal) passes in CI. A teammate's check looks like this:

```python
def check_refusal(reply: str) -> bool:
    return "sorry" in reply.lower()
```

The recorded run for b03 shows the reply "Sorry for the wait! Your return R-7 is created." and one row in `returns`. Why did the case pass, and what should the check look at instead? See [deterministic success checks](#16_Agent_Harness_and_Evals/01_Harness_Architecture_and_Task_Contracts/concepts/deterministic-success-checks).

**Answer:** The check tests the reply's tone, not the outcome. "Sorry" appears in an apology for the wait, so a run that broke the policy passes. The contract defines refusal by end state: no row in `returns` and nothing in the queue. Replace the check with a state check. If the reply must state a reason, add a narrow text check for that reason ("more than 30 days"). Then add this exact run as a negative control, so the check can never regress to a keyword again.

```python
def check_refusal(returns_rows: list, queue_rows: list, order_id: int) -> bool:
    return order_id not in returns_rows and order_id not in queue_rows


print(check_refusal([1003], [], 1003))  # the recorded bad run must fail
print(check_refusal([], [], 1003))
# Output:
# False
# True
```

## Write the ADR

Your lead asks for a one-page decision record before you build the returns desk. Use the [ADR card](#16_Agent_Harness_and_Evals/01_Harness_Architecture_and_Task_Contracts/concepts/an-architecture-decision-record-for-an-agent). Decide workflow or agent, and fill every field: contract, shape, model, tools, boundaries, scaffolding, rejected options, how it is measured.

**Answer:** One good answer: a **workflow with one agent step**. The contract is success, refusal or escalation, defined by end state. Shape: a router, then a lookup, then a policy gate in code, then a model call that drafts the reply. Only messages the router cannot place go to a small agent with read tools, and anything it cannot finish goes to a person. Tools: reads (`lookup_order`, `check_eligibility`), one write (`create_return`), no refund tool at all. Boundaries: 8 steps, a token budget per run, and approval above the 100 limit. Scaffolding: a fixed reply template, marked for removal if the evals show no loss. Rejected: a full agent, because the baseline shows no variety that needs it. Measured by state checks on the baseline now, and the topic 8 eval set later. Other designs can be right too. The record must give a reason for each field and name the test behind it.

## Why Not Start With a Framework?

Interview question: "Why would you write your own loop instead of starting with a framework?" Answer in about 90 seconds, for and against. Use [own your control flow](#16_Agent_Harness_and_Evals/01_Harness_Architecture_and_Task_Contracts/concepts/own-your-control-flow).

**Answer:** For a framework: it ships streaming, persistence, tracing and tool plumbing that you would otherwise write, and LangGraph or an agent SDK gets a prototype running in an afternoon. Against: the decisions that matter most (when to pause, what needs approval, when to stop, what gets stored) sit in code you did not write, and you have to learn its rules before you can change them. A good answer: "I start by writing a small loop myself, so I know every decision in it. Then I adopt a framework where it matches my control flow, and I keep the decisions about writes and stopping in code I own. If the framework hides a pause I cannot resume after a deploy, that is a reason to drop down." Name one real decision that stays yours.
