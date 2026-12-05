# Instrumentation and Trace Design

How to make every agent run visible from day one. The topic covers designing the span tree, correlating it with your own ids, following the OpenTelemetry GenAI conventions (still in Development), mapping to OpenInference, recording tokens and cost, cleaning out sensitive data before export, keeping a JSONL fallback, viewing traces in local Phoenix, and testing the instrumentation itself. It also separates traces from the durable journal and the audit log. Durable state is topic 4.

## Key Points

- **What a trace must answer** — what was asked and done, which steps, why, at what cost, and whether the contract was met.
- **Span tree** — one run span, a span per step, and model (`chat`) and tool (`execute_tool`) spans inside each step. Harness decisions are events.
- **Correlation** — the trace id links spans, the run id links everything the run touched (write it on every side effect), and the case id links eval runs to cases.
- **OpenTelemetry** — set up a provider and exporter once, wrap work in spans, and let the exporter pick the backend. Pass context across threads yourself.
- **GenAI conventions** — in `open-telemetry/semantic-conventions-genai`, status Development (checked 5 Dec 2026). Attributes include `gen_ai.operation.name`, `gen_ai.usage.input_tokens`, `gen_ai.usage.output_tokens`, `gen_ai.tool.name`, `gen_ai.agent.name` and `gen_ai.conversation.id`. Keep the names in one module.
- **OpenInference** — Arize's overlapping conventions on top of OTel (Apache-2.0). Emit neutral fields and map them per backend.
- **Manual versus auto** — auto-instrument libraries; hand-instrument steps, policy decisions, budgets and contract results. Check what auto captures by default.
- **Tokens and cost** — provider-reported usage on model spans; cost under your own prefix with a versioned price table.
- **Sanitising** — drop, mask or keep per field, in a processor before export, recursively, and tested with a planted value.
- **JSONL fallback** — greppable traces with no service; same fields as the backend; never skip error spans.
- **Phoenix** — the course's local viewer: OTLP in, built on OTel and OpenInference, also evals and datasets. Elastic License 2.0: source-available, not open source.
- **Trace versus journal versus audit** — traces may be sampled and dropped; never resume or audit from them.
- **Testing instrumentation** — an in-memory exporter, structural assertions and planted secrets; no exact timings.
- **Swapping backends** — instrument once; keep ids, cases and scores in your own stores; treat backend features as replaceable. Langfuse is mostly MIT, with some separately licensed enterprise parts.

## Example

A structural span test that catches the most common regression, a tool span that lost its parent:

```python
spans = [
    {"id": 1, "parent": None, "name": "invoke_agent", "app.run_id": "r-1"},
    {"id": 2, "parent": 1, "name": "step 1"},
    {"id": 3, "parent": None, "name": "execute_tool lookup_order"},
]
by_id = {s["id"]: s for s in spans}
orphans = [s["name"] for s in spans if s["name"].startswith("execute_tool") and s["parent"] not in by_id]
print(orphans)
# Output:
# ['execute_tool lookup_order']
```

## Prerequisites

- [Agent loop and tool contracts](#16_Agent_Harness_and_Evals/02_Agent_Loop_and_Tool_Contracts), topic 2 of this course.
- [Tracing — what gets captured](#04_LangChain_and_LangGraph/19_LangSmith_Observability/concepts/tracing-what-gets-captured) and [tracing without LangChain](#04_LangChain_and_LangGraph/19_LangSmith_Observability/concepts/tracing-without-langchain) in the LangChain and LangGraph course.
- [Logs and traces](#10_AI_Engineering/10_AI_Engineering_Architecture_and_User_Feedback/concepts/logs-and-traces) in the AI Engineering course, and [distributed tracing](#15_Building_Microservices/10_From_Monitoring_to_Observability/concepts/distributed-tracing-how-it-works) in the microservices course.
