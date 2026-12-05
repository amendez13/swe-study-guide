# Instrumentation and Trace Design — Drills

Practice for making agent runs visible. Each card is one exercise: commit to an answer, then check it. The returns desk is a simulator. Its runs, token counts, prices and timings are assumptions for the arithmetic. Every drill gives its data inline; the planned companion repo will ship real recorded traces once it exists. Runnable snippets use Python 3 and the standard library, with span dicts standing in for OpenTelemetry spans. The few snippets that need OTel packages or a running Phoenix are marked "not run". Nothing needs cleanup.

## Spans Under Test

Instrument the topic 2 loop. The run gets one `invoke_agent` span, each turn a `step` span, and each model call and tool call a child span of its step. Then write the test from [testing instrumentation](#16_Agent_Harness_and_Evals/03_Instrumentation_and_Trace_Design/concepts/testing-instrumentation-assert-on-spans). The scripted run below makes one tool call, then answers.

What tree should the test expect, and what are the two structural assertions worth keeping?

```python
SCRIPT = [("tool_use", "lookup_order"), ("end_turn", None)]
```

**Answer:** One run span with two steps. Step 1 holds a `chat` span and an `execute_tool lookup_order` span. Step 2 holds only a `chat` span. The two assertions worth keeping: every `execute_tool` span's parent is a `step`, and there is exactly one run span carrying `app.run_id`. Both catch real regressions, such as a tool moved to a thread that loses its parent, or a refactor that drops the run id. Do not assert durations.

```python
import itertools

SCRIPT = [("tool_use", "lookup_order"), ("end_turn", None)]


def run_with_spans(script: list) -> list:
    ids, spans = itertools.count(1), []

    def span(name, parent, **a):
        sid = next(ids)
        spans.append({"id": sid, "parent": parent, "name": name, **a})
        return sid

    run = span("invoke_agent returns-desk", None, **{"app.run_id": "r-1"})
    for n, (stop, tool) in enumerate(script, 1):
        step = span(f"step {n}", run)
        span("chat", step, stop_reason=stop)
        if stop == "tool_use":
            span(f"execute_tool {tool}", step)
    return spans


spans = run_with_spans(SCRIPT)
by_id = {s["id"]: s for s in spans}
assert all(by_id[s["parent"]]["name"].startswith("step") for s in spans if s["name"].startswith("execute_tool"))
assert [s for s in spans if s["parent"] is None][0].get("app.run_id") == "r-1"
print([(s["name"], by_id[s["parent"]]["name"] if s["parent"] else None) for s in spans])
# Output:
# [('invoke_agent returns-desk', None), ('step 1', 'invoke_agent returns-desk'), ('chat', 'step 1'), ('execute_tool lookup_order', 'step 1'), ('step 2', 'invoke_agent returns-desk'), ('chat', 'step 2')]
```

## Two Sinks, Same Counts

Export every span to two places: local Phoenix over OTLP, and the JSONL fallback from [a local JSONL event log](#16_Agent_Harness_and_Evals/03_Instrumentation_and_Trace_Design/concepts/a-local-jsonl-event-log-as-a-fallback). After five runs, the counts per span name must match in both sinks.

Offline, a list stands in for Phoenix. A teammate's JSONL exporter skips spans whose status is `error`, "to keep the file small". What does your count check report, and why does that skip matter?

```python
RUNS = [["chat", "execute_tool", "chat"], ["chat", "execute_tool:error", "chat"], ["chat"],
        ["chat", "execute_tool", "execute_tool", "chat"], ["chat", "execute_tool:error", "chat"]]
```

**Answer:** The check finds two fewer `execute_tool` spans in JSONL than in the stand-in for Phoenix: 3 against 5. The skipped spans are exactly the failures, and topic 8's error analysis needs failures most. A fallback that silently drops errors is worse than no fallback, because it looks complete. Export every span to both sinks, and make a count comparison part of the instrumentation tests. With Phoenix running, compare against the span counts it shows for the same run ids (that step is not run here).

```python
import json
from collections import Counter

RUNS = [["chat", "execute_tool", "chat"], ["chat", "execute_tool:error", "chat"], ["chat"],
        ["chat", "execute_tool", "execute_tool", "chat"], ["chat", "execute_tool:error", "chat"]]
viewer, jsonl_lines = [], []
for r, names in enumerate(RUNS):
    for raw in names:
        name, _, status = raw.partition(":")
        span = {"run_id": f"r-{r}", "name": name, "status": status or "ok"}
        viewer.append(span)
        if span["status"] != "error":  # the teammate's "optimisation"
            jsonl_lines.append(json.dumps(span))

a = Counter(s["name"] for s in viewer)
b = Counter(json.loads(l)["name"] for l in jsonl_lines)
print({k: (a[k], b[k]) for k in a if a[k] != b[k]})
# Output:
# {'execute_tool': (5, 3)}
```

## Plant an Email

Write a redaction processor following [sanitising](#16_Agent_Harness_and_Evals/03_Instrumentation_and_Trace_Design/concepts/sanitising-what-never-leaves-the-process), and prove it with a planted value. The fixture customer writes from `sam@example.com` (a reserved example domain). Their email shows up in the user message, in a tool argument and inside a tool result that is a nested dict.

Your first version masks strings at the top level only. Does the planted-value test pass? Fix it.

```python
SPAN = {
    "app.user_message": "hi, sam@example.com here",
    "app.tool_args": {"customer_email": "sam@example.com"},
    "app.tool_result": {"customer": {"email": "sam@example.com", "orders": [1001]}},
}
```

**Answer:** The top-level version fails: the nested tool argument and the nested tool result still contain the address. The fix walks dicts and lists recursively and masks every string. The test serialises the whole sanitised span and checks that the planted value appears nowhere. This is why the test must be on the exported form: a reviewer reading the processor would likely miss the nesting.

```python
import json
import re

EMAIL = re.compile(r"\b[\w.+-]+@([\w-]+\.[\w.]+)\b")
SPAN = {
    "app.user_message": "hi, sam@example.com here",
    "app.tool_args": {"customer_email": "sam@example.com"},
    "app.tool_result": {"customer": {"email": "sam@example.com", "orders": [1001]}},
}


def mask_top(span: dict) -> dict:
    return {k: EMAIL.sub(r"***@\1", v) if isinstance(v, str) else v for k, v in span.items()}


def mask_deep(v):
    if isinstance(v, str):
        return EMAIL.sub(r"***@\1", v)
    if isinstance(v, dict):
        return {k: mask_deep(x) for k, x in v.items()}
    if isinstance(v, list):
        return [mask_deep(x) for x in v]
    return v


for fn in (mask_top, mask_deep):
    print(fn.__name__, "leaks" if "sam@example.com" in json.dumps(fn(SPAN)) else "clean")
# Output:
# mask_top leaks
# mask_deep clean
```

## Cost per Run

Five recorded runs are below as lists of model spans with token usage. Following [token and cost attributes](#16_Agent_Harness_and_Evals/03_Instrumentation_and_Trace_Design/concepts/token-and-cost-attributes), compute the cost of each run and the mean. Prices are assumptions: US$3 per million input tokens and US$15 per million output tokens. Which run would you open first, and what does the per-step view tell you?

```python
RUNS = {  # run_id: [(input_tokens, output_tokens), ...] per model span
    "r-1": [(1_100, 90), (2_300, 70)],
    "r-2": [(1_200, 80), (2_400, 60), (3_600, 140)],
    "r-3": [(1_000, 100), (2_000, 50)],
    "r-4": [(1_300, 70), (2_800, 90), (4_600, 60), (6_900, 80), (9_400, 300)],
    "r-5": [(1_100, 80), (2_200, 120)],
}
```

**Answer:** r-4 costs about US$0.084, more than three times the next run and almost three times the mean of about US$0.029. It took five model calls, and its input grows by about 2,000 tokens a turn: the classic growing-context shape. Its last step alone costs more than any other whole run. Open its trace and look for a repeated tool call or a large tool result. Tokens and steps, not the final answer, flag it.

```python
RUNS = {
    "r-1": [(1_100, 90), (2_300, 70)],
    "r-2": [(1_200, 80), (2_400, 60), (3_600, 140)],
    "r-3": [(1_000, 100), (2_000, 50)],
    "r-4": [(1_300, 70), (2_800, 90), (4_600, 60), (6_900, 80), (9_400, 300)],
    "r-5": [(1_100, 80), (2_200, 120)],
}


def usd(tin: int, tout: int) -> float:
    return tin / 1e6 * 3 + tout / 1e6 * 15


cost = {r: sum(usd(i, o) for i, o in steps) for r, steps in RUNS.items()}
print({r: round(c, 4) for r, c in cost.items()}, round(sum(cost.values()) / len(cost), 4))
print(round(usd(*RUNS["r-4"][-1]), 4))
# Output:
# {'r-1': 0.0126, 'r-2': 0.0258, 'r-3': 0.0112, 'r-4': 0.084, 'r-5': 0.0129} 0.0293
# 0.0327
```

## Slowest and Priciest

A recorded 30-step run of the returns desk took about 75 seconds. Its spans are generated below. Find the slowest step and the most expensive step, using [run, step, model and tool spans](#16_Agent_Harness_and_Evals/03_Instrumentation_and_Trace_Design/concepts/run-step-model-and-tool-spans). Are they the same step, and what would you fix first?

```python
STEPS = []
for n in range(1, 31):
    tool_ms = 9_000 if n == 7 else 400  # step 7 calls a slow, simulated warehouse API
    input_tokens = 1_000 + 900 * n  # context grows each turn
    STEPS.append({"step": n, "model_ms": 1_800, "tool_ms": tool_ms, "in": input_tokens, "out": 120})
```

**Answer:** They are different steps. Step 7 is the slowest, at 10.8 seconds, because of one slow tool call. Step 30 is the most expensive, because its input carries 29 turns of history: 28,000 tokens against 1,900 on step 1. Fix them separately. Step 7 needs a tool timeout and a cache or an async lookup. Step 30 needs context management (topic 7), and the deeper question is why a returns request takes 30 steps at all. A trace view sorted only by duration would hide the cost problem.

```python
STEPS = []
for n in range(1, 31):
    tool_ms = 9_000 if n == 7 else 400
    STEPS.append({"step": n, "model_ms": 1_800, "tool_ms": tool_ms, "in": 1_000 + 900 * n, "out": 120})

slow = max(STEPS, key=lambda s: s["model_ms"] + s["tool_ms"])
dear = max(STEPS, key=lambda s: s["in"] / 1e6 * 3 + s["out"] / 1e6 * 15)
print(slow["step"], slow["model_ms"] + slow["tool_ms"], dear["step"], dear["in"])
# Output:
# 7 10800 30 28000
```

## The Orphaned Tool Span

In Phoenix, run r-9 shows steps 1 to 4. But the `check_eligibility` call on step 3 is missing from the tree, and a separate one-span trace appears at the same time. The JSONL lines are below. Using [correlation](#16_Agent_Harness_and_Evals/03_Instrumentation_and_Trace_Design/concepts/correlation-run-id-trace-id-case-id), find where correlation broke.

```text
{"trace_id": "a1", "span_id": "s1", "parent": null, "name": "invoke_agent", "app.run_id": "r-9"}
{"trace_id": "a1", "span_id": "s5", "parent": "s1", "name": "step 3"}
{"trace_id": "a1", "span_id": "s6", "parent": "s5", "name": "chat"}
{"trace_id": "c7", "span_id": "s9", "parent": null, "name": "execute_tool check_eligibility"}
```

**Answer:** The tool span has a new trace id (`c7`), no parent and no `app.run_id`. It was started in a context that did not carry the step's trace context. The usual cause is that the harness runs tools in a thread pool or a worker, and OTel's current-span context does not follow a thread automatically. Fix it by capturing the context in the step and attaching it inside the worker. Also set `app.run_id` on every span the harness creates, so even an orphan can be found by run id. Add a span test that runs a tool through the same thread pool. This bug only appears on that code path.

## Where Each Field Goes

You must decide where each fact about a returns-desk run is stored: the trace, the durable journal (topic 4), or the audit table. Use [a trace is not a checkpoint](#16_Agent_Harness_and_Evals/03_Instrumentation_and_Trace_Design/concepts/a-trace-is-not-a-checkpoint-telemetry-is-not-an-audit-log). Facts: model latency per call; the tool call and result that created return R-7; who approved R-7 and when; the full prompt text; token counts; the customer's email; the contract check result.

**Answer:** One defensible split. **Trace**: latency, token counts, the contract result, and a sanitised prompt summary. The full prompt goes only to a restricted short-lived store, if anywhere. **Journal**: the tool call and its result for R-7, because resume and replay need them complete and ordered. **Audit table**, written in the same transaction as the return: who approved R-7, when, and for what amount. The customer's email goes nowhere in telemetry. It lives in the order system, and the trace refers to the customer by id. Some facts appear in two stores, such as the R-7 call in the journal and as a span. That is fine as long as each store keeps its own promise and they share the run id.

## What Do You Never Log?

Interview question: "What do you log for an agent, and what do you never log?" Answer in about 90 seconds. Use [what an agent trace must answer](#16_Agent_Harness_and_Evals/03_Instrumentation_and_Trace_Design/concepts/what-an-agent-trace-must-answer) and [sanitising](#16_Agent_Harness_and_Evals/03_Instrumentation_and_Trace_Design/concepts/sanitising-what-never-leaves-the-process).

**Answer:** Log what answers the five questions. Per run: input summary, end state, status, contract result, total cost and run id. Per step: model call (tokens, stop reason, latency), tool calls (name, sanitised arguments, outcome status, latency), and harness decisions (denied, paused, budget tripped). Follow the OTel GenAI conventions for names, and note that they are still in Development. Never log credentials or API keys, payment card data, or raw personal data in exported telemetry. Mask or drop those in a processor before export, and prove it with a planted value in a test. Raw text, if kept at all, goes to a short-lived restricted store linked by run id. Close with the principle: telemetry may be sampled and dropped, so anything you must never lose, such as approvals and writes, belongs in the journal or audit log, not in traces.
