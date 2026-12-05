# Agent Loop and Tool Contracts

The agent loop written by hand behind a model adapter, tested with recorded fixtures and a scripted model, and bounded by budgets. Then tools designed as an interface for a model: task-shaped tools, schemas, an outcome envelope, error classes, output size, schema changes, MCP, and measuring usability with a real model. It ends with a capability matrix for three agent SDKs. Tracing the loop is topic 3.

## Key Points

- **The loop** — call, run tools, append results, repeat, stop. Write it once by hand so every later feature has a place.
- **Adapter contract** — one internal `Turn` type; each provider gets one adapter file. Malformed output becomes a typed error, never a crash.
- **Stop reasons** — branch on them, map every value, send unknown values to an error path. Anthropic's list was checked on 5 Dec 2026: `end_turn`, `max_tokens`, `stop_sequence`, `tool_use`, `pause_turn`, `refusal`, `model_context_window_exceeded`.
- **Pairing** — one result per call id before the next call; order does not matter, ids do. Run calls in parallel only when they are independent reads.
- **Malformed and cut-off output** — send fixable errors back to the model; never run a cut-off tool call; never guess missing arguments.
- **Contract tests** — saved real responses, asserted per adapter. Refresh them on a schedule.
- **Scripted model** — exact, free loop tests, with a call counter. It tests the harness, not the model's judgement.
- **Budgets** — turns, tokens, wall clock and money, checked before every call. A tripped run ends in a named status.
- **Reducer over events** — state is a fold over recorded events. Journal replay is repeatable; calling the model again is not. LangGraph's "replay" re-runs nodes.
- **Agent-computer interface** — tools are the model's whole view of your system; design them and test them like a UI.
- **Names, descriptions, schemas** — unique task names, a "when not to call" line, enums and required fields.
- **Task-shaped tools** — one tool per task step; policy moves from prompt text into tested code.
- **Outcome contract** — one envelope with a fixed status set, including `unknown_outcome` for writes.
- **Error classes** — model-fixable, retryable, needs a person, fatal. The model only sees short, fixable messages.
- **Output size** — needed fields only, capped pages, cursors, filters, and a note when a result is cut.
- **Schema evolution** — additive changes are safe; version breaking ones; paused runs must still validate.
- **MCP** — shares tools across agents. It does not review them, and every server adds tokens and names. Pin the spec revision.
- **Tool usability** — tool-choice accuracy on labelled prompts with a real model. Read the per-prompt diff, not just the total.
- **SDK matrix** — compare where each harness decision lives; budgets, approvals, ambiguous writes and evals stay yours.

## Example

The smallest useful loop test: a script that never stops must end at the cap.

```python
def run(script: list, max_steps: int = 5) -> tuple:
    calls = 0
    for _ in range(max_steps):
        stop = script[calls]
        calls += 1
        if stop != "tool_use":
            return "done", calls
    return "stopped_step_cap", calls


print(run(["tool_use", "end_turn"]), run(["tool_use"] * 100))
# Output:
# ('done', 2) ('stopped_step_cap', 5)
```

## Prerequisites

- [Harness architecture and task contracts](#16_Agent_Harness_and_Evals/01_Harness_Architecture_and_Task_Contracts), topic 1 of this course.
- [Reason → Act → Observe](#04_LangChain_and_LangGraph/09_The_ReAct_Loop/concepts/reason-act-observe), [bounding the loop](#04_LangChain_and_LangGraph/10_Agents/concepts/bounding-the-loop) and [tool errors and recovery](#04_LangChain_and_LangGraph/08_Tools_and_Tool_Calling/concepts/tool-errors-and-recovery) in the LangChain and LangGraph course.
- [Tool selection](#10_AI_Engineering/06_RAG_and_Agents/concepts/tool-selection) and [tool failures](#10_AI_Engineering/06_RAG_and_Agents/concepts/tool-failures) in the AI Engineering course.
