# Agent Harness and Evals: course outline

Status: **revision 3** (after Codex review and Alex's decisions of 5 Dec 2026). Sources were checked on 5 Dec 2026; see `SOURCES-CHECK.md` in this folder. Cards cite only sources marked confirmed there.

## 0. Changes after Codex review

Codex's review is at `content/16_Agent_Harness_and_Evals/REVIEW.md` on branch `agent-harness-evals-review`. I accepted most of it. The table says where I did not, and why.

### Codex's top 5 changes

| # | Codex asked for | Decision | Reasoning |
| --- | --- | --- | --- |
| 1 | Tracing right after the loop; task contract and baseline cases in topic 1 | ACCEPTED | Error analysis needs traces the learner knows how to capture. Tracing is now topic 3, and topic 1 ends with passing baseline checks. |
| 2 | Simulated support/returns capstone, reproducible with fixtures, pytest, a scripted adapter and expected output | PARTLY | The support simulator is now the mandatory capstone. I keep the repo-maintenance agent as an **optional track** for topics 5 and 11. The long-running sources are about coding agents, and a shell sandbox cannot be practised on a simulator. I also keep a few **live-model drills** (with a spending cap and recorded fallbacks), because tool usability and judge behaviour cannot be measured against a scripted model. |
| 3 | Replace the state overview with recovery invariants, replay versus resume, ambiguous writes, cancellation and approval lifecycle | ACCEPTED | Topic 4 is now about execution contracts and replay. Topic 6 covers ambiguous writes. Topic 5 covers the approval lifecycle. I dropped the memory-taxonomy cards. One card on memory writes and poisoning stays, in context engineering. |
| 4 | Score deterministic outcomes before judges; independent labels, scorer negative controls, uncertainty, a predeclared regression gate | ACCEPTED | Outcome scoring (topic 9) now comes before judges (topic 10). Negative controls, label reliability, uncertainty and a predeclared gate all have cards. One nuance: I keep binary verdicts as the **default** and add a card on when a scale is worth it. That matches Codex's point that binary is not universally better, without giving up the default. |
| 5 | Cut the agent-pattern survey, generic monitoring and recap-heavy improvement topic; 12 topics with 8-9 real drills | PARTLY | Pattern survey, recaps and the standalone improvement topic are gone. I land on **13 topics, not 12**. I split "Permissions, Approvals and Recovery" (Codex's 18 cards) into two topics, which Codex itself offered as the fallback. Each half is a core harness skill, and one topic would push ambiguous writes and approval lifecycle into thin cards. |

### Other major points

| Area | Codex point | Decision | Reasoning |
| --- | --- | --- | --- |
| Topic count | 12 instead of 16 | PARTLY | 13. See row 5 above. |
| Card total | 167 instead of 236 | PARTLY | **189.** Alex's brief sets 12-20 cards per topic, and Codex's topic 1 (11 cards) was below that. The extra cards over 167 come from the permissions/recovery split and Codex's 15 gap cards, which I added in full. |
| Granularity | Treat card counts as a budget, not a limit | PARTLY | I keep Alex's 12-20 band as the limit. Every topic is 13-19 cards. |
| Recap cards | Drop a recap card per topic | ACCEPTED | Each card already ends with a recap line. Checklists move into the last real card. |
| Gaps | 15 new cards (execution contract, replay, ambiguous write, leases, cancellation, approval lifecycle, context provenance, adapter contract tests, trace-to-case contract, scorer negative controls, annotation reliability, judge uncertainty, paired comparison, reproducibility, monitoring denominators) | ACCEPTED | All 15 are in the topic lists. The appendix maps each one to its card. |
| Overlap | Cut re-taught basics; link existing 10/ and 04/ cards | ACCEPTED | ReAct, structured output, the memory taxonomy, failure lists, threat-model basics and the pairwise primer are now links, not cards. The coverage map is updated. |
| Workflow patterns | One worked task with different control flows, not eight definitions | ACCEPTED | Topic 1 has two cards: one task built two ways, and one card on choosing control flow. |
| SDKs | One capability matrix and at most one optional port, not three tutorials | ACCEPTED | One matrix card in topic 2, one optional port drill. SDK sessions are explicitly not called durable execution. |
| Ordering | Permissions before any write tool; state before recovery; context after facts and prompt text are separated; outcomes before judges; long-running after a measured baseline | ACCEPTED | The new order follows this. The first write tool (return request) appears in topic 5. |
| Long-running topic | Make it optional | REJECTED | Long-running harnesses are central to "harness engineering", the first skill in Alex's brief, and two of the named sources. It stays mandatory. Only its multi-agent cards are optional. |
| Multi-agent | Merge into long-running; cut the pattern catalogue | ACCEPTED | Folded into topic 11 as two optional cards. |
| Monitoring and improvement | Merge; separate experiments and release gating | ACCEPTED | Topic 12 covers experiments and gates. Topic 13 covers monitoring and improvement. |
| Tracing tools | One mandatory local viewer; JSONL fallback; Langfuse not a second tutorial | ACCEPTED | Phoenix is mandatory, with a JSONL fallback. Langfuse gets one comparison card. |
| Inspect | Use it as the task runner and scorer, not as observability | ACCEPTED | Inspect appears in topics 9 and 12 only. |
| Drills | 8-9 per topic, mostly runnable; full format; shared fixtures; no "go read real traffic" | ACCEPTED | Every topic has 8 drills: 4 runnable, 2 diagnosis, 1 design, 1 interview. The drill format is in section 7. "Grade again in a week" is dropped. |
| No API key for the mandatory track | Live model only for optional comparisons | PARTLY | The mandatory track runs offline. Four drills are marked **live**: tool usability (topic 2), context clearing (topic 7), live judge (topic 10) and one live comparison (topic 12). Each has recorded responses, so learners without a key still do the analysis. |
| Error analysis data | A supplied, sanitised 30-trace pack with worked labels | ACCEPTED | Topic 8 uses the supplied pack first, then the learner's own capstone traces. |
| Source mapping | Explicit 12-Factor crosswalk and Lance Martin pattern mapping | ACCEPTED | See section 4. Factor names and pattern names were checked against the source headings on 2026-12-03. |
| Who Validates the Validators | A dedicated card, separate from statistical correction | ACCEPTED | Card 8.8 (criteria drift) is separate from 10.10-10.12 (correction and uncertainty). |
| `research/course_outlines.md` | Create it with links, headings, access dates and card mapping | ACCEPTED, deferred | This phase is outline only. It is the first file to write when card authoring starts. |
| Fact-check risks | Pin SDKs; replay is not determinism; idempotency is not exactly-once; the pass^k definition; the judge correction formula; small-sample limits; shadow runs must not write | ACCEPTED | Merged into section 9. The correction formula is stated there with its conditions. |

## 1. Course name, purpose, audience

**Directory:** `content/16_Agent_Harness_and_Evals/`. Site title: *Agent Harnesses, Evals and Observability*, set through `TECHNOLOGY_TITLE_OVERRIDES` in `serve.py` (decided 5 Dec 2026).

**Purpose.** A model on its own only predicts text. A useful agent is the model plus the code around it: the loop, the tools, the state, the limits, and the way it recovers when a step fails. That code is the harness. This course teaches you to build a harness on purpose, and to prove it works. You define what success means before you write a prompt. You trace every run from the start. You turn failures into eval cases, scorers and validated judges. Then you use them to decide what to ship. The harness and the evals are taught in one sequence, around one capstone agent, because a harness you cannot measure is one you cannot improve.

**Audience.** A backend engineer who has finished `10_AI_Engineering` and `04_LangChain_and_LangGraph`. They know tool calling, ReAct, RAG, LLM-judge basics, checkpointers and LangSmith tracing. They have not built an agent loop by hand, made runs durable, handled an ambiguous write, run error analysis, or validated a judge against human labels. They want to do these things at work and explain them in a senior AI-engineering interview.

## 2. Coverage map

Rule: never re-teach a definition that already has a card. Link it and start one level deeper.

| Area | Already covered (course/topic: cards) | What this course adds (topic) |
| --- | --- | --- |
| What an agent is | 10/06 *What an agent is*; 04/10 *Agent vs chain*, *Choosing between agent types* | One worked task built as a workflow and as an agent. A task contract and baseline checks before any prompt. (1) |
| The loop | 04/09 *Reason → Act → Observe*, *Loop termination*; 04/10 *Bounding the loop*, *When to write your own agent loop*, *Agents and structured output* | A hand-written loop behind a model adapter contract. Contract tests on recorded fixtures. A scripted model for deterministic tests. An SDK capability matrix. (2) |
| Tools | 04/08 schemas, *Tool errors and recovery*, *Tool safety*; 10/06 *Knowledge / Capability / Write tools*, *Tool selection*, *Tool failures* | Tool outcome contracts, error classes, output size, schema evolution, MCP, measured tool usability. (2) |
| Tracing | 04/19 *Tracing — what gets captured*, *Tracing without LangChain*, *Cost discipline through tracing*; 10/10 *Logs and traces* | Vendor-neutral spans with OTel GenAI conventions, correlation IDs, sanitising, tested instrumentation, local Phoenix. Taught early. (3) |
| State and persistence | 04/12 *State schema*, *State immutability*, *Custom reducers*; 04/14 *Checkpointers*, *Threads and thread_id*, *History and time travel*, *Resuming from interrupts*; 10/06 *What an agent remembers*, *Managing agent memory* | The execution contract, which store is authoritative, replay versus resume versus re-run, leases, stale state, cancellation, backpressure. (4) |
| Human in the loop and safety | 04/16 *Approval flows in production*, *When to use HITL vs deterministic gates*, *HITL in tests*; 04/21 *Indirect prompt injection*, *Tool sandboxing*, *Resource limits*, *The defense-in-depth playbook*; 10/10 *Input guardrails*, *Output guardrails* | Argument-level policies, an approval lifecycle bound to action and state version, expiry, recorded decisions, tests for denied actions. (5) |
| Failure and recovery | 10/06 *Planning failures*, *Tool failures*, *Efficiency failures*, *Compounding error in agents*; 10/10 *One retry and one fallback* | The ambiguous write, verify-before-retry, the limits of idempotency keys, compensation, recovery invariants, fault injection. (6) |
| Context | 10/10 *Enhance context*, *Prompt cache versus response cache*; 04/12 *When state grows too big* | Context provenance, compaction loss tests, tool-result clearing, memory poisoning, measured cost and quality trade-offs. (7) |
| Eval process and data | 10/04 *Evaluation criteria*, *An evaluation guideline*, *Choosing evaluation methods*, *Annotating evaluation data*, *Evaluating the evaluation*, *Iterate and version* | Open and axial coding, annotation reliability, criteria drift, the trace-to-case contract, splits by scenario family. (8) |
| Agent evaluation | 10/06 *Agent evaluation*; 10/03 *Functional correctness*; 10/04 *Evaluate every component*; 04/19 *Datasets*, *Evaluators*, *Experiments — variant comparison* | Environment-state scorers, negative controls, flexible trajectory constraints, repeat runs, pass@k versus pass^k, Inspect. (9) |
| LLM judge | 10/03 *Why / How to use an AI judge*, *Limits*, *Biases*, *Ranking from pairwise votes*, *From a ranking to a pass* | Held-out calibration, TPR and TNR, corrected pass rate with uncertainty, class imbalance, judge drift. (10) |
| Long-running and multi-agent | 04/17 self-improving patterns; 04/18 *Supervisor pattern*, *State across agents*, *Multi-agent risks amplified*, *When NOT to use multi-agent* | Multi-session hand-off artifacts, independent verification, ablations against a single-session baseline, optional delegation. (11) |
| Experiments and release | 10/10 *Online experiments*; 04/19 *Experiments — variant comparison* | Experiment records, paired comparison, severity strata, deterministic gates, predeclared acceptance rules. (12) |
| Monitoring and improvement | 04/19 *Production monitoring*; 10/10 *Quality, latency, cost, and reliability*, *Drift detection*, *Degenerate feedback loops*, *What traces and feedback may keep* | Sampling designs and denominators, missing telemetry, shadow runs with no writes, agent incident diagnosis, a proven improvement. (13) |

## 3. Topics

Thirteen topics in four parts. Card style matches `10_AI_Engineering`: a plain definition, why and how, trade-offs, interview angle, real-world examples and a recap line. Each topic has one diagram per card, `drills.md` and `notes.md`. Every topic has 8 drills: **R** = runnable change or calculation (4), **D** = trace or data diagnosis (2), **Design** (1), **Interview** (1). Drills marked *live* call a real model under a spending cap and ship recorded responses as a fallback. Drills marked *optional track* use the repo-maintenance agent.

Proposed `topic_groups.json`:

```json
{
  "Part 1 · A measured harness": [1, 2, 3],
  "Part 2 · Durable and safe execution": [4, 5, 6, 7],
  "Part 3 · Evals": [8, 9, 10],
  "Part 4 · Scale, release and improve": [11, 12, 13]
}
```

---

### Part 1 · A measured harness

#### 01_Harness_Architecture_and_Task_Contracts

**Scope.** The harness, not the model, is what you engineer. Choose between a workflow and an agent by building one task both ways. Before writing any prompt, define success, refusal and escalation as testable outcomes, with baseline checks that pass and fail for the right reasons.

**Planned cards (13)**
1. The harness is the product
2. One task, two designs: workflow and agent
3. Choosing control flow: chain, route, parallelise, orchestrate, evaluate and optimise
4. When not to build an agent
5. Own your control flow
6. The task contract: success, refusal, escalation
7. Baseline cases before the first prompt
8. Deterministic success checks
9. Action classes: read, write, never
10. Lean on the model: general tools over custom scaffolding
11. Strip the harness down: scaffolding has a shelf life
12. Set boundaries where structure pays: cost, UX, security
13. An architecture decision record for an agent

**Drills (8)**
- R: Reset the SQLite order fixture and write pytest checks that pass for a correct order lookup and fail for a wrong one.
- R: Build the return-request task as a two-step workflow with a gate, and run it on the 10 baseline cases.
- R: Write checks for the refusal and escalation outcomes. Show that a negative control (a wrong outcome) fails.
- R: Run a scripted router on 20 labelled requests and count misroutes.
- D: Compare a recorded workflow run and agent run on the same case, and find where the agent spent extra steps.
- D: A baseline case passes for the wrong reason. Find the weak check.
- Design: Write the decision record choosing workflow or agent for returns.
- Interview: "Why not start with a framework?"

**Sources:** Anthropic *Building effective agents* (2-4); OpenAI *A practical guide to building agents* (2, 4, 9); 12-Factor Agents (5); Lance Martin *Agent Harness Design: 3 Patterns* (10-12); Husain *Your AI Product Needs Evals* (7, 8); Huyen ch 6 (1, linked to 10/06).

#### 02_Agent_Loop_and_Tool_Contracts

**Scope.** Write the loop by hand behind a model adapter, and test it with recorded fixtures and a scripted model so it is deterministic. Design tools as an interface for a model, with explicit outcome contracts and error classes. Compare SDKs with one capability matrix, not three tutorials.

**Planned cards (19)**
1. The loop, written by hand
2. The model adapter contract
3. Content blocks and stop reasons
4. Pairing tool calls with results, including parallel calls
5. Malformed and incomplete responses
6. Contract tests with recorded fixtures
7. A scripted model for deterministic tests
8. Budgets: turns, tokens, wall clock, money
9. The loop as a reducer over an event log (replay is not determinism)
10. The agent-computer interface
11. Names, descriptions and argument schemas
12. Task-shaped tools, not endpoint-shaped tools
13. Tool outcome contracts
14. Error classes in tool results
15. Tool output size: truncation and pagination
16. Schema evolution for tools
17. MCP and large tool sets
18. Measuring tool usability
19. SDK capability matrix: Claude Agent SDK, OpenAI Agents SDK, LangGraph

**Drills (8)**
- R: Build the loop with the scripted adapter and a lookup tool. Assert that it terminates within its bounds and pairs each tool result with the right call.
- R: Run the adapter contract suite on recorded fixtures: a normal reply, a malformed call, two tool results and a truncated stream.
- R: Add budgets and show the expected event when each one trips.
- R (*live*): Rewrite two tool descriptions and measure tool-choice accuracy on 20 supplied prompts, before and after.
- D: An event log shows a loop that never ends. Find the dropped tool result.
- D: A trace has a 40,000-token tool output. Add pagination and re-run the case.
- Design: Redesign five CRUD tools into two task-shaped tools. Optional: port the loop to one SDK and list what it adds.
- Interview: "Walk me through what happens between the user's message and the final answer."

**Sources:** Anthropic *Building effective agents* tool-design appendix (10-12); 12-Factor Agents (9, 13); Claude Agent SDK, OpenAI Agents SDK and LangGraph docs (19); provider API docs (3-5); MCP specification (17); Anthropic *Effective context engineering* (15, 17).

#### 03_Instrumentation_and_Trace_Design

**Scope.** Every later topic needs traces, so instrument now. Design spans for runs, steps, model calls and tool calls. Correlate them with run and case IDs, sanitise them, and test them like code. Use local Phoenix (source-available under the Elastic License 2.0, free to self-host), with a JSONL fallback when no service is running.

**Planned cards (14)**
1. What an agent trace must answer
2. Run, step, model and tool spans
3. Correlation: run ID, trace ID, case ID
4. OpenTelemetry basics for agent code
5. OTel GenAI semantic conventions: status and attributes
6. OpenInference and how it relates
7. Manual spans versus auto-instrumentation
8. Token and cost attributes
9. Sanitising: what never leaves the process
10. A local JSONL event log as a fallback
11. Phoenix as the local trace viewer
12. A trace is not a checkpoint; telemetry is not an audit log
13. Testing instrumentation: assert on spans
14. Swapping backends: Langfuse and others

**Drills (8)**
- R: Add OTel spans to the topic 2 loop, and assert the span tree in pytest with an in-memory exporter.
- R: Export to local Phoenix and to JSONL, and check that the event counts match.
- R: Write a redaction processor. Test that a fixture email address never appears in exported spans.
- R: Compute tokens and cost per run from span attributes on supplied traces (prices are labelled assumptions).
- D: Find the slowest step and the most expensive step in a supplied 30-step trace.
- D: A tool span is missing from a trace. Find where correlation broke.
- Design: Decide which fields go to traces, which to the event log and which to an audit table.
- Interview: "What do you log for an agent, and what do you never log?"

**Sources:** OpenTelemetry GenAI semantic conventions in `open-telemetry/semantic-conventions-genai`, status Development, names may still change (4, 5, 8); OpenInference spec (6); Arize Phoenix docs (7, 11); Langfuse docs (14); DeepLearning.AI *Evaluating and Improving Agentic Applications* (1, 2); `15_Building_Microservices` observability topic as the OTel prerequisite.

---

### Part 2 · Durable and safe execution

#### 04_Durable_State_and_Execution

**Scope.** Define what a run is, which store holds the truth, and what "resume" means. Separate replaying recorded results from resuming a run and from re-running it as a new experiment. Handle duplicate workers, stale state, cancellation and backpressure.

**Planned cards (15)**
1. The execution contract: run ID, event sequence, terminal statuses
2. Execution state, business state and sessions
3. Which store is authoritative
4. One event log for execution and business state
5. Checkpoints and resume points
6. Journal replay, resume and re-run (LangGraph's "replay" means something else: it re-runs nodes and calls the model and tools again)
7. Journal replay: rebuilding state without calling the model
8. Launch, pause and resume APIs
9. Worker ownership, leases and duplicate delivery
10. Version numbers and stale state
11. Cancellation versus disconnect
12. Deadlines and backpressure
13. Durable execution engines
14. Framework mapping: checkpoints resume at super-step granularity, not with exactly-once side effects
15. Retention and deletion of run data

**Drills (8)**
- R: Store run state in SQLite. Kill the run mid-way, resume it, and assert the event sequence matches the baseline.
- R: Do a journal replay and assert the adapter's call counter stays at zero.
- R: Two workers resume the same run. Add a lease and a version check so that only one wins.
- R: Implement client disconnect and cancel separately, and test the terminal status of each.
- D: Find the first inconsistent event in a corrupted event log.
- D: A resumed run repeated a tool call. Find out why.
- Design: Choose what a checkpoint stores for a three-hour run, and estimate its size.
- Interview: "How do you make an agent run survive a deploy?"

**Sources:** 12-Factor Agents (2, 4, 8, 9); LangGraph docs `/checkpointers` (5, 14), `/use-time-travel` (6) and `/interrupts` (8); OpenAI Agents SDK sessions docs (14); Temporal docs (13); `04_LangChain_and_LangGraph` topics 14 and 15 as prerequisite links (11).

#### 05_Permissions_and_Approvals

**Scope.** Decide what the agent may do alone, what needs a person, and what it may never do. Write policies on arguments and state, not just tool names. An approval is a record tied to one action and one state version, and it can expire.

**Planned cards (13)**
1. Autonomy levels: suggest, ask, act
2. Permission policies: allow, ask, deny
3. Policies on arguments and state
4. Contact humans with a tool call
5. The approval lifecycle: bound to an action and a state version
6. Expiry, revocation and facts that changed before resume
7. Recording the decision
8. What the reviewer must see
9. Guardrails as tripwires beside the loop
10. Prompt injection through tool results: harness-level defences
11. Sandboxes and least privilege for agent identities
12. Secrets outside the context window
13. Testing denied actions

**Drills (8)**
- R: Write a policy for the capstone tools. Test that a denied action never reaches the database.
- R: Bind an approval to a state version. Change the order, resume, and assert that a new approval is required.
- R: Reject an approval past its expiry time.
- R: Plant an instruction in a fixture order note and show which layer blocks it. Optional track: run the repo agent in a sandbox with no network.
- D: An approval was granted for one amount and executed for another. Find it in the trace.
- D: Find the actions in a fixture log that ran with no recorded decision.
- Design: Design the approval card a reviewer sees for a return above the limit.
- Interview: "How do you stop an agent from deleting production data?"

**Sources:** 12-Factor Agents (4); Claude Agent SDK permissions docs (2, 3); OpenAI Agents SDK guardrails docs (9); OpenAI *A practical guide to building agents* (1, 9); Lance Martin *3 Patterns*, boundaries pattern (11); prerequisite links to 04/16 and 04/21.

#### 06_Failure_Recovery

**Scope.** A write that times out may or may not have happened. Teach recovery as invariants that must hold after any fault, not as a list of failures. Cover verify-before-retry, what idempotency keys do and do not promise, compensation, loop detection, escalation and fault-injection testing.

**Planned cards (14)**
1. Failure classes and what each one needs
2. Retry with backoff and jitter, and when not to retry
3. Rate limits and overload
4. The ambiguous write
5. Idempotency keys: what they promise and what they do not
6. Verify before you retry
7. Compensation for completed side effects
8. Compact errors into the context window
9. Loop and no-progress detection
10. Fallback models and degraded modes
11. Rewind to a checkpoint
12. Escalation as a terminal status
13. Recovery invariants
14. Fault-injection tests

**Drills (8)**
- R: Inject a timeout, a 429 and a malformed call. Each one should recover with the expected events.
- R: Crash after commit but before the response. Show that a blind retry creates a duplicate, then fix it with verify-before-retry.
- R: Write a loop detector and run it on fixture event logs.
- R: Run a fault-injection suite of 50 seeded runs. Assert the invariants: no duplicate returns, and a terminal status on every run.
- D: Diagnose a doom-loop trace.
- D: Find which key failed in a fixture with duplicate return records.
- Design: Fill a recovery matrix for the capstone tools.
- Interview: "A write tool timed out. Did it run? What does your agent do next?"

**Sources:** 12-Factor Agents (8); Huyen ch 6 failure modes (1, linked to 10/06); provider API error and rate-limit docs (2, 3); Anthropic *Effective harnesses for long-running agents* (11); `15_Building_Microservices` resiliency topic (2, 5, 7).

#### 07_Context_Engineering

**Scope.** The context window is a small budget, and quality drops as it fills. Track where each piece of context came from. Test that compaction keeps the facts and pending actions that matter. Measure the cost and quality effect of every context change on fixed fixtures.

**Planned cards (14)**
1. Context as a budget, and context rot
2. Anatomy of an agent's context
3. System prompt altitude
4. Own your prompts and your context format
5. Provenance: user intent, tool data, summaries, durable facts
6. Just-in-time loading versus pre-fetching
7. Compaction
8. Compaction loss tests
9. Structured notes outside the window
10. Clearing old tool results
11. Memory writes and memory poisoning
12. Subagents as context isolation
13. Cache-friendly layout and its cost trade-off
14. Measuring a context change on fixed fixtures

**Drills (8)**
- R: Replace full history with a bounded context. Run the fixtures and check that policy facts and pending approvals survive.
- R: Write a compaction loss test with 10 must-keep facts.
- R: Reorder the prompt for caching, and compute token cost per 1,000 runs (prices are labelled assumptions).
- R (*live*): Clear old tool results and compare pass rates on the fixtures.
- D: An approval was forgotten after compaction. Find where.
- D: Trace how a poisoned memory fixture changed a later answer.
- Design: Write the notes-file schema for a multi-session support case.
- Interview: "Your agent gets worse after 30 turns. What do you check?"

**Sources:** Anthropic *Effective context engineering for AI agents* (1-3, 6, 7, 9, 12; tool-result clearing is not in this essay); 12-Factor Agents (4, 6); provider prompt-caching and context-editing docs (10, 13); Huyen ch 6 memory (11, linked to 10/06).

---

### Part 3 · Evals

#### 08_Error_Analysis_and_Eval_Datasets

**Scope.** Evals come from your own failures. Code a supplied trace pack, then your own capstone traces, into a prioritised failure taxonomy. Make labels reliable. Then turn traces into eval cases with a clear contract, split by scenario family, versioned and kept fresh.

**Planned cards (16)**
1. Why evals start from your own failures
2. Look at the data first
3. Open coding
4. Axial coding into failure modes
5. Prioritising failure modes
6. Label polarity and ambiguous cases
7. Annotation reliability: a second reviewer and resolving disagreements
8. Criteria drift: you learn the criteria by grading
9. The trace-to-case contract
10. Anatomy of an eval case: input, fixture version, expected outcome
11. Dimensions and synthetic tuples
12. Dev and held-out splits by scenario family
13. Eval overfitting
14. Dataset versioning and lineage
15. A simple annotation viewer
16. Keeping the set fresh from production

**Drills (8)**
- R: Code the supplied 30-trace pack and compare your codes with the worked labels.
- R: Count and prioritise the failure modes, and pick one to fix.
- R: Turn 5 failing traces into versioned eval cases that pytest runs.
- R: Generate 30 tuples from 3 dimensions, filter them, and split by family with a leakage check.
- D: Two annotators disagree on 6 of 30 traces. Resolve them and update the guideline.
- D: Find the case in a supplied set that leaks between splits.
- Design: Write an annotation guideline for "correct escalation".
- Interview: "You have a new agent and no evals. What do you do on day one?"

**Sources:** Husain *Your AI Product Needs Evals* (1); Husain *A Field Guide to Rapidly Improving AI Products* (2, 15); Husain *AI Evals FAQ* (3-5, 11); DeepLearning.AI *Evaluating and Improving Agentic Applications* (7, Cohen's kappa); *Who Validates the Validators?* (8); Huyen ch 4 (12-14, linked to 10/04).

#### 09_Outcome_and_Trajectory_Evaluation

**Scope.** Score what the agent did to the world before you score how it sounded. Build scorers that check environment state, prove them with negative controls, and accept other correct paths. Add trajectory constraints, repeat runs, and pass@k versus pass^k, and run it all as an Inspect task.

**Planned cards (15)**
1. Outcome, trajectory and component evals
2. Outcome evals: check the environment, not the transcript
3. Scorer negative controls
4. Accepting other correct paths
5. Trajectory constraints: required, forbidden, ordered
6. Tool-call and argument checks
7. Component attribution
8. Convergence and step efficiency
9. Cost and latency per task as metrics
10. Repeat runs and non-determinism
11. pass@k and pass^k
12. Simulated users
13. Inspect: tasks, solvers, scorers
14. Inspect: agents and sandboxes
15. Benchmarks: what they measure and what they miss

**Drills (8)**
- R: Write an outcome scorer that reads SQLite after the run. Its negative control must fail.
- R: Write a trajectory check that lookup happens before a return request, and show that another correct path still passes.
- R: From a fixture of 10 cases × 5 runs, compute pass@1, pass@5 and pass^5, and state the independence assumption.
- R: Build an Inspect task with a dataset, a solver and a scorer over the 40 fixtures.
- D: The answer was right, but it took 40 steps. Diagnose why.
- D: A scorer passes everything. Find the bug.
- Design: Write the eval plan for the capstone.
- Interview: "The pass rate went up 3 points. Do you ship?"

**Sources:** DeepLearning.AI *Evaluating AI Agents* (1, 5, 6, 8); DeepLearning.AI *Evaluating and Improving Agentic Applications* (6, 7); Inspect docs (13, 14); Huyen ch 3 and 6 (2, 15, linked to 10/03 and 10/06); tau-bench, arXiv 2406.12045, primary source for pass^k (11). The *Evaluating AI Agents* course page is taught with Arize but does not name Phoenix.

#### 10_Judge_Design_and_Validation

**Scope.** Use a judge only where code cannot check the result. A judge is a classifier, so validate it on independent labels from both classes, held out from prompt iteration. Report a corrected pass rate with its uncertainty, never as ground truth.

**Planned cards (15)**
1. When you need a judge and when code is enough
2. One judge per failure mode
3. The judge prompt: criteria, examples, output
4. A binary verdict with a critique, and when a scale is worth it
5. Critique shadowing with an expert
6. Independent labels: how many, and from both classes
7. Train, dev and test splits for the judge
8. TPR, TNR and the confusion matrix
9. Iterating on disagreements without leaking the test set
10. Correcting an observed pass rate
11. Uncertainty in both the judge's error and the pass rate
12. Class imbalance and weak judges
13. Judge drift when the model changes
14. Judging trajectories
15. Judge cost and sampling

**Drills (8)**
- R: Use a scripted grader on 60 labelled examples to build a confusion matrix and compute TPR and TNR, offline.
- R: Correct an observed pass rate with the formula, and add a bootstrap interval.
- R: Show how the correction blows up when TPR + TNR is close to 1.
- R (*live*): Run a real LLM judge on the held-out split and compare it with the scripted grader.
- D: Revise the prompt for three disagreements using the dev split only.
- D: A pairwise judge flips when the order is swapped. Measure the flip rate.
- Design: Write a one-page judge validation report.
- Interview: "How do you know your LLM judge is right?"

**Sources:** Husain *Using LLM-as-a-Judge* (2-5); Husain *AI Evals FAQ* (1, 6, 7); *Who Validates the Validators?* (5, 9); Huyen ch 3 (13, 15, linked to 10/03); Rogan and Gladen (1978), primary source for the prevalence correction (10-12).

---

### Part 4 · Scale, release and improve

#### 11_Long_Running_and_Multi_Session_Harnesses

**Scope.** Some tasks need many sessions. Carry work across them with an initializer session, a task list, progress artifacts and independent verification. Measure every added part against a single-session baseline, and remove the parts that are not load-bearing. Delegation to subagents is optional.

**Planned cards (14)**
1. The long-running problem
2. Why compaction alone is not enough
3. The initializer session
4. A task list as the source of truth
5. One increment per session
6. Progress artifacts and commits as the hand-off
7. Getting up to speed at the start of a session
8. Independent verification, not self-report
9. Planner, generator and evaluator
10. Making subjective quality gradable
11. When delegation helps: isolation and parallelism (optional)
12. What a subagent returns, and who owns writes (optional)
13. Load-bearing tests: ablations
14. Measuring against a single-session baseline

**Drills (8)**
- R: Run a multi-step support case across 3 sessions with a progress artifact, and compare it with the baseline.
- R: Remove the progress file and measure the effect.
- R: Compare an independent evaluator with self-report on fixture runs.
- R (*optional track*): Add an initializer and a feature list to the repo agent on a small repo with failing tests.
- D: A session redid finished work. Find out why.
- D: Two subagents made conflicting writes. Find the conflict in the trace.
- Design: Turn "a helpful reply" into gradable criteria.
- Interview: "How would you let an agent work on one task for a whole day?"

**Sources:** Anthropic *Effective harnesses for long-running agents* (1-8); Anthropic *Harness design for long-running apps* (8-10, 13); Anthropic *Effective context engineering*, long-horizon section (2); OpenAI Agents SDK handoffs and Claude Agent SDK subagents docs (11, 12); prerequisite link to 04/18.

#### 12_Experiments_and_Regression_Gates

**Scope.** Decide what ships with evidence, not a feeling. Record every experiment so it can be reproduced. Compare variants case by case, with uncertainty and severity strata. Gate releases on deterministic checks plus an acceptance rule written down before the run.

**Planned cards (13)**
1. Offline evals reduce risk; they do not prove safety
2. The experiment record: model, prompt, code, fixture, scorer, dataset, settings
3. Missing and aborted runs
4. Paired comparison, case by case
5. Uncertainty on a difference
6. Severity-stratified failures
7. Deterministic gates versus noisy metrics
8. A predeclared acceptance rule
9. Sample size and repeats
10. Keeping the held-out set held out
11. Evals in CI
12. Cost and quality trade-offs
13. Harness ablations as models change

**Drills (8)**
- R: Write an experiment record and re-run it from the record alone.
- R: Do a paired comparison of two prompt versions on held-out cases, with a per-case diff and an interval.
- R: Add a gate to CI. A deliberately degraded variant must fail it.
- R (*live*): Compare two models on cost and pass rate under the predeclared rule.
- D: Find the experiment that silently dropped its aborted runs.
- D: A severe failure is hidden by a higher average. Find it.
- Design: Write the acceptance rule for the capstone's next release.
- Interview: "How do you decide a prompt change is safe to ship?"

**Sources:** Husain *Field Guide* and *AI Evals FAQ* (1, 11); Inspect docs (2, 11); Huyen ch 4 (9, 10, linked to 10/04); Lance Martin *3 Patterns* and Anthropic *Harness design for long-running apps* (13).

#### 13_Production_Monitoring_and_Improvement

**Scope.** Watch the shipped agent on real traffic without fooling yourself. Tie every metric to its sampling design and denominator, and count missing telemetry. Diagnose agent incidents, turn them into regression cases, and close the loop with one proven improvement.

**Planned cards (14)**
1. Offline versus online evals
2. Sampling designs and denominators
3. A failure-biased sample is not a quality estimate
4. Online evaluators on samples
5. Agent health metrics
6. Missing telemetry as a metric
7. Alerting on eval scores
8. User feedback for agents
9. Drift in inputs and in tools
10. Prompt and harness versions and rollouts
11. Shadow runs with no live writes
12. Diagnosing an agent incident
13. From incidents to regression cases
14. The improvement loop and its decision record

**Drills (8)**
- R: Compute a quality estimate from a stratified sample with the right denominator.
- R: Add a missing-telemetry metric, and show the alert it should fire.
- R: Shadow-run a new harness version on fixture traffic, and assert that it makes zero writes.
- R: Fix the capstone's top failure, prove it on paired held-out cases, and write the decision record.
- D: A dashboard shows quality rising while failures rise. Find the sampling bug.
- D: Diagnose a simulated incident of wrong returns for two hours.
- Design: Write a monitoring runbook for the capstone.
- Interview: "Tell me about an agent you built and how you made it better."

**Sources:** Huyen ch 10 (5, 8, 9, linked to 10/10); Phoenix and Langfuse evaluation docs (4); Husain *Field Guide* (12-14); `15_Building_Microservices` deployment and testing topics (10, 11).

## 4. Source crosswalks

**12-Factor Agents** (factor names checked against the README headings, 2026-12-03; numbering to be re-checked at authoring):

| Factor | Card(s) |
| --- | --- |
| 1 Natural language to tool calls | 2.1 |
| 2 Own your prompts | 7.4 |
| 3 Own your context window | 7.4, 7.5 |
| 4 Tools are just structured outputs | 2.13 |
| 5 Unify execution state and business state | 4.2, 4.4 |
| 6 Launch/pause/resume with simple APIs | 4.8 |
| 7 Contact humans with tool calls | 5.4 |
| 8 Own your control flow | 1.5 |
| 9 Compact errors into the context window | 6.8 |
| 10 Small, focused agents | 1.4 |
| 11 Trigger from anywhere | 4.8 (entry points) |
| 12 Make your agent a stateless reducer | 2.9 |
| Appendix: pre-fetch context | 7.6 |

**Lance Martin, *Agent Harness Design: 3 Patterns*:**

| Pattern | Engineering trade-off | Card(s) |
| --- | --- | --- |
| Lean on the model: use what it already knows | General tools (bash, code, files) versus custom tools: more reach, a bigger blast radius | 1.10, 2.12 |
| Strip the harness down: ask what you can stop doing | Scaffolding that helped one model can hurt the next; prove it with ablations | 1.11, 11.13, 12.13 |
| Set boundaries carefully | Structure where it buys UX, cost or safety; freedom elsewhere | 1.12, 5.11 |

## 5. Order and why

1. **Contract, loop, trace (1-3).** Define success first, build the loop against it, and capture traces from day one. Every later topic produces traces and checks.
2. **State before approvals and recovery (4-6).** Resume and rewind need checkpoints. Approvals bind to state versions. The first write tool appears in topic 5, after the policy exists.
3. **Context after durable facts (7).** You can only compact safely once you know which facts live in the store and which are just prompt text.
4. **Error analysis, then outcomes, then judges (8-10).** Error analysis decides what to measure. Cheap deterministic scorers come before the expensive judge, which is only needed for what code cannot check.
5. **Long-running after a measured baseline (11).** Every long-running part is compared with the single-session baseline.
6. **Gates, then monitoring (12-13).** Release decisions need experiment records. Monitoring closes the loop with one proven fix.

Learners who mainly want evals can take 1-3, then 8-10, then 12.

## 6. Capstone

**Mandatory track: a returns-desk agent.** It is a local simulator of order lookup and return requests, built with Python, SQLite, pytest, JSONL event logs, a scripted model adapter, OpenTelemetry Python with local Phoenix, and Inspect. All orders and actions are simulated, with no real customer data, payments or production endpoints. It runs on a laptop with no API key. *Live* drills add one provider under a fixed spending cap.

**Optional track: a repo-maintenance agent** (stays optional, decided 5 Dec 2026). It reads a small Git repo, runs tests in a container with no network, and proposes a fix on a branch. It is used for the sandbox drill in topic 5 and the initializer and feature-list drill in topic 11, where the long-running sources apply most directly.

| After topic | Milestone and evidence |
| --- | --- |
| 1 | Fixture reset; task contract; pytest proves a correct outcome passes and a wrong one fails. |
| 2 | Read-only loop on the scripted adapter; bounded termination; correct tool-result pairing; event record stored. |
| 3 | Correlated spans in Phoenix and JSONL; a test proves no sensitive fixture field is exported. |
| 4 | Stop and resume a fixed run; event sequence matches the baseline; replay makes zero model calls. |
| 5 | Return request with an approval: tests for deny, expiry and changed state. |
| 6 | Crash around the commit; no duplicate records; every run reaches a terminal status. |
| 7 | Bounded context; compaction loss test passes on policy facts and pending approvals. |
| 8 | Coded 30-trace pack plus own traces; prioritised taxonomy; versioned cases. |
| 9 | 40 cases split by family; outcome scorers with negative controls; Inspect run. |
| 10 | Validated judge for reply clarity, with a confusion matrix and corrected pass rate with an interval. |
| 11 | Multi-session case with a progress artifact, compared with the baseline. |
| 12 | Regression gate in CI; a degraded variant fails it. |
| 13 | Top failure fixed and proven on paired cases; a simulated alert with its denominator; decision record. |

**Where the code and fixtures live.** Not under `content/`. Starter code and fixtures will live in a separate, **planned** companion repo, suggested name `amendez13/agent-harness-capstone`. It does not exist yet. Planned contents: the order database seed, 10 baseline cases, 40 eval cases with families, a 30-trace pack with worked labels, 60 judge-labelled examples, recorded adapter responses and fault-injection seeds, all labelled synthetic.

Until that repo exists, each drill says what to build and describes the data it needs inline (small tables, a few JSON lines), or says "from the planned companion repo". No drill claims a fixture file exists when it does not.

## 7. Drill format

Each drill has a task, a starting snapshot, setup and imports, a question, a worked solution, expected output and cleanup.

**Spending cap for live drills.** Each of the four *live* drills (2: tool usability, 7: tool-result clearing, 10: live judge, 12: live model comparison) states a spending cap of **US$2 per drill run** and a request limit. With no API key set, the reader uses the recorded fallback responses described in the drill. No live drill is required to finish the course. A topic's 8 drills are 4 runnable, 2 diagnosis, 1 design and 1 interview. A capstone milestone can be larger than a drill, but each drill must stand alone.

## 8. Totals

**13 topics, 189 cards, 104 drills.**

| # | Topic dir | One-line summary | Cards | Drills |
| ---: | --- | --- | ---: | ---: |
| 1 | `01_Harness_Architecture_and_Task_Contracts` | Workflow or agent, a testable task contract, baseline checks | 13 | 8 |
| 2 | `02_Agent_Loop_and_Tool_Contracts` | A hand-written loop, adapter contract tests, tools as an interface | 19 | 8 |
| 3 | `03_Instrumentation_and_Trace_Design` | Correlated, sanitised, tested spans in local Phoenix | 14 | 8 |
| 4 | `04_Durable_State_and_Execution` | Execution contract, replay versus resume, leases, cancellation | 15 | 8 |
| 5 | `05_Permissions_and_Approvals` | Argument-level policy, approval lifecycle, denied-action tests | 13 | 8 |
| 6 | `06_Failure_Recovery` | Ambiguous writes, verify-before-retry, invariants, fault injection | 14 | 8 |
| 7 | `07_Context_Engineering` | Provenance, compaction loss tests, cache and cost trade-offs | 14 | 8 |
| 8 | `08_Error_Analysis_and_Eval_Datasets` | Coding failures, reliable labels, trace-to-case, splits | 16 | 8 |
| 9 | `09_Outcome_and_Trajectory_Evaluation` | State scorers, negative controls, repeats, Inspect | 15 | 8 |
| 10 | `10_Judge_Design_and_Validation` | Narrow judges, TPR/TNR, corrected rate with uncertainty | 15 | 8 |
| 11 | `11_Long_Running_and_Multi_Session_Harnesses` | Session hand-offs, independent checks, ablations, optional delegation | 14 | 8 |
| 12 | `12_Experiments_and_Regression_Gates` | Reproducible records, paired comparison, predeclared gates | 13 | 8 |
| 13 | `13_Production_Monitoring_and_Improvement` | Sampling denominators, incidents, one proven improvement | 14 | 8 |
| | **Total** | | **189** | **104** |

## 9. Risks and open questions

**Fact-check at card-writing time** (pin versions and access dates in `research/course_outlines.md`):
- **SDKs.** Check Claude Agent SDK, OpenAI Agents SDK and LangGraph for stop reasons, structured output, tool-result pairing, streaming and cancellation, sessions, and permission hooks. Do not assume the same semantics across vendors. SDK sessions are not durable execution.
- **OTel GenAI conventions.** Status is **Development** (checked 5 Dec 2026). They now live in `open-telemetry/semantic-conventions-genai`; the old opentelemetry.io page says "Moved". Spans are split into inference (`chat`), invoke-agent and execute-tool pages. Attribute names can still change, so cards 3.5 and 3.8 cite the repo and give a check date. The baseline must work without Phoenix or Langfuse.
- **Phoenix and Langfuse.** Phoenix is under the Elastic License 2.0: source-available, free to self-host, not OSI open source. Never call it open source. Langfuse is mostly MIT with some separately licensed enterprise parts. Check local deployment steps and features at card time.
- **Source attributions.** Cohen's kappa comes from DeepLearning.AI *Evaluating and Improving Agentic Applications*, not from Husain's judge guide. DeepLearning.AI *Evaluating AI Agents* is taught with Arize but its page does not name Phoenix.
- **Inspect and MCP.** Check the current task, solver, scorer and sandbox APIs, and the current MCP transport and auth version.
- **Provider caching and pricing.** Use official, versioned rules, and label every price in a drill as an assumption.
- **Replay and writes.** "Journal replay" (this course's term) rebuilds state from recorded results without calling the model. LangGraph's "replay" re-runs nodes from a checkpoint and calls the model and tools again. A reducer does not make model calls deterministic. LangGraph keeps pending writes so finished nodes are not re-run when a sibling fails, but that is still not exactly-once for external side effects. An idempotency key or a checkpoint does not guarantee exactly-once effects, and a timed-out write is ambiguous.
- **pass@k and pass^k.** pass^k comes from tau-bench (arXiv 2406.12045), which also scores by database state. State the independence assumption when deriving one from per-run probability. Report measured repeats when runs are correlated.
- **Judge correction.** If a positive means "pass", the estimate is (observed positive rate + TNR − 1) / (TPR + TNR − 1). It assumes stable error rates and a denominator well away from zero. Show its uncertainty, do not silently clip it, and cite Rogan and Gladen (1978). Estimates can fall outside 0 to 1.
- **Small samples.** 30 labels and 10 cases × 5 runs are learning exercises, not power guarantees. Any "enough repeats" claim needs a stated threshold and rationale.
- **Source claims.** Verify what *Who Validates the Validators?* and Husain's guidance actually say. Teach the long-running articles as patterns tied to their experimental setup, not as universal gains.
- **Monitoring.** Shadow runs must not write. Tail sampling cannot keep failures that were dropped upstream. Telemetry is not an audit log.

**Decisions (5 Dec 2026):**
1. Site title *Agent Harnesses, Evals and Observability* through `TECHNOLOGY_TITLE_OVERRIDES`; the directory name stays.
2. Capstone code and fixtures live in a planned companion repo (`amendez13/agent-harness-capstone`, not created yet), never under `content/`.
3. The four live drills stay, each with a spending cap and recorded fallbacks.
4. The repo-maintenance track stays optional.
5. Topic folders are written in order, with tests, before content goes to `main`.

## 10. Rules for writing the cards later

- Own words only. Sources give headings and ideas; never copy or closely paraphrase them.
- No invented companies, products or characters. Use real systems and mechanisms. The capstone is labelled as a simulator.
- Numbers in examples are labelled as assumptions unless they come from a cited, checked source.
- Code snippets are small. Any snippet that was not run is labelled as not run.
- Card style follows `10_AI_Engineering`, with one diagram per card. Link existing 10/ and 04/ cards instead of re-explaining them.
- Plain English, short sentences.

## Appendix: where Codex's 15 gap cards landed

Execution contract 4.1 · Replay versus re-execution 4.6, 4.7 · Ambiguous write 6.4, 6.6 · Concurrent resumes and worker ownership 4.9, 4.10 · Cancellation and backpressure 4.11, 4.12 · Approval lifecycle 5.5-5.7 · Context provenance and loss tests 7.5, 7.8 · Model/adapter contract tests 2.2, 2.6 · Trace-to-case contract 8.9 · Eval case validity and negative controls 9.3, 9.4 · Annotation reliability 8.6, 8.7 · Judge uncertainty 10.11, 10.12 · Paired comparison and regression decisions 12.4-12.8 · Experiment reproducibility 12.2, 12.3 · Monitoring coverage versus observed quality 13.2, 13.3, 13.6
