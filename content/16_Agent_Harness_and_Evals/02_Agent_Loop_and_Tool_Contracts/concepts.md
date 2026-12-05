## The loop, written by hand

The agent loop is a few lines of code: send the messages to the model, run any tool calls it asks for, append the results, and repeat until the model stops asking or a limit stops it.

Writing it yourself once, with no framework, shows you every decision that a framework would otherwise make for you. What counts as "done"? What happens to a tool error? Where does the step cap live? The [ReAct loop](#04_LangChain_and_LangGraph/09_The_ReAct_Loop/concepts/reason-act-observe) card explains the idea. This card is the code, against a scripted model so it runs with no API key. The message shapes follow Anthropic's Messages API: an assistant turn holds `tool_use` blocks, and the next user turn returns one `tool_result` per call.

A hand-written loop is short, but it is not finished. It has no budgets, no retries, no persistence and no tracing yet. The rest of this topic and the next two add those. What you gain is that every later feature has an obvious place to live.

In an interview, write this loop on the whiteboard in under five minutes. Then point to where you would add the step cap, the approval check and the span.

```python
SCRIPT = [  # what a scripted model "says" on each call
    {"stop_reason": "tool_use", "content": [{"type": "tool_use", "id": "t1", "name": "lookup_order", "input": {"order_id": 1001}}]},
    {"stop_reason": "end_turn", "content": [{"type": "text", "text": "Order 1001 is delivered and can be returned."}]},
]
TOOLS = {"lookup_order": lambda order_id: {"status": "delivered", "days_since_delivery": 12}}


def run(user_text: str, max_steps: int = 5) -> str:
    messages = [{"role": "user", "content": user_text}]
    for step in range(max_steps):
        reply = SCRIPT[step]  # a real adapter calls the provider here
        messages.append({"role": "assistant", "content": reply["content"]})
        if reply["stop_reason"] != "tool_use":
            return reply["content"][0]["text"]
        results = [
            {"type": "tool_result", "tool_use_id": b["id"], "content": str(TOOLS[b["name"]](**b["input"]))}
            for b in reply["content"]
            if b["type"] == "tool_use"
        ]
        messages.append({"role": "user", "content": results})
    return "stopped: step cap"


print(run("Can I return order 1001?"))
# Output:
# Order 1001 is delivered and can be returned.
```

Recap: call, run the tools, append, repeat, stop; write it once by hand so you know where every later feature goes.

## The model adapter contract

A model adapter is a thin layer that turns one provider's request and response format into your harness's own types, so the loop never touches a provider format directly.

Providers differ in small, painful ways. Anthropic returns `tool_use` content blocks and a `stop_reason`. OpenAI's APIs return tool calls in their own shape with their own finish signal, and argument encoding differs too. Check the current OpenAI reference before you rely on field names (needs a version check, 5 Dec 2026). If the loop reads those shapes directly, every provider change and every second provider means editing the loop. An adapter keeps one internal type, such as a `Turn` with `text`, `tool_calls` and a normalised `stop`, and puts each provider's quirks in one file.

The contract is what the adapter promises the loop: every tool call has an id, a name and parsed arguments; `stop` is one of a small fixed set; usage is reported in tokens; and malformed output becomes a typed error, never a crash. The next cards test that promise.

The trade-off is lowest-common-denominator design. Provider-specific features, such as server tools or special stop reasons, either get their own fields or get dropped. Decide which, and write it down.

```python
from dataclasses import dataclass


@dataclass
class Turn:
    text: str
    tool_calls: list  # [(id, name, args_dict)]
    stop: str  # "done" | "tool" | "truncated" | "refused"


def from_anthropic(resp: dict) -> Turn:
    stop = {"end_turn": "done", "tool_use": "tool", "max_tokens": "truncated", "refusal": "refused"}
    text = "".join(b["text"] for b in resp["content"] if b["type"] == "text")
    calls = [(b["id"], b["name"], b["input"]) for b in resp["content"] if b["type"] == "tool_use"]
    return Turn(text, calls, stop.get(resp["stop_reason"], "unknown"))


resp = {"stop_reason": "tool_use", "content": [{"type": "tool_use", "id": "t1", "name": "lookup_order", "input": {"order_id": 1001}}]}
print(from_anthropic(resp))
# Output:
# Turn(text='', tool_calls=[('t1', 'lookup_order', {'order_id': 1001})], stop='tool')
```

Recap: the loop speaks one internal language; each provider gets one adapter file that translates and promises a fixed contract.

## Content blocks and stop reasons

A model response is a list of content blocks (text, tool calls and sometimes others) plus a stop reason that says why generation ended. The loop's next move depends on the stop reason, not on the text.

Anthropic's Messages API lists `end_turn`, `max_tokens`, `stop_sequence`, `tool_use`, `pause_turn`, `refusal` and `model_context_window_exceeded` (checked against the *Stop reasons* docs page, 5 Dec 2026). Each needs a different action. `tool_use` means run the tools and call again. `end_turn` means the answer is complete. `max_tokens` and `model_context_window_exceeded` mean the reply was cut off. A cut-off tool call cannot be run safely, so the loop must retry with more room or fail. `pause_turn` only appears with server-side tools; you send the response back to continue. `refusal` is a normal response, not an HTTP error, and may call for a fallback model or a human.

Common bugs come from treating every non-tool stop as "done". A truncated answer then reaches the user as if complete, or a paused turn is dropped. Map every stop reason explicitly, and send unknown values to an error path, so a new provider value is noticed rather than silently treated as success.

Interviewers often ask "how does your loop know when to stop?". The good answer has two parts: the stop reason, plus your own caps.

```python
ACTIONS = {
    "tool_use": "run tools, call again",
    "end_turn": "deliver answer",
    "max_tokens": "retry with more room or fail; never run a cut-off tool call",
    "model_context_window_exceeded": "treat as truncated; compact context",
    "pause_turn": "send response back to continue (server tools)",
    "refusal": "fallback model or human; not an HTTP error",
    "stop_sequence": "deliver up to the sequence",
}


def next_move(stop_reason: str) -> str:
    return ACTIONS.get(stop_reason, "error: unknown stop reason")


for reason in ["tool_use", "max_tokens", "brand_new_reason"]:
    print(reason, "->", next_move(reason))
# Output:
# tool_use -> run tools, call again
# max_tokens -> retry with more room or fail; never run a cut-off tool call
# brand_new_reason -> error: unknown stop reason
```

Recap: branch on the stop reason, map every value explicitly, and treat unknown values as errors.

## Pairing tool calls with results, including parallel calls

Every tool call the model makes has an id, and the loop must return exactly one result for each id, in the next message, before the model is called again.

A model can ask for several tools in one turn, for example looking up two orders at once. Your loop can run them in parallel, but the results must go back matched by id. With Anthropic's API, each `tool_result` carries the `tool_use_id` of its call. The results must come straight after the assistant turn, and the docs warn against adding text after the results in the same message (checked 5 Dec 2026). A missing result is an API error. A result attached to the wrong id is worse, because nothing fails: the model reads order 1002's status as if it were order 1001's.

So the loop should check pairing before each call: the set of result ids equals the set of call ids, with no duplicates. Run tools concurrently only when they are independent reads. Two writes in one turn should run one after the other, so a failure leaves a clear state.

The trade-off is latency against simplicity. Parallel reads cut wall-clock time. Sequential execution is easier to reason about and to trace.

```python
def check_pairing(assistant_blocks: list, result_blocks: list) -> list:
    calls = [b["id"] for b in assistant_blocks if b["type"] == "tool_use"]
    results = [b["tool_use_id"] for b in result_blocks]
    problems = []
    if len(results) != len(set(results)):
        problems.append("duplicate result")
    problems += [f"missing result for {c}" for c in calls if c not in results]
    problems += [f"result for unknown call {r}" for r in results if r not in calls]
    return problems


calls = [{"type": "tool_use", "id": "t1"}, {"type": "tool_use", "id": "t2"}]
print(check_pairing(calls, [{"tool_use_id": "t2"}, {"tool_use_id": "t1"}]))
print(check_pairing(calls, [{"tool_use_id": "t1"}, {"tool_use_id": "t1"}]))
# Output:
# []
# ['duplicate result', 'missing result for t2']
```

Order does not matter; ids do. The first case returns results in reverse order and is still correct.

Recap: one result per call id, checked before the next call; run calls in parallel only when they are independent reads.

## Malformed and incomplete responses

A malformed response asks for a tool that does not exist or passes arguments that do not fit the schema. An incomplete response was cut off before it finished, for example a tool call truncated by the token limit.

Both happen in production. Strict schema modes reduce malformed arguments, but they do not remove every case, and they cannot stop the model from calling a real tool with the wrong order id. The adapter's job is to turn each case into a typed error, so the loop can choose what to do. The loop's choices are: send the error back to the model as a tool result so it can fix the call; retry with a bigger token limit; or stop and escalate. The [tool errors and recovery](#04_LangChain_and_LangGraph/08_Tools_and_Tool_Calling/concepts/tool-errors-and-recovery) card shows the LangChain version.

Never "repair" arguments silently in the harness, for example by guessing a missing order id. That hides a model mistake and can act on the wrong record. Validation errors should be short and specific: name the field and what was expected.

In an interview, distinguish "the model said something invalid" (send it back) from "the model was cut off" (call again with more room) from "the infrastructure failed" (retry, topic 6).

```python
SCHEMAS = {"lookup_order": {"order_id": int}}


def validate(name: str, args: dict) -> str:
    if name not in SCHEMAS:
        return f"error: unknown tool {name!r}"
    for field, kind in SCHEMAS[name].items():
        if field not in args:
            return f"error: missing {field}"
        if not isinstance(args[field], kind):
            return f"error: {field} must be {kind.__name__}, got {type(args[field]).__name__}"
    return "ok"


print(validate("lookup_order", {"order_id": 1001}))
print(validate("lookup_order", {"order_id": "1001"}))
print(validate("get_order", {"order_id": 1001}))
# Output:
# ok
# error: order_id must be int, got str
# error: unknown tool 'get_order'
```

Recap: turn bad and cut-off output into typed errors; send fixable ones back to the model, and never guess the missing parts.

## Contract tests with recorded fixtures

Contract tests run the adapter against saved provider responses (a normal reply, a tool call, a malformed call, several tool calls, a cut-off stream) and assert that each one becomes the right internal type.

Recorded fixtures are real responses you captured once and saved as JSON. They let you test the adapter in CI with no network, no key and no cost, and they pin the behaviour you depend on. When a provider changes a field, you record a new fixture, see which test fails, and fix the adapter in one place. The same suite can run against every adapter you have. That is how you check that two providers really behave the same through your contract, rather than comparing SDK class names.

Fixtures go stale. A response recorded last year may not match today's API. Refresh them on a schedule, record the date and model in each file, and keep one live smoke test that runs outside CI.

The planned companion repo will hold the capstone's fixtures. Until then, a fixture is a small dict like the ones below.

```python
FIXTURES = [  # (name, provider response, expected (stop, number of tool calls))
    ("plain answer", {"stop_reason": "end_turn", "content": [{"type": "text", "text": "Hi"}]}, ("done", 0)),
    ("one tool", {"stop_reason": "tool_use", "content": [{"type": "tool_use", "id": "a", "name": "x", "input": {}}]}, ("tool", 1)),
    ("two tools", {"stop_reason": "tool_use", "content": [{"type": "tool_use", "id": "a", "name": "x", "input": {}}, {"type": "tool_use", "id": "b", "name": "x", "input": {}}]}, ("tool", 2)),
    ("cut off", {"stop_reason": "max_tokens", "content": [{"type": "text", "text": "The ord"}]}, ("truncated", 0)),
]


def adapt(resp: dict) -> tuple:
    stop = {"end_turn": "done", "tool_use": "tool", "max_tokens": "truncated"}.get(resp["stop_reason"], "unknown")
    return stop, sum(b["type"] == "tool_use" for b in resp["content"])


failures = [name for name, resp, want in FIXTURES if adapt(resp) != want]
print("failures:", failures)
# Output:
# failures: []
```

Recap: save real responses once, assert the adapter's output on each, and rerun the same suite against every provider you support.

## A scripted model for deterministic tests

A scripted model is a fake adapter that returns a fixed list of responses in order, so a loop test produces the same run every time with no API call.

Real models are not deterministic, even at temperature zero, and they cost money per call. Loop logic (pairing, budgets, approvals, error paths) does not need a real model to test. It needs a model that does exactly what the test says. The scripted model also lets you test cases a real model rarely produces on demand: a malformed call on step 3, a refusal, an endless stream of tool calls. Count its calls too. Topic 4 uses the counter to prove that a journal replay calls the model zero times.

A scripted model tests your harness, not the agent's judgement. It cannot tell you whether a tool description is clear or a prompt is good. Those need a real model, which is why this course keeps a few *live* drills, each with a spending cap and a recorded fallback.

In an interview, "how do you unit-test an agent?" is a common question. "A scripted model for the harness logic, recorded fixtures for the adapter, and evals with a real model for behaviour" is a complete answer.

```python
class ScriptedModel:
    def __init__(self, replies: list):
        self.replies = list(replies)
        self.calls = 0

    def complete(self, messages: list) -> dict:
        self.calls += 1
        if not self.replies:
            raise AssertionError("script exhausted: loop called the model too often")
        return self.replies.pop(0)


model = ScriptedModel([{"stop_reason": "tool_use"}, {"stop_reason": "tool_use"}, {"stop_reason": "end_turn"}])
stops = [model.complete([])["stop_reason"] for _ in range(3)]
print(stops, model.calls)
try:
    model.complete([])
except AssertionError as e:
    print(e)
# Output:
# ['tool_use', 'tool_use', 'end_turn'] 3
# script exhausted: loop called the model too often
```

Recap: a scripted model makes loop tests exact and free; it tests your harness, while real-model evals test behaviour.

## Budgets: turns, tokens, wall clock, money

A budget is a hard limit the loop checks before every model call: maximum turns, maximum tokens, maximum elapsed time and maximum spend per run.

The model will not stop itself reliably. A confused agent can call the same tool forever, and because context grows each turn, later turns cost more than early ones. The [bounding the loop](#04_LangChain_and_LangGraph/10_Agents/concepts/bounding-the-loop) card covers step caps. A production harness needs all four limits, because each catches a different failure. Turns catch loops. Tokens catch context blow-up. Wall clock catches slow tools. Money catches all of these at once, in the unit your finance team cares about.

When a budget trips, the run must end in a defined state: an explicit status such as `stopped_budget`, an event in the log, and a message to the user or an escalation. Never just stop. Track usage from the provider's reported token counts, not from your own estimate.

Budgets that are too tight cut off good runs. Set them from data: look at the distribution of turns and tokens on passing runs, and set the cap well above the high end. Topic 3 gives you that data from traces.

```python
from dataclasses import dataclass


@dataclass
class Budget:
    max_turns: int = 8
    max_tokens: int = 60_000
    max_usd: float = 0.50
    turns: int = 0
    tokens: int = 0
    usd: float = 0.0

    def charge(self, in_tok: int, out_tok: int, usd_per_mtok_in: float, usd_per_mtok_out: float) -> str:
        self.turns += 1
        self.tokens += in_tok + out_tok
        self.usd += in_tok / 1e6 * usd_per_mtok_in + out_tok / 1e6 * usd_per_mtok_out
        for name, used, cap in [("turns", self.turns, self.max_turns), ("tokens", self.tokens, self.max_tokens), ("usd", self.usd, self.max_usd)]:
            if used > cap:
                return f"stopped_budget:{name}"
        return "ok"


b = Budget()
# Assumed prices: 3 and 15 USD per million tokens. Context grows by 4,000 tokens a turn.
print([b.charge(4_000 * t, 300, 3.0, 15.0) for t in range(1, 6)])
# Output:
# ['ok', 'ok', 'ok', 'ok', 'stopped_budget:tokens']
```

The token cap trips on turn 5, long before the turn cap, because each turn re-sends the growing context.

Recap: check turns, tokens, time and money before every call, and end a tripped run in a named, logged state.

## The loop as a reducer over an event log (replay is not determinism)

Treating the loop as a reducer means the agent's state is computed from an append-only list of events (user message, model reply, tool result, approval), and the next step is a function of that list.

12-Factor Agents calls this "make your agent a stateless reducer". The benefit is that the event log becomes the single source of truth. You can store it, inspect it, resume from it, and rebuild any past state by folding the events again. Topic 4 builds durability on this.

A common confusion is that a reducer makes the agent deterministic. It does not. Folding the *same recorded events* always gives the same state. Calling the model again with the same messages can give a different reply. So "journal replay" in this course means rebuilding state from recorded events without calling the model. Re-running the model is a new experiment. LangGraph uses the word "replay" for re-running nodes from a checkpoint, which does call the model and tools again (fix B in `SOURCES-CHECK.md`). Keep the two meanings apart.

The cost is discipline: every effect must be an event, including the boring ones, or the fold will not match reality.

```python
EVENTS = [
    {"type": "user", "text": "return order 1001"},
    {"type": "tool_call", "id": "t1", "name": "lookup_order"},
    {"type": "tool_result", "id": "t1", "ok": True},
    {"type": "tool_call", "id": "t2", "name": "create_return"},
    {"type": "tool_result", "id": "t2", "ok": True},
]


def reduce(events: list) -> dict:
    state = {"pending": set(), "done": [], "turns": 0}
    for e in events:
        if e["type"] == "tool_call":
            state["pending"].add(e["id"])
            state["turns"] += 1
        elif e["type"] == "tool_result":
            state["pending"].discard(e["id"])
            state["done"].append(e["id"])
    return state


print(reduce(EVENTS))
print(reduce(EVENTS[:4]))  # state as it was before the last result
# Output:
# {'pending': set(), 'done': ['t1', 't2'], 'turns': 2}
# {'pending': {'t2'}, 'done': ['t1'], 'turns': 2}
```

The second line is what a crash between the call and its result leaves behind: a pending write. Topic 6 deals with exactly that state.

Recap: state is a fold over recorded events; folding is repeatable, but calling the model again is not.

## The agent-computer interface

The agent-computer interface (ACI) is the set of tools, their names, descriptions, arguments and outputs, seen from the model's side. It deserves the same design care as a human user interface.

Anthropic's *Building effective agents* makes this point in its appendix on prompt-engineering your tools: put as much effort into the agent's interface as you would into a human one. A model knows only what the tool definitions and results tell it. If two tools have overlapping names, it will mix them up. If a result is a raw 5,000-line JSON dump, it will miss the one field that matters. If an argument invites a mistake, such as a relative file path when the working directory changes, the model will make that mistake.

Good ACI design borrows from API design and from usability testing. Name tools by what they do for the task. Describe when to use them and when not to. Shape arguments so wrong values are hard to express, which the essay calls poka-yoke, or mistake-proofing. Return results sized and labelled for a reader with limited attention. Then watch real traces of the model using the tools and fix what confuses it.

In an interview, treat "the agent keeps calling the wrong tool" as an interface bug first, not a model bug.

```text
human UI question               ACI question
is the button label clear?      is the tool name and description clear?
can users enter bad data?       can the model pass a bad argument?
is the page overwhelming?       is the tool result too long or unlabelled?
usability test                  read traces of the model using the tool
```

Recap: the model's only view of your system is the tool interface, so design and test it like a user interface.

## Names, descriptions and argument schemas

A tool definition has a name, a description and an argument schema. Together they are a small prompt that the model reads on every call.

**Names** should be verbs on task nouns (`lookup_order`, `create_return`), unique and unambiguous. Prefix them when several systems share a session (`orders_lookup`, `crm_lookup`). **Descriptions** say what the tool does, when to use it, when not to, and what it returns. "Use for one order by id; for a customer's recent orders use `list_orders`" prevents a whole class of misuse. **Schemas** should constrain values: enums instead of free strings, integer ids instead of strings, required fields marked required. The [Pydantic arg schemas](#04_LangChain_and_LangGraph/08_Tools_and_Tool_Calling/concepts/pydantic-arg-schemas-for-richer-tools) card shows how LangChain builds them.

Every word costs tokens on every call, and long descriptions with many tools crowd the context. Write the shortest description that stops the misuse you saw in traces, and no more.

Interview angle: show a before-and-after of one tool definition, and say which trace failure the change fixed.

```python
create_return = {
    "name": "create_return",
    "description": (
        "Create a return for ONE delivered order the customer named. "
        "Call check_eligibility first; do not call if it said not eligible. "
        "Returns the return number."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "order_id": {"type": "integer"},
            "reason": {"type": "string", "enum": ["damaged", "wrong_item", "changed_mind", "other"]},
        },
        "required": ["order_id", "reason"],
    },
}
schema = create_return["input_schema"]
print(sorted(schema["required"]), schema["properties"]["reason"]["enum"])
# Output:
# ['order_id', 'reason'] ['damaged', 'wrong_item', 'changed_mind', 'other']
```

The `reason` enum turns free text into four values your reporting can count, and the model cannot invent a fifth. This is a definition, not a call to a provider.

Recap: unique task-shaped names, descriptions that say when not to call, and schemas that make wrong values impossible.

## Task-shaped tools, not endpoint-shaped tools

A task-shaped tool does one complete step of the user's task. An endpoint-shaped tool mirrors one API endpoint and leaves the model to chain many of them.

If your backend has `GET /orders/{id}`, `GET /orders/{id}/items`, `GET /policies/returns` and `GET /customers/{id}`, wrapping each as a tool makes the model do four calls and the policy reasoning itself. A task-shaped `check_eligibility(order_id)` does the joins and the policy logic in code and returns `{eligible, reason, amount}`. That means fewer calls, fewer tokens, and the policy is applied by code that you test, not by text the model interprets.

The guidance in Anthropic's tool-design appendix and in OpenAI's agent guide points the same way: fewer, well-defined tools beat many thin ones. The cost is flexibility. A task-shaped tool answers the question you designed it for. When users ask something new, you need a new tool, or a general one (topic 1: lean on the model).

The interview angle is the tool design review: take a list of CRUD tools and merge them into two or three task tools. Say which logic moved from the prompt into code.

```python
ORDERS = {1001: {"status": "delivered", "days": 12, "final_sale": False, "amount": 49.99}}


def check_eligibility(order_id: int) -> dict:
    o = ORDERS.get(order_id)
    if o is None:
        return {"eligible": False, "reason": "order not found"}
    if o["final_sale"]:
        return {"eligible": False, "reason": "final sale"}
    if o["status"] != "delivered" or o["days"] > 30:
        return {"eligible": False, "reason": "outside 30-day window or not delivered"}
    return {"eligible": True, "reason": "within policy", "amount": o["amount"], "needs_approval": o["amount"] > 100}


print(check_eligibility(1001))
print(check_eligibility(9999))
# Output:
# {'eligible': True, 'reason': 'within policy', 'amount': 49.99, 'needs_approval': False}
# {'eligible': False, 'reason': 'order not found'}
```

Recap: wrap a task step, not an endpoint; move policy into tested code and leave the model the judgement only it can make.

## Tool outcome contracts

A tool outcome contract states what a tool returns in every case (success, each kind of failure, partial result) in a fixed shape the model and the harness can both rely on.

Without a contract, a tool returns whatever its code happens to produce: a dict on success, an exception message on failure, `None` when nothing was found. The model then has to guess what each shape means, and the harness cannot tell a failed write from a successful one. A contract fixes the envelope. For example: `status` is one of `ok`, `not_found`, `invalid`, `denied`, `retryable_error` or `unknown_outcome`, plus `data` and a short `message`. The harness branches on `status`. The model reads `message`.

`unknown_outcome` is the important one for writes. It means "the request was sent and we do not know whether it took effect", as with a timeout after sending. Topic 6 is about handling it. The contract makes it visible instead of hiding it as a generic error.

The cost is wrapping every tool. A small decorator does it once. In an interview, name the status you would add that most teams forget, which is `unknown_outcome`.

```python
STATUSES = {"ok", "not_found", "invalid", "denied", "retryable_error", "unknown_outcome"}


def outcome(status: str, message: str, data=None) -> dict:
    assert status in STATUSES, status
    return {"status": status, "message": message, "data": data}


def create_return(order_id: int, simulate: str = "ok") -> dict:
    if simulate == "timeout_after_send":
        return outcome("unknown_outcome", "request sent, no reply; check before retrying")
    if simulate == "not_eligible":
        return outcome("denied", "order is final sale")
    return outcome("ok", "return created", {"return_id": "R-1"})


for case in ["ok", "not_eligible", "timeout_after_send"]:
    print(create_return(1001, case)["status"])
# Output:
# ok
# denied
# unknown_outcome
```

Recap: every tool returns one envelope with a fixed status set, including `unknown_outcome` for writes whose effect is unknown.

## Error classes in tool results

Error classes sort tool failures by what should happen next: the model can fix it, the harness should retry it, a person must act, or the run must stop.

A tool error is information for two readers. The **model** needs a short, specific message it can act on: "order_id 1O01 is not a number; use digits only". The **harness** needs a class it can branch on without parsing text. Four classes cover most cases. *Model-fixable* (bad argument, wrong tool): send it back as a tool result. *Retryable* (timeout before send, 429, 503): retry with backoff in the harness, and do not show it to the model. *Needs a person* (permission denied, policy exception): escalate. *Fatal* (configuration error, missing credentials): stop the run and alert. 12-Factor Agents' "compact errors into context" (factor 9) is about the first class: keep the message short so it does not flood the context.

Raw stack traces are the worst choice. They are long, they may leak internals, and the model cannot act on them.

The [tool failures](#10_AI_Engineering/06_RAG_and_Agents/concepts/tool-failures) card lists what goes wrong. This card is about routing each failure to the right handler.

```python
ROUTE = {
    "invalid": "model",  # model-fixable: send back as tool result
    "not_found": "model",
    "retryable_error": "harness_retry",
    "denied": "human",
    "config_error": "stop",
}


def handle(result: dict) -> str:
    where = ROUTE.get(result["status"], "stop")
    if where == "model":
        return f"to model: {result['message'][:80]}"
    return where


print(handle({"status": "invalid", "message": "order_id must be digits, got '1O01'"}))
print(handle({"status": "retryable_error", "message": "HTTP 503"}))
print(handle({"status": "weird", "message": "?"}))
# Output:
# to model: order_id must be digits, got '1O01'
# harness_retry
# stop
```

Recap: classify each tool failure by who acts next (model, harness, human or nobody) and give the model only short, fixable messages.

## Tool output size: truncation and pagination

Tool output size is how many tokens a tool result puts into the context. Truncation and pagination keep it small enough for the model to use, without losing the part it needs.

A search tool that returns 300 orders, or a log tool that returns a whole file, can add tens of thousands of tokens in one step. That costs money on every later turn, because the context is re-sent each time. It also makes the model worse at finding the one relevant line. Anthropic's context-engineering essay treats context as a scarce budget, and topic 7 goes deep on that. At the tool level, the fixes are simple. Return the fields the task needs, not the whole record. Cap the number of items and say how many more exist. Offer a `cursor` or `page` argument. Sort so the likely answer comes first. When you cut a result, say so in the result, or the model will assume it saw everything.

Pagination adds calls. A model that needs item 250 must page. Better filters (date range, status) often beat pages.

Interview angle: "a tool returned 40,000 tokens and the agent got worse". Answer with a cap, a summary line, a cursor and a filter.

```python
ORDERS = [{"id": 1000 + i, "status": "delivered" if i % 3 else "shipped"} for i in range(300)]


def list_orders(status: str = "", cursor: int = 0, limit: int = 20) -> dict:
    rows = [o for o in ORDERS if not status or o["status"] == status]
    page = rows[cursor : cursor + limit]
    nxt = cursor + limit if cursor + limit < len(rows) else None
    return {"items": page, "total": len(rows), "next_cursor": nxt, "note": f"showing {len(page)} of {len(rows)}"}


r = list_orders(status="shipped")
print(r["note"], r["next_cursor"], r["items"][0])
# Output:
# showing 20 of 100 20 {'id': 1000, 'status': 'shipped'}
```

Recap: return only needed fields, cap and label the size, offer a cursor and filters, and always say when a result was cut.

## Schema evolution for tools

Schema evolution is changing a tool's arguments or output over time without breaking runs that are in flight, stored traces, or the eval cases written against the old shape.

Tools change like any API. You add an argument, rename a field, split a tool in two. Three things depend on the old shape. Runs paused for approval will resume with a call the model made against the old schema. Recorded fixtures and journals contain old calls. Eval cases assert on old fields. The ordinary API rules apply. Additive changes (a new optional argument with a default) are safe. Renames and removals are breaking. For a breaking change, add a new tool name or a version field, keep the old one working for the lifetime of stored runs, and migrate the eval cases on purpose.

Agents add one twist: changing a tool's description changes behaviour even when the schema stays the same. Treat description edits as behaviour changes, and run the evals.

In an interview, mention the paused run: "a run approved yesterday resumes today; its tool call must still validate".

```python
def validate_v2(args: dict) -> str:
    # v2 adds optional "reason" with a default; v1 calls must still pass.
    if not isinstance(args.get("order_id"), int):
        return "invalid"
    args.setdefault("reason", "other")
    if args["reason"] not in {"damaged", "wrong_item", "changed_mind", "other"}:
        return "invalid"
    return f"ok {args}"


print(validate_v2({"order_id": 1001}))  # a call recorded under v1
print(validate_v2({"order_id": 1001, "reason": "damaged"}))
# Output:
# ok {'order_id': 1001, 'reason': 'other'}
# ok {'order_id': 1001, 'reason': 'damaged'}
```

Recap: add optional fields freely, version breaking changes, and keep old calls valid for as long as stored runs and fixtures use them.

## MCP and large tool sets

The Model Context Protocol (MCP) is an open protocol for exposing tools, resources and prompts from a separate server to any agent that speaks it. Large tool sets are what you get when an agent connects to many such servers at once.

MCP moves tool definitions out of the agent's code. A server, for example one in front of your order database, advertises its tools, and any MCP client can list and call them. That makes tools reusable across agents and teams. It does not make them safe or well designed. Everything in this topic still applies to MCP tools, and the server's descriptions enter your context just like your own. Pin the spec revision you build against (the latest at the 5 Dec 2026 check was 2026-07-28). The transport and authorisation parts have changed between revisions.

Many connected servers mean many tool definitions in every request: more tokens, and more similar names to confuse. The fixes are to connect only the servers a task needs, namespace tool names, and load tool definitions on demand. Some providers offer a tool-search feature that defers loading until the model asks. Check the current docs for availability and limits (needs a version check, 5 Dec 2026).

Interview angle: "MCP solves distribution, not design or security". Then name the permission check you still own.

```text
without MCP                    with MCP
tools defined in agent code    tools served by an MCP server
one agent uses them            any MCP client can list and call them
you review every description   you still must review every description
                               and every server you connect
```

Recap: MCP shares tools across agents; it does not review them for you, and every connected server adds tokens and names to the context.

## Measuring tool usability

Tool usability is how reliably a model picks the right tool with the right arguments for a given request. You measure it on a fixed set of labelled prompts, before and after each change to a tool definition.

You cannot judge a tool description by reading it. You judge it by what a real model does with it. Build 20 to 50 prompts, each labelled with the expected tool and key arguments, including near misses ("refund" when the right answer is `check_eligibility`, two orders in one message). Run them through the real model with your tool set, and score tool-choice accuracy and argument accuracy separately. A description change that fixes one confusion can create another, which only a fixed set will show.

This is one of the places where a scripted model cannot help, because the behaviour you are testing *is* the model's. The topic's *live* drill does this with a spending cap and recorded responses as the fallback. The numbers are noisy. Run each prompt more than once if you can, and do not trust small differences on small sets. Topic 12 covers paired comparisons properly.

Interview angle: "we measured tool choice on 40 labelled prompts before and after; accuracy on returns-versus-eligibility confusions went from X to Y". Say the size of the set.

```python
LABELS = ["check_eligibility", "create_return", "lookup_order", "check_eligibility", "lookup_order"]
BEFORE = ["create_return", "create_return", "lookup_order", "lookup_order", "lookup_order"]  # recorded choices
AFTER = ["check_eligibility", "create_return", "lookup_order", "check_eligibility", "check_eligibility"]


def accuracy(choices: list) -> float:
    return sum(c == w for c, w in zip(choices, LABELS)) / len(LABELS)


print(accuracy(BEFORE), accuracy(AFTER))
print([i for i, (b, a) in enumerate(zip(BEFORE, AFTER)) if b == LABELS[i] and a != LABELS[i]])
# Output:
# 0.6 0.8
# [4]
```

The new description fixed two prompts and broke prompt 4. Five prompts are far too few to trust; they are here to show the per-prompt diff, which matters more than the headline number.

Recap: measure tool choice on labelled prompts with a real model, before and after every description change, and read the per-prompt diff.

## SDK capability matrix: Claude Agent SDK, OpenAI Agents SDK, LangGraph

An SDK capability matrix compares agent frameworks by the harness features this course cares about (loop, tools, state, pause and resume, permissions, tracing) instead of by syntax.

You now know what a harness needs, so you can read an SDK by asking where each piece lives. The rows below summarise what each project's docs describe, from `SOURCES-CHECK.md` (checked 5 Dec 2026). The **Claude Agent SDK** runs the agent loop for you, with permission modes and allow/deny rules, hooks, subagents, and sessions you can continue, resume or fork. The **OpenAI Agents SDK** has agents, a runner, handoffs between agents, input, output and tool guardrails with tripwires, sessions (including resuming interrupted runs), and tracing. **LangGraph** is a graph runtime: checkpointers save state at each step, threads group runs, interrupts pause for a person, and time travel re-runs from an earlier checkpoint.

These rows describe features, not guarantees. A session or checkpoint lets you resume. It does not by itself give exactly-once side effects (topics 4 and 6). APIs change often. Check the version before you rely on a detail.

Interview angle: pick one SDK and say which harness decisions you would still keep in your own code.

```text
                 Claude Agent SDK        OpenAI Agents SDK        LangGraph
loop             runs it for you         runner                   graph you define
pause / resume   sessions: continue,     sessions; resume         checkpointers, threads,
                 resume, fork            interrupted runs         interrupts, time travel
permissions      permission modes,       guardrails: input,       interrupts before a
                 allow/deny rules, hooks output, tool; tripwires  step (you write the rule)
multi-agent      subagents               handoffs                 (not checked here)
tracing          (not checked here)      tracing                  (not checked here)
still yours      task contract, budgets, approval lifecycle, ambiguous writes, evals
```

Rows from each project's docs as of 5 Dec 2026; re-check before relying on any cell.

Recap: compare SDKs by where each harness decision lives, and keep the decisions about writes, budgets and evals in your own code.
