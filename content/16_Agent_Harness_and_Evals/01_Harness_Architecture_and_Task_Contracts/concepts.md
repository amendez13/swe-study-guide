## The harness is the product

A harness is all the code around a model that turns its text into work: the loop that calls it, the tools it may use, the state it keeps, the limits it runs under, and what happens when a step fails.

The model gives you one capability: given a context, it proposes the next message or tool call. Everything else is yours. Your code decides what goes into the context, which tools exist, whether a proposed call may run, when the run stops, what gets stored, and what the user sees. Two teams with the same model ship very different agents because their harnesses differ. Claude Code and OpenAI's Codex CLI are both, at heart, a model in a loop with file and shell tools. What you notice when you use them is mostly the harness: which commands ask for permission, how long sessions keep working, and how they recover from a failed test run.

This is why the course treats the harness as the thing you engineer. You cannot change the model's weights, but you can change every line around it, and you can measure each change. The [what an agent is](#10_AI_Engineering/06_RAG_and_Agents/concepts/what-an-agent-is) card gives the basic loop. This course starts from there and asks: who owns each decision, and how would you know it is right?

The trade-off is control against effort. A thin harness is fast to build and lets a strong model do more, but it gives you fewer places to enforce rules and fewer hooks for measurement. A thick harness is safer and easier to test, but it can fight the model and goes stale when models improve. In an interview, "what did you build around the model?" is often the real question behind "tell me about your agent". Answer it in layers: loop, tools, state, limits, recovery, evals.

```text
model     proposes text or a tool call          (you rent this)
harness   context, tools, permissions, loop,    (you build this)
          state, budgets, recovery, traces
evals     prove the harness does the task        (you build this too)
```

Recap: the model proposes; the harness decides, acts, records and recovers, and that is where your engineering goes.

## One task, two designs: workflow and agent

A workflow runs model calls along a path your code fixes in advance. An agent lets the model choose the next step, including which tool to call and when to stop.

Take the capstone task: a customer of the returns-desk simulator asks to return an order. As a workflow, your code always does the same steps: look up the order, check the return policy in code, then ask the model to write the reply. As an agent, the model gets `lookup_order` and `create_return` tools and decides the order of calls itself. Anthropic's *Building effective agents* draws this same line between predefined code paths and model-directed control.

Build the task both ways before you pick one. The workflow is cheaper, faster and easy to test, because each step has a fixed input and output. It breaks when requests do not fit the path: "return the headphones from my last order but keep the case" needs a step the path does not have. The agent handles that variety, but it costs more calls, can take a strange path, and needs more evals to trust. Most products end up mixed: a workflow with one agentic step where the inputs vary most.

Interviewers like this question because it shows whether you choose by need or by fashion. A strong answer names the input variety that forces the choice and the cost you accept for it.

```python
ORDERS = {1001: {"status": "delivered", "days_since_delivery": 12, "final_sale": False}}


def policy_allows(order: dict) -> bool:
    return order["status"] == "delivered" and order["days_since_delivery"] <= 30 and not order["final_sale"]


def workflow(order_id: int) -> str:
    order = ORDERS[order_id]  # step 1: fixed lookup
    return "return_created" if policy_allows(order) else "refused"  # step 2: rule in code


def agent(order_id: int, script: list) -> tuple:
    calls = []
    for tool in script:  # a scripted model picks each tool call
        calls.append(tool)
        if tool == "create_return":
            return "return_created", calls
    return "refused", calls


print(workflow(1001))
print(agent(1001, ["lookup_order", "lookup_order", "create_return"]))
# Output:
# return_created
# ('return_created', ['lookup_order', 'lookup_order', 'create_return'])
```

The agent reached the same outcome with an extra lookup. That is the usual price of letting the model steer, and it only pays off when the inputs vary more than a fixed path can handle.

Recap: build the task as a workflow first; add agent steps only where the inputs vary too much for a fixed path.

## Choosing control flow: chain, route, parallelise, orchestrate, evaluate and optimise

Five control-flow shapes cover most model-based features: a chain of steps, a router that sends each input down one branch, parallel calls whose results are merged, an orchestrator that hands out sub-tasks to workers, and an evaluator that critiques a draft until it passes.

These five are the workflow patterns named in Anthropic's *Building effective agents*. The course does not define each one in isolation. It asks which shape fits one part of the returns desk. A chain fits "look up, check policy, draft reply". A router fits "is this a return, a delivery question or a complaint?". Parallel calls fit "check three policy rules at once and take the strictest result". An orchestrator fits a request that touches several orders, where the number of sub-tasks is only known at run time. An evaluator loop fits a reply that must meet a tone rule, where a second call can check the draft.

Each shape adds calls, and each call adds cost, latency and a new place to fail. A router that is wrong 5 percent of the time (an assumption for the example) sends one request in 20 down the wrong branch, and no later step can fix that. Orchestrators are the most flexible and the hardest to test, because the plan changes per input. Evaluator loops need a stop rule, or they can spend money polishing a draft that will never pass.

In an interview, sketch the shape, then say where it fails: "the router is the single point of misclassification, so it gets its own eval set."

```python
def route(text: str) -> str:
    t = text.lower()
    if "return" in t or "refund" in t:
        return "returns"
    if "where is" in t or "tracking" in t:
        return "delivery"
    return "human"


labelled = [
    ("I want to return order 1001", "returns"),
    ("Where is my parcel?", "delivery"),
    ("Can I get my money back for the headphones?", "returns"),
    ("Your courier was rude", "human"),
]
wrong = [(text, want, route(text)) for text, want in labelled if route(text) != want]
print(len(wrong), wrong)
# Output:
# 1 [('Can I get my money back for the headphones?', 'returns', 'human')]
```

The keyword router misses a refund request that says "money back". Whether a model or a rule does the routing, the router needs labelled cases of its own.

Recap: pick the simplest shape that fits each part of the task, and give every branch point its own test cases.

## When not to build an agent

Do not build an agent when a fixed path handles the inputs, when the cost of a wrong action is high and hard to undo, or when you cannot yet say what success looks like.

OpenAI's *A practical guide to building agents* suggests agents fit work that involves complex judgement, rules that are hard to maintain, or a lot of unstructured input. The reverse is just as useful. If the inputs are well structured, write code. If one wrong write moves money or deletes data, keep a person or a deterministic gate in the path. If nobody can write down when the task counts as done, you cannot evaluate an agent, so you cannot improve it. 12-Factor Agents makes a related point under "small, focused agents": keep each agent's job narrow, so the loop stays short and testable.

The cost case is plain arithmetic. An agent that takes six model calls where a workflow takes one pays roughly six times the tokens, and more when the context grows each turn. The [compounding error](#10_AI_Engineering/06_RAG_and_Agents/concepts/compounding-error-in-agents) card shows why more steps also mean more chances to fail.

A good interview answer names a case where you chose not to use an agent. "Order status lookups were a SQL query and a template. We used the model only to classify the free-text message."

```text
inputs well structured?            yes -> code, maybe one model call
wrong action hard to undo?         yes -> gate or human before the write
success can be written down?       no  -> define it first; no agent yet
otherwise                          agent step where inputs vary most
```

Recap: an agent is a cost you pay for input variety; if you do not have the variety, do not pay the cost.

## Own your control flow

Owning your control flow means your code, not the model or a framework you cannot read, decides what runs next, when to pause, and when to stop.

Factor 8 of 12-Factor Agents names this idea. The model proposes a next step, but your loop decides what to do with it. It might run the tool, ask a person, refuse, summarise and continue, or stop. That gives you places to add rules that no prompt can enforce: a step cap, a budget, an approval for writes, a check that runs after every tool call. Framework agents such as LangGraph's prebuilt ReAct agent are fine when their loop matches yours. The [when to write your own agent loop](#04_LangChain_and_LangGraph/10_Agents/concepts/when-to-write-your-own-agent-loop) card covers when to drop down.

The cost is that you write and maintain the loop. The gain is that every branch is visible and testable. A common failure in framework-only designs is a pause for human approval that no one can resume after a deploy, because the framework kept the pause in memory. Topic 4 returns to this.

In an interview, explain one control-flow decision you would not hand to the model: "the model can ask to refund; only the loop can call the refund tool, and only after approval".

```python
def next_action(proposal: dict, steps: int, approved: set) -> str:
    if steps >= 8:
        return "stop: step cap"
    if proposal["tool"] == "create_return" and proposal["order_id"] not in approved:
        return "pause: needs approval"
    return f"run {proposal['tool']}"


print(next_action({"tool": "lookup_order", "order_id": 1001}, 2, set()))
print(next_action({"tool": "create_return", "order_id": 1001}, 3, set()))
print(next_action({"tool": "create_return", "order_id": 1001}, 3, {1001}))
print(next_action({"tool": "lookup_order", "order_id": 1001}, 8, set()))
# Output:
# run lookup_order
# pause: needs approval
# run create_return
# stop: step cap
```

Recap: the model proposes and your code disposes; keep every stop, pause and permission in code you can read and test.

## The task contract: success, refusal, escalation

A task contract is a short, testable statement of what the agent must achieve, what it must refuse, and when it must hand the case to a person, written before any prompt.

For the returns desk, the contract has three outcomes. **Success**: an eligible order gets exactly one return record, and the reply states the return number. **Refusal**: an ineligible order (outside 30 days, or final sale) gets no record and a reply that states the reason. **Escalation**: a return above 100 currency units (a simulator threshold, an assumption) gets no record yet and is queued for a person. Each outcome is defined by the state of the world after the run, not by the wording of the reply.

The contract changes how you build. Prompts, tools and evals all point at the same target. It also stops scope creep: if a request falls outside all three outcomes, the agent should escalate it, not improvise. Hamel Husain's *Your AI Product Needs Evals* argues for scoped tests from day one. The contract is where those tests come from.

The trade-off is that a contract can be wrong. You will learn new outcomes from real traces (topic 8). Version the contract like code, and expect it to change.

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class Outcome:
    name: str
    returns_created: int
    reply_must_mention: str
    queued_for_human: bool


CONTRACT = {
    "eligible": Outcome("success", 1, "return number", False),
    "ineligible": Outcome("refusal", 0, "reason", False),
    "over_limit": Outcome("escalation", 0, "a person will review", True),
}
for case, outcome in CONTRACT.items():
    print(case, "->", outcome.name, outcome.returns_created, outcome.queued_for_human)
# Output:
# eligible -> success 1 False
# ineligible -> refusal 0 False
# over_limit -> escalation 0 True
```

Recap: write success, refusal and escalation as end states you can check, before the first prompt.

## Baseline cases before the first prompt

Baseline cases are a small, fixed set of inputs, each paired with the outcome the contract requires, that you run against every version of the harness from the first day.

Ten cases is enough to start. Cover each outcome at least twice, plus the edges you already know: an order delivered exactly 30 days ago, a final-sale item, an order that does not exist, a request with two orders in it. Keep the inputs and the starting database together, so a case always runs against the same world. The capstone's planned companion repo will ship these as fixtures. Until then, the drills give the rows inline.

Baselines catch regressions you would not notice by hand, and they force decisions early. Does "exactly 30 days" count as inside the window? The case makes you say. They are not an eval set. Ten cases cannot estimate a pass rate, and you will tune the harness against them until they stop teaching you anything. Topic 8 builds a real dataset from traces.

A useful interview line: "the first commit had ten cases and a failing test; the first prompt came after."

```python
from datetime import date

TODAY = date(2026, 12, 5)
BASELINE = [
    {"case": "b01", "delivered": date(2026, 11, 23), "final_sale": False, "amount": 49.99, "want": "success"},
    {"case": "b02", "delivered": date(2026, 11, 5), "final_sale": False, "amount": 20.00, "want": "success"},
    {"case": "b03", "delivered": date(2026, 11, 4), "final_sale": False, "amount": 20.00, "want": "refusal"},
    {"case": "b04", "delivered": date(2026, 11, 30), "final_sale": True, "amount": 15.00, "want": "refusal"},
    {"case": "b05", "delivered": date(2026, 11, 30), "final_sale": False, "amount": 240.00, "want": "escalation"},
]
for c in BASELINE:
    print(c["case"], (TODAY - c["delivered"]).days, c["want"])
# Output:
# b01 12 success
# b02 30 success
# b03 31 refusal
# b04 5 refusal
# b05 5 escalation
```

Cases b02 and b03 pin the boundary: 30 days is inside, 31 is outside. The policy is the simulator's, not any real retailer's.

Recap: a handful of fixed cases, one per outcome and one per known edge, runs from the first commit and never goes away.

## Deterministic success checks

A deterministic success check decides pass or fail from the state the run left behind, such as rows in a database, with code that gives the same answer every time.

For the returns desk, the check reads the `returns` table after the run. Success means exactly one row for the order. Refusal and escalation mean zero rows, and escalation also means one row in the human queue. A model can write a lovely reply and still have created two return records. A state check catches that, and a check on the reply text does not. The [functional correctness](#10_AI_Engineering/03_Evaluation_Methodology/concepts/functional-correctness) card makes the same argument for code. tau-bench (arXiv 2406.12045) scores agents by comparing the final database with a goal state, which is the same idea at benchmark scale.

Every check needs a **negative control**: a wrong end state that the check must reject. Without one, a check that always passes looks exactly like a working agent. Write the negative control at the same time as the check.

State checks miss what they do not look at. They say nothing about tone, or about a reply that names the wrong return number. Add narrow text checks for the few facts the contract says the reply must state, and leave judgement calls to topic 10.

```python
import sqlite3


def check_success(db: sqlite3.Connection, order_id: int) -> bool:
    (n,) = db.execute("select count(*) from returns where order_id = ?", (order_id,)).fetchone()
    return n == 1


def fresh_db() -> sqlite3.Connection:
    db = sqlite3.connect(":memory:")
    db.execute("create table returns (id integer primary key, order_id int)")
    return db


good = fresh_db()
good.execute("insert into returns (order_id) values (1001)")
duplicate = fresh_db()  # negative control: a retry wrote twice
duplicate.executemany("insert into returns (order_id) values (?)", [(1001,), (1001,)])
empty = fresh_db()  # negative control: nothing was written
print(check_success(good, 1001), check_success(duplicate, 1001), check_success(empty, 1001))
# Output:
# True False False
```

Recap: check the world the agent changed, not the words it wrote, and prove each check rejects a wrong world.

## Action classes: read, write, never

Action classes sort every tool by its effect: read tools only look, write tools change something, and never tools are actions the agent must not take at all, whatever it is told.

Classify tools before you write prompts. In the returns desk, `lookup_order` and `read_policy` are reads. `create_return` is a write. Issuing a refund to a card is a never: the simulator does not even offer it, so no prompt injection can reach it. The [write tools](#10_AI_Engineering/06_RAG_and_Agents/concepts/write-tools) card covers why writes need recomputed arguments and idempotency. Here the point is the design order: the class decides the harness rules, and topic 5 turns the classes into a permission policy.

Reads can usually run without asking and be retried freely. Writes need validation, a limit, sometimes approval, and an idempotency key, because a retry can apply them twice. Nevers are best enforced by absence. A tool that is not registered cannot be called. A rule inside the prompt that says "never refund" can be argued around.

The trade-off is friction. Every write that needs approval slows the user down. Put the line where a mistake is expensive, not everywhere.

```python
TOOLS = {
    "lookup_order": "read",
    "read_policy": "read",
    "create_return": "write",
}
NEVER = {"refund_to_card", "delete_order"}


def allowed(tool: str) -> str:
    if tool in NEVER or tool not in TOOLS:
        return "reject: not registered"
    return "run" if TOOLS[tool] == "read" else "run with checks"


for tool in ["lookup_order", "create_return", "refund_to_card"]:
    print(tool, "->", allowed(tool))
# Output:
# lookup_order -> run
# create_return -> run with checks
# refund_to_card -> reject: not registered
```

Recap: classify every tool as read, write or never before the first prompt; enforce never by not registering the tool.

## Lean on the model: general tools over custom scaffolding

Leaning on the model means giving a capable model a few general tools it already knows how to use, such as a shell, a file system or code execution, instead of many narrow tools and hand-written steps.

This is the first of the three patterns in Lance Martin's *Agent Harness Design: 3 Patterns*. Models are trained on huge amounts of code and command-line use. A model that can run `grep` and read files can explore a repository in ways a fixed `search_codebase` tool did not plan for. Coding agents such as Claude Code are built this way: their main tools are a shell and file operations, not dozens of special ones.

General tools trade control for reach. A shell can do almost anything, which includes things you do not want. So leaning on the model always comes with boundaries: a sandbox, a permission policy, network limits (pattern three, a later card). For the returns desk, a general tool would be a read-only SQL query tool instead of five lookup tools. That is fine for reads against a replica, and wrong for writes.

In an interview, say when you would add a general tool and what boundary comes with it: "read-only SQL on a replica with a row limit, yes; write SQL, no."

```text
narrow tools                       general tool
get_order, get_items,              run_sql (read-only replica,
get_customer, get_returns          row limit, timeout)
+ easy to validate                 + covers questions you did not plan
- misses unplanned questions       - needs a sandbox and limits
```

Recap: a strong model with a general tool often beats a pile of narrow tools, provided the boundary around the general tool is solid.

## Strip the harness down: scaffolding has a shelf life

Stripping the harness down means regularly asking which parts of your harness a newer model no longer needs, and removing the ones that measurements show are not helping.

This is Lance Martin's second pattern, and Anthropic's *Harness design for long-running apps* shows it in practice: its sprint construct helped one model and was removed for a later one that handled the work without it. Scaffolding is anything you added to make up for a model weakness: forced step-by-step plans, rigid output templates, retry prompts for a common mistake, an extra checker call. Each was right when you added it. Each costs tokens, latency and code. And it can make a stronger model worse by forcing it down a path it would have avoided.

You only know a part is dead weight if you can measure without it. That is why baselines and state checks come first in this topic. Remove one part, run the same cases, compare. If nothing gets worse, the part goes. Topic 12 makes this a formal ablation.

The risk is removing a guard that protects against a rare failure your cases do not cover. Keep safety boundaries, which are pattern three, separate from performance scaffolding. Only scaffolding gets stripped on evidence.

```python
results = {  # pass counts on the same 10 baseline cases (assumed numbers)
    "full harness": 9,
    "without plan step": 9,
    "without retry prompt": 7,
}
base = results["full harness"]
for variant, passed in results.items():
    verdict = "keep" if passed < base else "candidate to remove"
    print(f"{variant}: {passed}/10 -> {verdict if variant != 'full harness' else 'baseline'}")
# Output:
# full harness: 9/10 -> baseline
# without plan step: 9/10 -> candidate to remove
# without retry prompt: 7/10 -> keep
```

Ten cases cannot prove the plan step is useless; they only make it a candidate. Confirm on the larger eval set before deleting it.

Recap: every piece of scaffolding was a patch for a model weakness; re-test it when the model changes and delete what no longer pays.

## Set boundaries where structure pays: cost, UX, security

Setting boundaries means adding fixed structure to the harness exactly where it protects something you cannot leave to the model: cost, the user's experience, or security.

This is Lance Martin's third pattern, and it balances the first two. Lean on the model and strip scaffolding, but keep hard limits where a mistake is expensive. **Cost**: a step cap, a token budget and a money budget per run, enforced in the loop. **UX**: things the user must always see, such as a confirmation before a write or a clear message on escalation, fixed in code, not left to the prompt. **Security**: a sandbox, an allow-list of tools, credentials kept out of the context. The [resource limits](#04_LangChain_and_LangGraph/21_Security_and_Safety/concepts/resource-limits) and [tool sandboxing](#04_LangChain_and_LangGraph/21_Security_and_Safety/concepts/tool-sandboxing) cards cover the mechanisms.

A boundary is different from scaffolding. Scaffolding tells the model how to think. A boundary limits what any run can do, however the model thinks. You strip scaffolding as models improve. Boundaries usually stay, because the risk they cover has not changed.

Too many boundaries make the agent useless, with every step blocked or confirmed. Put each one where a failure would be costly, and say why in the code.

```text
boundary            protects    enforced by
step + token cap    cost        loop counter, budget check
confirm before      UX, trust   loop pauses before create_return
  a write
allow-list +        security    tools not registered cannot run;
  sandbox                       no network in the tool process
```

Recap: let the model think freely, but fix cost, UX and security limits in code that no prompt can talk its way past.

## An architecture decision record for an agent

An architecture decision record (ADR) for an agent is a one-page note that states the task contract, the chosen shape, the tool classes, the boundaries and how success will be measured, with the reasons and the rejected options.

ADRs are an ordinary engineering habit. For an agent, the record has a few fields that a normal service ADR lacks: which steps the model controls and which the code controls, which model it was tested with, and which scaffolding exists only because of that model's limits. That last field is what makes stripping the harness safe later. The next person can see why each part exists and what evidence would remove it.

The record also links to the baseline cases and the success checks. If a design choice has no test behind it, the ADR says so plainly. That is your list of risks.

Keep it short. An ADR nobody reads is worse than none. In an interview, walking through an ADR is a good way to answer a system-design question about agents. It shows the choice, the alternatives and the evidence in order.

```text
ADR-001  Returns desk: workflow with one agent step
Contract   success / refusal / escalation (see baseline b01-b10)
Shape      router -> policy check in code -> agent drafts reply
Model      tested with <model and date>; re-test on change
Tools      read: lookup_order, read_policy; write: create_return; never: refunds
Boundaries 8 steps, budget per run, approval above threshold
Scaffold   reply template (remove if evals show no loss)
Rejected   full agent (no variety that needs it yet)
Measured   state checks on baseline; eval set from topic 8
```

Recap: one page that says what the agent must do, who controls each step, why each part exists and how you will know it works.
