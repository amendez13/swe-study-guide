# Agent Loop and Tool Contracts — Drills

Practice for the loop, the adapter and the tools. Each card is one exercise: commit to an answer, then check it. The returns desk is a simulator. Its orders, prices and token counts are assumptions for the arithmetic. Every drill gives its data inline; the planned companion repo will ship the same responses as fixtures once it exists. Snippets use Python 3 and the standard library, run in memory and need no cleanup. One drill is *live*: it can call a real model under a spending cap, and it has a recorded fallback so you can finish it with no API key.

## A Loop That Stops

Build the loop from [the loop, written by hand](#16_Agent_Harness_and_Evals/02_Agent_Loop_and_Tool_Contracts/concepts/the-loop-written-by-hand) with a scripted model and one `lookup_order` tool. Then give it a script that never stops asking for tools.

Your loop must do two things: return one result per tool call id, and stop with a named status when it hits the step cap. What status and how many model calls do you expect for each script?

```python
FINISHES = [("tool_use", "t1"), ("end_turn", None)]
NEVER_STOPS = [("tool_use", f"t{i}") for i in range(100)]
```

**Answer:** The first script ends with `done` after 2 model calls. The second hits the cap of 5 and ends with `stopped_step_cap` after 5 calls. The assertion inside the loop checks pairing on every step, so a wrong result id would fail loudly instead of reaching the model. A loop with no cap would run all 100 scripted turns, and with a real model it would run until the money ran out.

```python
def run(script: list, max_steps: int = 5) -> tuple:
    calls = 0
    for _ in range(max_steps):
        stop, call_id = script[calls]
        calls += 1
        if stop != "tool_use":
            return "done", calls
        results = [{"tool_use_id": call_id, "content": "delivered"}]
        assert [r["tool_use_id"] for r in results] == [call_id], "pairing broken"
    return "stopped_step_cap", calls


print(run([("tool_use", "t1"), ("end_turn", None)]))
print(run([("tool_use", f"t{i}") for i in range(100)]))
# Output:
# ('done', 2)
# ('stopped_step_cap', 5)
```

## Adapter Contract Suite

Write the contract suite from [contract tests with recorded fixtures](#16_Agent_Harness_and_Evals/02_Agent_Loop_and_Tool_Contracts/concepts/contract-tests-with-recorded-fixtures). The adapter must turn each provider response into `(stop, calls, errors)`. Four recorded responses (Anthropic-shaped) are below: a normal reply, a call to a tool that does not exist, two tool calls, and a reply cut off by the token limit.

What should the adapter return for each, and which one must never reach the tool runner?

```python
KNOWN_TOOLS = {"lookup_order", "check_eligibility"}
RECORDED = {
    "normal": {"stop_reason": "end_turn", "content": [{"type": "text", "text": "Done."}]},
    "unknown tool": {"stop_reason": "tool_use", "content": [{"type": "tool_use", "id": "a", "name": "get_order", "input": {"order_id": 1}}]},
    "two tools": {"stop_reason": "tool_use", "content": [
        {"type": "tool_use", "id": "a", "name": "lookup_order", "input": {"order_id": 1001}},
        {"type": "tool_use", "id": "b", "name": "lookup_order", "input": {"order_id": 1002}}]},
    "cut off": {"stop_reason": "max_tokens", "content": [{"type": "tool_use", "id": "c", "name": "lookup_order", "input": {}}]},
}
```

**Answer:** "normal" is `done` with no calls. "unknown tool" is `tool` with an error for call `a`; the loop sends that error back as a tool result, so the model can pick a real tool. "two tools" is `tool` with two calls and no errors. "cut off" is `truncated`, and its tool call must never run: the arguments are incomplete (here the order id is missing). The loop retries with a larger token limit, or fails. Run the same suite on every adapter you write. That is how you check that two providers behave the same through your contract.

```python
KNOWN_TOOLS = {"lookup_order", "check_eligibility"}
RECORDED = {
    "normal": {"stop_reason": "end_turn", "content": [{"type": "text", "text": "Done."}]},
    "unknown tool": {"stop_reason": "tool_use", "content": [{"type": "tool_use", "id": "a", "name": "get_order", "input": {"order_id": 1}}]},
    "two tools": {"stop_reason": "tool_use", "content": [
        {"type": "tool_use", "id": "a", "name": "lookup_order", "input": {"order_id": 1001}},
        {"type": "tool_use", "id": "b", "name": "lookup_order", "input": {"order_id": 1002}}]},
    "cut off": {"stop_reason": "max_tokens", "content": [{"type": "tool_use", "id": "c", "name": "lookup_order", "input": {}}]},
}


def adapt(resp: dict) -> tuple:
    stop = {"end_turn": "done", "tool_use": "tool", "max_tokens": "truncated"}.get(resp["stop_reason"], "unknown")
    if stop == "truncated":
        return stop, [], ["cut off: do not run"]
    calls = [b for b in resp["content"] if b["type"] == "tool_use"]
    errors = [f"{b['id']}: unknown tool {b['name']}" for b in calls if b["name"] not in KNOWN_TOOLS]
    return stop, [b["id"] for b in calls], errors


for name, resp in RECORDED.items():
    print(name, adapt(resp))
# Output:
# normal ('done', [], [])
# unknown tool ('tool', ['a'], ['a: unknown tool get_order'])
# two tools ('tool', ['a', 'b'], [])
# cut off ('truncated', [], ['cut off: do not run'])
```

## Trip Every Budget

Add the four budgets from [budgets](#16_Agent_Harness_and_Evals/02_Agent_Loop_and_Tool_Contracts/concepts/budgets-turns-tokens-wall-clock-money) to the loop: 8 turns, 60,000 tokens, 120 seconds and US$0.50 per run. Below are three recorded runs as lists of per-turn usage. Prices are assumptions: US$3 per million input tokens and US$15 per million output tokens.

Which budget trips first in each run, and on which turn?

```python
RUNS = {  # per turn: (input tokens, output tokens, seconds)
    "looping": [(2_000, 100, 2)] * 12,
    "growing context": [(12_000 * t, 400, 3) for t in range(1, 6)],
    "slow tool": [(3_000, 200, 50)] * 4,
}
```

**Answer:** "looping" trips the turn cap on turn 9: each turn is cheap, but there are too many. "growing context" trips tokens on turn 3: 12,400 + 24,400 + 36,400 = 73,200 tokens. Its money stays at about US$0.23, so the token cap fires first. "slow tool" trips wall clock on turn 3, at 150 seconds. Each budget catches a failure the others miss, which is why the loop checks all four before every call. Each trip should end the run with its own status and event.

```python
RUNS = {
    "looping": [(2_000, 100, 2)] * 12,
    "growing context": [(12_000 * t, 400, 3) for t in range(1, 6)],
    "slow tool": [(3_000, 200, 50)] * 4,
}
CAPS = {"turns": 8, "tokens": 60_000, "seconds": 120, "usd": 0.50}


def first_trip(turns: list) -> str:
    used = {"turns": 0, "tokens": 0, "seconds": 0, "usd": 0.0}
    for n, (i, o, sec) in enumerate(turns, 1):
        used["turns"] += 1
        used["tokens"] += i + o
        used["seconds"] += sec
        used["usd"] += i / 1e6 * 3 + o / 1e6 * 15
        for name, cap in CAPS.items():
            if used[name] > cap:
                return f"{name} on turn {n} (usd so far {used['usd']:.2f})"
    return "no trip"


for name, turns in RUNS.items():
    print(name, "->", first_trip(turns))
# Output:
# looping -> turns on turn 9 (usd so far 0.07)
# growing context -> tokens on turn 3 (usd so far 0.23)
# slow tool -> seconds on turn 3 (usd so far 0.04)
```

## Better Descriptions, Measured

*Live drill. Spending cap: US$2 per drill run and at most 40 model requests. If no API key is set, use the recorded fallback below; you do not need a key to finish the course.*

Two tool descriptions in the returns desk are vague: `lookup_order` says "Gets order info", and `check_eligibility` says "Checks order". Rewrite both, following [names, descriptions and argument schemas](#16_Agent_Harness_and_Evals/02_Agent_Loop_and_Tool_Contracts/concepts/names-descriptions-and-argument-schemas). Then measure tool choice on 20 labelled prompts before and after, as in [measuring tool usability](#16_Agent_Harness_and_Evals/02_Agent_Loop_and_Tool_Contracts/concepts/measuring-tool-usability). Live, that is 40 requests: one per prompt per version.

The recorded fallback below is the first tool each version chose on each prompt. It was written for this drill as an illustration, not captured from a provider. What changed, and is the improvement big enough to trust?

```python
LABELS = ["check_eligibility"] * 10 + ["lookup_order"] * 10
BEFORE = ["lookup_order"] * 6 + ["check_eligibility"] * 4 + ["lookup_order"] * 9 + ["check_eligibility"]
AFTER = ["check_eligibility"] * 9 + ["lookup_order"] + ["lookup_order"] * 8 + ["check_eligibility"] * 2
```

**Answer:** Accuracy goes from 0.65 to 0.85. On the eligibility prompts it rises from 4 of 10 to 9 of 10. On the lookup prompts it *drops* from 9 of 10 to 8 of 10, because the new eligibility description now attracts plain status questions. Six prompts got fixed and two got broken. With 20 prompts and one run each, the per-prompt diff is the useful output, and the headline difference is too noisy to report as a win. Look at the two regressions, adjust, and rerun on the same set. A sample live call is shown after the scoring code. It was not run, and its SDK call needs a version check (5 Dec 2026).

```python
LABELS = ["check_eligibility"] * 10 + ["lookup_order"] * 10
BEFORE = ["lookup_order"] * 6 + ["check_eligibility"] * 4 + ["lookup_order"] * 9 + ["check_eligibility"]
AFTER = ["check_eligibility"] * 9 + ["lookup_order"] + ["lookup_order"] * 8 + ["check_eligibility"] * 2


def acc(choices: list) -> float:
    return sum(c == w for c, w in zip(choices, LABELS)) / len(LABELS)


fixed = sum(b != w and a == w for b, a, w in zip(BEFORE, AFTER, LABELS))
broken = sum(b == w and a != w for b, a, w in zip(BEFORE, AFTER, LABELS))
print(acc(BEFORE), acc(AFTER), "fixed", fixed, "broken", broken)
# Output:
# 0.65 0.85 fixed 6 broken 2
```

```python
# not run: live call shape; needs ANTHROPIC_API_KEY and a version check (5 Dec 2026)
import anthropic

client = anthropic.Anthropic()
resp = client.messages.create(model="claude-sonnet-5-5", max_tokens=200, tools=TOOLS, messages=[{"role": "user", "content": prompt}])
first_tool = next((b.name for b in resp.content if b.type == "tool_use"), None)
```

## The Loop That Never Ends

A run on the returns desk hit the 8-turn cap. Its event log is below. The model asked for the same lookup over and over. Using [pairing tool calls with results](#16_Agent_Harness_and_Evals/02_Agent_Loop_and_Tool_Contracts/concepts/pairing-tool-calls-with-results-including-parallel-calls), find the harness bug that made it loop.

```text
1 model   tool_use  id=t1 lookup_order(1001)   id=t2 check_eligibility(1001)
2 harness tool_result id=t1  {"status": "delivered"}
3 model   tool_use  id=t3 check_eligibility(1001)
4 harness tool_result id=t1  {"status": "delivered"}
5 model   tool_use  id=t4 check_eligibility(1001)
6 harness tool_result id=t1  {"status": "delivered"}
...
```

**Answer:** The harness returns only one result per turn, and always with id `t1`. In turn 1 the model asked for two tools, but the result for `t2` was dropped. With Anthropic's API, a missing result is a 400 error, so a "lenient" adapter or a mock may have hidden it. From turn 3 on, the harness keeps sending `t1`'s result back no matter what was asked, so the model never sees an eligibility answer and keeps asking. This looks like a model that will not stop, but it is a harness bug. The fix is a pairing check before every call: the set of result ids must equal the set of call ids. A test with the scripted model asking for two tools in one turn would have caught it on day one.

## A Wall of Orders

In a recorded run, the agent called `list_orders()` for a customer and got all 300 orders back as JSON. That is about 23,000 tokens (an estimate: 4 characters per token). On the next turn it said order 1002 was "shipped" when it was delivered. Use [tool output size](#16_Agent_Harness_and_Evals/02_Agent_Loop_and_Tool_Contracts/concepts/tool-output-size-truncation-and-pagination). What do you change in the tool, and how many tokens does the fixed call return?

```python
import json

ORDERS = [{"id": 1000 + i, "status": "delivered" if i % 3 else "shipped", "items": ["x"] * 10,
           "address": "simulated address line " * 3, "history": ["event"] * 12} for i in range(300)]
print(len(json.dumps(ORDERS)) // 4)
# Output:
# 22675
```

**Answer:** Return only the fields the task needs (`id`, `status`), cap the page at 20 with a `next_cursor`, add a `status` filter, and say how much was left out. The fixed first page is about 200 tokens by the same estimate, roughly 110 times smaller. The wrong "shipped" answer is the expensive part. With 300 near-identical records, the model read the wrong one. A smaller, filtered result makes that mistake much less likely, and the eval case for this trace checks the status answer, not just the token count.

```python
import json

ORDERS = [{"id": 1000 + i, "status": "delivered" if i % 3 else "shipped", "items": ["x"] * 10,
           "address": "simulated address line " * 3, "history": ["event"] * 12} for i in range(300)]


def list_orders(status: str = "", cursor: int = 0, limit: int = 20) -> dict:
    rows = [{"id": o["id"], "status": o["status"]} for o in ORDERS if not status or o["status"] == status]
    page = rows[cursor : cursor + limit]
    nxt = cursor + limit if cursor + limit < len(rows) else None
    return {"items": page, "next_cursor": nxt, "note": f"showing {len(page)} of {len(rows)}; filter by status"}


print(len(json.dumps(list_orders())) // 4)
# Output:
# 200
```

## Five Tools Into Two

The backend team wrapped five endpoints as tools for the returns desk: `get_order`, `get_order_items`, `get_return_policy`, `get_customer` and `post_return`. Using [task-shaped tools](#16_Agent_Harness_and_Evals/02_Agent_Loop_and_Tool_Contracts/concepts/task-shaped-tools-not-endpoint-shaped-tools) and [tool outcome contracts](#16_Agent_Harness_and_Evals/02_Agent_Loop_and_Tool_Contracts/concepts/tool-outcome-contracts), redesign them into two tools. Say what logic moves from the prompt into code. Optional: port your loop to one SDK and list three things it adds that you did not write.

**Answer:** One good design. `check_eligibility(order_id)` does the joins (order, items, customer) and applies the policy in code. It returns `{status, eligible, reason, amount, needs_approval}`. `create_return(order_id, reason, idempotency_key)` re-runs the eligibility check in code before writing, so a model that skips the first tool still cannot break policy. It returns `ok`, `denied` or `unknown_outcome`. The policy text no longer needs to be in the prompt at all. Day counting, final-sale rules and the approval threshold move into tested code. `get_customer` disappears, because nothing in the task needs it. If you do the SDK port, typical additions are built-in tracing, session storage and retry handling. Check which of these you would still keep in your own code.

## From Message to Answer

Interview question: "Walk me through what happens between the user's message and the final answer in your agent." Answer in about two minutes. Use [the loop, written by hand](#16_Agent_Harness_and_Evals/02_Agent_Loop_and_Tool_Contracts/concepts/the-loop-written-by-hand) and [content blocks and stop reasons](#16_Agent_Harness_and_Evals/02_Agent_Loop_and_Tool_Contracts/concepts/content-blocks-and-stop-reasons).

**Answer:** A strong answer walks the loop and names the harness checks at each step. The message is appended to the event log. The harness builds the context: system prompt, tool definitions and history. The adapter calls the model and normalises the reply. The loop branches on the stop reason. On `tool_use`, it validates each call against the schema and the permission policy, runs reads (in parallel if independent) and writes (in order, with an idempotency key), wraps each result in the outcome envelope, checks that every call id has a result, and charges the budget. Then it calls the model again. On `end_turn`, it checks the end state against the task contract where it can, and returns the answer. On truncation, refusal or a budget trip, it ends in a named status. Every step emits a span (topic 3). Finish with one thing you would add next, such as approvals or durable resume.
