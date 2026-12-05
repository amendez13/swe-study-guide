# Agent Harnesses, Evals and Observability

Learn to build the code around a model that turns it into a working agent, and to prove that agent does its job. The harness is the loop, the tools, the state, the limits and the recovery paths. The evals and traces are how you see what the harness did, why it failed, and whether a change made it better. All explanations, examples, snippets and drills are original. They lean on the public documentation of the systems they name, such as the Anthropic and OpenAI APIs, the Claude Agent SDK, the OpenAI Agents SDK, LangGraph, the Model Context Protocol, OpenTelemetry, Arize Phoenix, Langfuse and Inspect.

## Who this is for

A backend engineer who has finished the AI Engineering course and the LangChain and LangGraph course. This course links to their cards instead of repeating them, and starts one level deeper.

## How to use this course

1. Read a concept card. Each card defines the idea, explains how it works in real systems, weighs the trade-offs, says what an interviewer will probe, and ends with a one-line recap.
2. Run the snippet on the card and change one thing to see what breaks.
3. Open the Drills tab and answer each drill before you read its answer. Drills link back to the card they test.
4. Use the Notes tab as a one-page review before an interview.

## Course plan

- [Part 1 · A measured harness](#16_Agent_Harness_and_Evals/01_Harness_Architecture_and_Task_Contracts), topics 1–3
  - [1. Harness architecture and task contracts](#16_Agent_Harness_and_Evals/01_Harness_Architecture_and_Task_Contracts): workflow or agent, a testable contract, baseline checks
  - [2. Agent loop and tool contracts](#16_Agent_Harness_and_Evals/02_Agent_Loop_and_Tool_Contracts): a hand-written loop, adapter contract tests, tools as an interface
  - [3. Instrumentation and trace design](#16_Agent_Harness_and_Evals/03_Instrumentation_and_Trace_Design): correlated, cleaned and tested spans
- Part 2 · Durable and safe execution, topics 4–7: durable state, permissions and approvals, failure recovery, context engineering
- Part 3 · Evals, topics 8–10: error analysis and datasets, outcome and trajectory evaluation, judge design and validation
- Part 4 · Scale, release and improve, topics 11–13: long-running harnesses, experiments and regression gates, monitoring and improvement

Topics 4 to 13 are planned and not written yet.

## The capstone

One agent runs through the whole course: a **returns-desk simulator** that looks up orders and files return requests against a local SQLite database. It is a simulator. No real customers, orders or payments are involved. Each topic adds one layer: a task contract, a loop, traces, durable state, approvals, recovery, context limits, evals and release gates.

Starter code and fixtures will live in a planned companion repository (suggested name `amendez13/agent-harness-capstone`). It does not exist yet. Until it does, every drill describes the data it needs inline.

## Runnable examples

Most snippets need only Python 3 and its standard library. Save a snippet as `snippet.py` and run `python3 snippet.py`; the expected output is in the `# Output:` comment at the end. The model is replaced by a scripted stand-in, so the snippets need no API key and no network. Snippets that call a real provider or SDK are marked "not run" and give the date their API was checked.

A few drills are marked *live*. They call a real model with a spending cap of US$2 per drill run. With no API key set, use the recorded fallback the drill describes. No live drill is needed to finish the course.
