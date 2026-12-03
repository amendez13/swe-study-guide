# Agent Harness and Evals: course outline

Status: **outline only**. No cards, drills, notes or diagrams exist yet. This file is the plan for review before any card is written.

## 1. Course name, purpose, audience

**Directory:** `content/16_Agent_Harness_and_Evals/` (proposed site title: *Agent Harnesses, Evals and Observability*. The directory name can stay as is; `serve.py` has a `TECHNOLOGY_TITLE_OVERRIDES` map if we want the longer title.)

**Purpose.** A model on its own only predicts text. A useful agent is the model plus the code around it: the loop that runs it, the tools it can call, the state it keeps, the limits it runs under, and the way it recovers when a step fails. That code is the harness. This course teaches you to build a harness on purpose, and then to prove it works. The second half is evals and observability: how to measure whether an agent does its job, how to find out why it fails, and how to turn traces and failures into a steady improvement loop. The two halves are taught together, because a harness you cannot measure is a harness you cannot improve.

**Audience.** A backend engineer who has finished `10_AI_Engineering` and `04_LangChain_and_LangGraph`. They know what tool calling, ReAct, RAG, an LLM judge, a checkpointer and a LangSmith trace are. They have not yet built an agent loop from scratch, designed tools for a model, run error analysis on real traces, or calibrated a judge against human labels. They want to answer "how would you build and evaluate this agent?" in a senior AI-engineering interview, and to do it at work.

## 2. Coverage map: what already exists, and how this course goes deeper

The rule: this course never re-teaches a definition that already has a card. It links to the existing card and starts one level deeper.

| Area | Already covered (course / topic / cards) | What this course adds |
| --- | --- | --- |
| What an agent is | 10/06 *What an agent is*, *Knowledge / Capability / Write tools*; 04/10 *Agent vs chain* | The harness as the product. Workflow patterns versus agents. When not to build an agent. Lean harnesses that lean on the model and get smaller as models improve. |
| The agent loop | 04/09 ReAct loop, *Loop termination*; 04/10 *Bounding the loop*, *When to write your own agent loop* | Write the loop by hand with no framework: messages, stop reasons, parallel tool calls, budgets. The loop as a stateless reducer over an event log. Compare three SDKs on the same loop. |
| Tools | 04/08 `@tool`, binding, `ToolNode`, *Tool errors and recovery*, *Tool safety*; 10/06 *Tool selection*, *Tool failures* | Tool design as interface design: names, descriptions, granularity, output size, errors written for a model. MCP. Bash and code execution as general tools. Tool search when there are many tools. |
| Context | 10/05 prompt engineering; 10/10 *Enhance context*; 04/06 memory | Context engineering as its own discipline: context rot, system-prompt altitude, just-in-time loading, compaction, note files, tool-result clearing, cache-friendly layout. |
| State and persistence | 04/12 state and reducers; 04/14 checkpointers, threads, time travel; 10/06 *What an agent remembers*, *Managing agent memory* | Framework-neutral state design: one event log for execution and business state, launch/pause/resume APIs, durable execution (Temporal-style), memory writes and memory poisoning. |
| Failure and recovery | 10/06 *Planning / Tool / Efficiency failures*, *Compounding error*; 10/10 *One retry and one fallback* | A full failure taxonomy for agents and a recovery design per class: retries with idempotency keys, compact errors back into context, loop and stall detection, compensation for write tools, escalation. |
| Human in the loop and safety | 04/16 interrupts and approvals; 04/21 prompt injection, sandboxing, defense in depth; 10/10 guardrails | Permission policy design (allow, ask, deny per tool and argument), humans contacted through tool calls, guardrails as tripwires that run beside the agent, sandbox boundaries for code-running agents. |
| Long-running and multi-agent | 04/17 self-improving patterns; 04/18 supervisor, swarm, subgraphs | Multi-session harnesses: initializer plus worker sessions, feature lists, progress files, clean hand-offs. Planner, generator and evaluator split. Subagents for context isolation. Load-bearing tests: remove one part at a time. |
| Eval foundations | 10/03 entropy, perplexity, exact match, similarity, AI judge basics and biases, pairwise ranking; 10/04 criteria, benchmarks, *An evaluation guideline*, *Annotating evaluation data*, *Evaluating the evaluation* | Eval-driven development for a product, not a model: look at data first, error analysis with open and axial coding, binary pass/fail criteria, criteria drift, a failure taxonomy that drives priorities. |
| Eval datasets | 10/04 *Annotating evaluation data*; 10/08 dataset engineering | Building agent eval sets: dimension-based synthetic inputs, sampling real traces, golden trajectories, dev/test split, eval overfitting, dataset versioning. |
| LLM as a judge | 10/03 *Why / How / Limits / Biases of an AI judge*, *Which models can judge* | Judges as classifiers you must validate: hand labels, true positive and true negative rates, correcting a measured pass rate for judge error, critique shadowing, judge drift, cost. |
| Agent evaluation | 10/06 *Agent evaluation*; 04/19 datasets, evaluators, experiments | Final-answer, trajectory and single-step evals. Environment state checks. pass@k versus pass^k. Non-determinism and repeat runs. Inspect tasks, solvers and scorers. |
| Tracing | 04/19 LangSmith tracing, tagging, *Tracing without LangChain*; 10/10 *Logs and traces*, *Monitoring and observability* | Vendor-neutral tracing: OpenTelemetry GenAI conventions, OpenInference, span design for agent steps, Phoenix and Langfuse self-hosted, sessions, sampling, redaction, cost attribution. |
| Production monitoring | 10/10 *Quality, latency, cost, and reliability*, *Drift detection*, feedback cards, *Online experiments* | Online evals on sampled traces, alerting on eval scores, regression suites in CI, prompt and harness version rollouts. |
| Improvement loop | 10/10 feedback and degenerate loops; 04/17 reflection | The full flywheel: trace, analyze, fix the harness, prove the fix with evals, ship, watch. Prioritising by failure frequency and cost. Harness ablations. |

## 3. Topics

Sixteen topics in four parts. Card style matches `10_AI_Engineering`: each card gives a plain definition, why and how it works in real systems, trade-offs, an interview angle, real-world examples, and a one-sentence recap. Each topic also gets `drills.md`, `notes.md` and one diagram per card, as in the latest courses.

Proposed `topic_groups.json`:

```json
{
  "Part 1 · The harness": [1, 2, 3, 4],
  "Part 2 · State, recovery and control": [5, 6, 7, 8, 9],
  "Part 3 · Evals": [10, 11, 12, 13],
  "Part 4 · Observability and improvement": [14, 15, 16]
}
```

---

### Part 1 · The harness

#### 01_Agents_Workflows_and_the_Harness

**Scope.** What a harness is, and why it, not the model, is what you engineer. When a fixed workflow beats an agent, and the small set of workflow patterns that cover most products. How to keep a harness lean so it gets out of the model's way as models improve.

**Planned cards (14)**
1. The harness: everything around the model
2. The augmented LLM: model plus retrieval, tools and memory
3. Workflows versus agents
4. Prompt chaining
5. Routing
6. Parallelization: sectioning and voting
7. Orchestrator and workers
8. Evaluator and optimizer
9. When not to build an agent
10. Own your control flow
11. Small, focused agents
12. Lean on the model: general tools over custom scaffolding
13. Strip the harness down: scaffolding has a shelf life
14. Recap: choosing a shape for a new feature

**Drill ideas (7)**
- Classify six real product features (code review bot, support triage, SQL assistant, etc.) as workflow or agent, and defend each choice in two sentences.
- Rewrite a single-agent design as a prompt chain with a gate between steps; list what you gain and lose.
- Build a router with two branches and measure how often it routes wrong on 20 inputs.
- Sketch an orchestrator-worker harness for a multi-file code change; mark which parts are code and which are model calls.
- Given a harness with five scaffolding pieces, decide which ones a stronger model makes unnecessary and how you would test that.
- Interview: "Why not just use a framework?" Answer for and against in 90 seconds.
- Spot the anti-pattern: an agent used where a three-step workflow is enough.

**Sources:** Anthropic *Building effective agents* (cards 2-9); OpenAI *A practical guide to building agents* (cards 3, 9, 11); 12-Factor Agents factors 8 and 10 (cards 10, 11); Lance Martin *Agent Harness Design: 3 Patterns* (cards 12, 13); Huyen ch 6 (card 1, link back to 10/06).

#### 02_The_Agent_Loop

**Scope.** Build the agent loop by hand, then see how frameworks wrap it. Cover the message protocol, stop reasons, parallel tool calls, turn and token budgets, streaming, and the idea of the loop as a pure function over an event log. Compare the same loop in the Claude Agent SDK, OpenAI Agents SDK and LangGraph.

**Planned cards (15)**
1. The loop in twenty lines
2. Messages, roles and content blocks
3. Stop reasons and what each one means for the loop
4. Tool use and tool result pairing
5. Parallel tool calls
6. Natural language to tool calls
7. Tools are structured outputs
8. Turn limits, token budgets and wall-clock limits
9. Streaming events from the loop
10. The agent as a stateless reducer
11. Launch, pause and resume with simple APIs
12. Trigger from anywhere: chat, webhook, cron, queue
13. Claude Agent SDK: the loop it runs for you
14. OpenAI Agents SDK: agents, runner, handoffs, guardrails
15. Recap: when to own the loop and when to rent it

**Drill ideas (7)**
- Build a minimal agent loop with two tools against a real model API, no framework. Stop on the right stop reason.
- Add a turn budget and a token budget; show the transcript when each one trips.
- Make the loop handle two parallel tool calls in one assistant turn, and return results in the right order.
- Rewrite the loop as `next_step(events) -> action` and replay a saved event log through it.
- Port the same loop to one SDK; list three behaviours the SDK adds that you did not write.
- Debug: a loop that never ends because a tool result was dropped. Find the bug from the transcript.
- Interview: "Walk me through what happens between the user's message and the final answer."

**Sources:** Claude Agent SDK docs, OpenAI Agents SDK docs, LangGraph docs (cards 13-15); 12-Factor Agents factors 1, 4, 6, 11, 12 (cards 6, 7, 10-12); Anthropic *Building effective agents* (card 1); existing 04/09 and 04/10 cards as the prerequisite link.

#### 03_Tool_Design

**Scope.** Tools are the interface between the model and the world, so design them like an API for a new kind of user. Cover naming, descriptions, argument schemas, granularity, output shape and size, and error messages written for a model. Then MCP, general tools such as bash and code execution, and what to do when there are too many tools.

**Planned cards (16)**
1. The agent-computer interface
2. Naming and namespacing tools
3. Descriptions that teach the model when to call a tool
4. Argument schemas and mistake-proofing
5. Granularity: one workflow per tool, not one endpoint per tool
6. Read tools, write tools and side effects
7. Tool output: size, truncation and pagination
8. Errors written for a model
9. Idempotent tools
10. Bash and the file system as general tools
11. Code execution as a tool
12. Model Context Protocol: servers, tools, resources, prompts
13. Too many tools: tool search and deferred loading
14. Testing tools in isolation
15. Tool design trade-offs: flexibility versus safety
16. Recap: a tool review checklist

**Drill ideas (7)**
- Redesign a set of five thin CRUD tools into two task-shaped tools; justify each change.
- Rewrite three vague tool descriptions and measure tool-choice accuracy before and after on 20 prompts.
- A tool returns 40,000 tokens of JSON. Design truncation and pagination so the agent still finds the answer.
- Write the error text a model should see for a 404, a timeout and a validation error.
- Expose one tool through a small MCP server and call it from an agent.
- Decide when to give an agent bash instead of ten custom tools, and what boundary you must add.
- Interview: "How do you know a tool is badly designed?" Name three signals in traces.

**Sources:** Anthropic *Building effective agents* appendix on tool design (cards 1-5); Lance Martin *3 Patterns* (cards 10, 11, 15); Anthropic *Effective context engineering* (cards 7, 13); MCP specification (card 12); Claude and OpenAI SDK docs (cards 11, 13); 12-Factor Agents factor 4 (card 6).

#### 04_Context_Engineering

**Scope.** The context window is a small, shared budget, and quality drops as it fills. Learn to choose what goes in, in what order, and when to take things out. Cover system-prompt altitude, examples, just-in-time loading, compaction, structured notes, tool-result clearing, subagents as context firewalls, and prompt-cache-friendly layout.

**Planned cards (15)**
1. Context engineering versus prompt engineering
2. Context rot and the attention budget
3. The anatomy of a context window in an agent
4. System prompt altitude: not too vague, not too rigid
5. Few-shot examples for agents
6. Own your prompts
7. Own your context window: custom context formats
8. Up-front retrieval versus just-in-time loading
9. Pre-fetching what the agent will surely need
10. Compaction
11. Structured note-taking outside the window
12. Clearing old tool results
13. Subagents as context isolation
14. Layout for prompt caching
15. Recap: the smallest set of high-signal tokens

**Drill ideas (7)**
- Take a 60-turn agent transcript and write a compaction summary that keeps every fact the next step needs.
- Measure task success with full history, with compaction, and with tool-result clearing on the same 15 tasks.
- Reorder a prompt so the stable prefix is cacheable; estimate cost saved per 1,000 runs.
- Rewrite a system prompt that is a wall of if-then rules into guidance at the right altitude.
- Design a notes file schema for a multi-hour research agent.
- Decide what to pre-fetch versus fetch on demand for a support agent.
- Interview: "Your agent gets worse after 30 turns. What do you check?"

**Sources:** Anthropic *Effective context engineering for AI agents* (cards 1-4, 8, 10-13, 15); 12-Factor Agents factors 2, 3, 13 (cards 6, 7, 9); Claude docs on prompt caching and context editing (cards 12, 14); Huyen ch 6 memory section (link to 10/06 memory cards).

---

### Part 2 · State, recovery and control

#### 05_State_Memory_and_Persistence

**Scope.** Design agent state without leaning on one framework. Separate what the agent is doing now from what it should remember later. Make runs durable so they survive crashes and restarts. Cover long-term memory writes, retrieval and the risk of poisoned memory.

**Planned cards (14)**
1. Execution state versus business state
2. Unify them in one event log
3. Thread state, session state and long-term memory
4. Checkpoints and resume points
5. Serialising state: what must be stored and what can be rebuilt
6. Durable execution: workflows that survive crashes
7. Files and git as agent memory
8. Semantic, episodic and procedural memory
9. Writing memories: when and by whom
10. Reading memories: retrieval and relevance
11. Memory poisoning and stale memories
12. Privacy, retention and deletion of memory
13. Framework mapping: LangGraph checkpointers, SDK sessions
14. Recap: a state design review

**Drill ideas (6)**
- Model one support agent run as an event log; rebuild the current state from it.
- Kill the agent process mid-run and resume from the last checkpoint without repeating a write.
- Design the memory schema for a coding assistant that learns a user's project conventions.
- Show how a single bad memory write changes later answers, then add a guard.
- Pick what to store in a checkpoint for a 3-hour run and estimate its size.
- Interview: "How would you make an agent run resumable after a deploy?"

**Sources:** 12-Factor Agents factors 5, 6, 12 (cards 1, 2, 4); LangGraph persistence docs (cards 4, 13); OpenAI Agents SDK sessions docs (card 13); Anthropic *Effective harnesses for long-running agents* (card 7); Huyen ch 6 memory (cards 8-10); Temporal docs (card 6).

#### 06_Error_Handling_and_Recovery

**Scope.** Agents fail in more ways than normal services, and errors compound over many steps. Build a failure taxonomy and a recovery design for each class. Cover retries, idempotency, errors fed back to the model, loop and stall detection, fallbacks, compensation for write tools, and when to give up and escalate.

**Planned cards (16)**
1. A failure taxonomy for agents
2. Transient infrastructure errors: retry with backoff and jitter
3. Rate limits and overload responses
4. Model output errors: malformed calls and schema failures
5. Compact errors into the context window
6. Error budgets: how many retries before you stop
7. Idempotency keys for write tools
8. Loop detection and doom loops
9. Stalls and no-progress detection
10. Fallback models and degraded modes
11. Compensation and undo for side effects
12. Checkpoint, rewind and retry from a known good state
13. Escalate to a human
14. Timeouts at every level
15. Chaos testing an agent
16. Recap: a recovery matrix

**Drill ideas (7)**
- Inject a timeout, a 429 and a malformed tool call into a working loop; make each one recover.
- Write the compact error message the model sees after three failed attempts, and the rule that stops a fourth.
- Detect an agent calling the same tool with the same arguments five times; choose the response.
- Design compensation for an agent that booked two of three items before failing.
- Fill a recovery matrix: failure class by response (retry, rewrite, fallback, rewind, escalate).
- Run a small chaos suite of 20 runs with random tool failures; report success rate and cost.
- Interview: "A write tool timed out. Did it run? What does your agent do next?"

**Sources:** 12-Factor Agents factor 9 (card 5); Huyen ch 6 failure modes (cards 1, 4, 8; link to 10/06); Anthropic and OpenAI API docs on errors and rate limits (cards 2, 3); Anthropic *Effective harnesses for long-running agents* failure table (cards 9, 12); `15_Building_Microservices` resiliency topic as a prerequisite link (cards 2, 7, 11, 14).

#### 07_Permissions_Guardrails_and_Human_in_the_Loop

**Scope.** Decide what an agent may do alone, what needs a person, and what it may never do. Cover permission policies, approval as a tool call, guardrails that run beside the agent, sandboxes for code-running agents, and harness-level defences against prompt injection.

**Planned cards (15)**
1. Autonomy levels: suggest, ask, act
2. Permission policies: allow, ask, deny
3. Policies on arguments, not only on tool names
4. Contact humans with tool calls
5. Approval UX: what the reviewer must see
6. Async approvals and long waits
7. Input guardrails as tripwires
8. Output guardrails before side effects
9. Sandboxes: file system, network and process limits
10. Secrets and credentials out of the context window
11. Prompt injection through tool results
12. Least privilege for agent identities
13. Audit logs for agent actions
14. Cost and blast-radius limits
15. Recap: a permission design review

**Drill ideas (6)**
- Write a permission policy for a coding agent: which commands auto-run, which ask, which are denied.
- Turn "ask the manager" into a tool call and resume the run when the answer arrives a day later.
- Plant an instruction in a fetched web page; show which harness layer stops it.
- Design the approval card a human sees before a refund over a limit.
- Put a code-running agent in a sandbox with no network; list what still works.
- Interview: "How do you stop an agent from deleting production data?"

**Sources:** 12-Factor Agents factor 7 (card 4); OpenAI Agents SDK guardrails docs (cards 7, 8); Claude Agent SDK permissions docs (cards 2, 3); OpenAI *A practical guide to building agents* guardrails and human intervention (cards 1, 7, 13); Lance Martin *3 Patterns* boundaries pattern (cards 9, 14); prerequisite links to 04/16 and 04/21.

#### 08_Long_Running_Agents

**Scope.** Some tasks take hours and many context windows. Learn harness patterns that let work carry across sessions: an initializer session, a feature list, progress notes, one increment per session, and end-to-end checks. Then the planner, generator and evaluator split, and how to find which parts of a harness are load-bearing.

**Planned cards (14)**
1. The long-running agent problem
2. Compaction alone is not enough
3. The initializer session
4. A feature list as the source of truth
5. One increment per session
6. Progress files and commit history as hand-off
7. Getting up to speed at the start of a session
8. End-to-end verification, not self-report
9. Self-grading bias and a separate evaluator
10. Planner, generator and evaluator
11. Making subjective quality gradable
12. Context resets versus compaction
13. Load-bearing tests: remove one part and re-run
14. Recap: a long-running harness template

**Drill ideas (6)**
- Write the feature list and progress file format for a 10-feature web app build.
- Run the same task with and without a progress file across three sessions; compare where each one resumes.
- Turn "the UI should look good" into four criteria an evaluator agent can grade.
- Design the hand-off a planner gives a generator, and the check the evaluator runs.
- Remove one harness part at a time and decide from results which ones matter.
- Interview: "How would you let an agent work on one task for a whole day?"

**Sources:** Anthropic *Effective harnesses for long-running agents* (cards 1-8); Anthropic *Harness design for long-running apps* (cards 9-13); Anthropic *Effective context engineering* long-horizon section (cards 2, 12).

#### 09_Multi_Agent_Harnesses

**Scope.** Go past the supervisor and swarm patterns already covered. Focus on when more agents help (parallel, isolated context) and when they hurt (lost context, cost, conflicting actions). Cover handoffs, agents as tools, shared state and evaluation of multi-agent systems.

**Planned cards (13)**
1. Why split: context isolation, parallelism, specialisation
2. Why not split: cost, lost context, conflicting writes
3. Orchestrator and subagents
4. Agents as tools
5. Handoffs between agents
6. What a subagent should return
7. Shared state and write ownership
8. Parallel search and research agents
9. Cost and latency of multi-agent runs
10. Debugging across agents with one trace
11. Evaluating multi-agent systems
12. Single-agent first, then split
13. Recap: a multi-agent decision guide

**Drill ideas (6)**
- Split a research task into an orchestrator and three subagents; specify what each returns.
- Compare one agent and three subagents on the same 10 tasks for quality, tokens and time.
- Find the conflicting write in a two-agent trace and fix ownership.
- Model a handoff with the OpenAI Agents SDK and trace it end to end.
- Interview: "When would you not use multiple agents?"
- Write the instructions a subagent gets so its answer fits the orchestrator's next step.

**Sources:** Anthropic *Building effective agents* orchestrator-workers (card 3); OpenAI *A practical guide to building agents* multi-agent section (cards 4, 5); OpenAI Agents SDK handoffs docs (card 5); Claude Agent SDK subagents docs (cards 3, 6); Anthropic *Effective context engineering* subagent architectures (card 1); prerequisite link to 04/18.

---

### Part 3 · Evals

#### 10_Eval_Driven_Development

**Scope.** Treat evals as the core of the product loop, not a final check. Start by looking at real data, then find and name failure modes with error analysis. Turn the most common failures into binary checks. Learn why criteria change as you grade, and how to keep the process cheap and fast.

**Planned cards (16)**
1. Why AI products need evals
2. Three levels: assertions, human and model review, A/B tests
3. Look at your data first
4. Error analysis: reading traces with a purpose
5. Open coding: writing notes on failures
6. Axial coding: grouping notes into failure modes
7. A failure taxonomy that drives priorities
8. Binary pass or fail over 1-to-5 scores
9. Code-based checks: assertions and unit tests for LLM output
10. One domain expert owns the quality bar
11. Criteria drift: you learn the criteria by grading
12. How many examples to read
13. Simple data viewers beat generic dashboards
14. Evals in CI
15. When to stop adding evals
16. Recap: the eval-driven loop

**Drill ideas (7)**
- Read 30 real agent traces, write open-coding notes, and group them into at most six failure modes.
- Count each failure mode and pick the first one to fix; justify by frequency and impact.
- Turn two failure modes into code-based assertions and run them on all 30 traces.
- Convert a 1-to-5 rubric into binary checks; show where the two disagree.
- Build a one-page trace viewer with a pass/fail button and a notes box.
- Grade 20 outputs, then grade them again a week later; note how your criteria moved.
- Interview: "You have a new agent and no evals. What do you do on day one?"

**Sources:** Hamel Husain *Your AI Product Needs Evals* (cards 1, 2, 9, 14); Husain *A Field Guide to Rapidly Improving AI Products* (cards 3, 4, 10, 13); Husain *AI Evals FAQ* (cards 5-8, 12, 15); *Who Validates the Validators?* (card 11); Huyen ch 4 eval pipeline (link to 10/04).

#### 11_Building_Eval_Datasets

**Scope.** Good evals need good inputs. Learn to build eval sets for agents from real traces and from structured synthetic data. Cover coverage dimensions, golden answers and golden trajectories, dataset splits, versioning, and how evals get stale or overfit.

**Planned cards (14)**
1. What goes in an agent eval case: input, environment, expected outcome
2. Sampling real traces into eval cases
3. Dimensions of variation: persona, task, scenario
4. Synthetic inputs from dimension tuples
5. Seeding the environment: fixtures, sandboxes, fake services
6. Golden answers versus golden trajectories
7. Edge cases and adversarial cases
8. Coverage: what the set does not test
9. Dev set and held-out test set
10. Eval overfitting and Goodhart's law
11. Dataset versioning and lineage
12. Labelling workflow and tools
13. Keeping the set fresh from production failures
14. Recap: an eval set checklist

**Drill ideas (6)**
- Pick three dimensions for a travel-booking agent and generate 30 input tuples; drop the unrealistic ones by hand.
- Turn five production failure traces into eval cases with seeded environment state.
- Write a golden trajectory and decide which steps must match and which can vary.
- Split 100 cases into dev and test; explain how you avoid leakage.
- Show an agent that passes the dev set and fails the test set; find the overfit prompt change.
- Interview: "How big should the eval set be, and how do you know?"

**Sources:** Husain *AI Evals FAQ* and *Field Guide* synthetic data sections (cards 3, 4, 12); Huyen ch 4 and ch 8 (cards 9-11, link to 10/04 and 10/08); Inspect docs on datasets and sandboxes (card 5); DeepLearning.AI *Evaluating AI Agents* (cards 1, 6).

#### 12_LLM_as_a_Judge_in_Practice

**Scope.** An LLM judge is a classifier, so it needs a labelled test set like any classifier. Build a judge for one narrow failure mode, align it with a domain expert, measure its true positive and true negative rates, and correct the reported pass rate for judge error. Cover drift, cost and when not to use a judge.

**Planned cards (16)**
1. A judge per failure mode, not one judge for "quality"
2. Writing the judge prompt: criteria, examples, output format
3. Critique shadowing: learning the expert's reasons
4. Binary verdicts with a written critique
5. Hand labels: how many and from whom
6. Train, dev and test splits for the judge
7. True positive rate and true negative rate
8. Iterating the judge prompt against disagreements
9. Correcting an observed pass rate for judge error
10. Confidence intervals on a judged pass rate
11. Judge drift when the model or prompt changes
12. Pairwise judges and position bias in agent comparisons
13. Judging trajectories, not only final answers
14. Judge cost and sampling
15. When a code check beats a judge
16. Recap: a judge validation report

**Drill ideas (8)**
- Calibrate an LLM judge against 30 hand labels: report TPR, TNR and a confusion matrix.
- Rewrite the judge prompt to fix its three worst disagreements, then re-test on a held-out split.
- Given TPR 0.9, TNR 0.8 and an observed pass rate of 0.7, estimate the true pass rate.
- Swap the order of two answers in a pairwise judge and measure how often the verdict flips.
- Write a judge for "the agent asked for approval before a refund" over a full trajectory.
- Replace a judge with a code check where possible and compare cost and accuracy.
- Interview: "How do you know your LLM judge is right?"
- Re-run the judge on a new model version and decide if you must re-calibrate.

**Sources:** Husain *Using LLM-as-a-Judge* (cards 1-4, 8); Husain *AI Evals FAQ* (cards 5-7, 15); *Who Validates the Validators?* (cards 3, 8, 11); Huyen ch 3 judge sections (cards 12, 14, link to 10/03); Phoenix and Langfuse evaluator docs (card 14).

#### 13_Evaluating_Agents

**Scope.** Agents need evals at three levels: did the task succeed, was the path reasonable, and was each step right. Cover final-state checks in a real environment, trajectory evals, tool-call and router evals, convergence, repeat runs for non-determinism, and running an agent eval suite with Inspect.

**Planned cards (16)**
1. Three levels: outcome, trajectory, step
2. Outcome evals: check the environment, not the transcript
3. Trajectory evals: exact, in-order, any-order, judged
4. Tool-call evals: right tool, right arguments
5. Router and skill-selection evals
6. Convergence: steps taken versus the shortest path
7. Cost, tokens and latency per task as eval metrics
8. Non-determinism: repeat runs per case
9. pass@k versus pass^k
10. Task environments and sandboxes for evals
11. Evaluating with simulated users
12. Inspect: tasks, solvers and scorers
13. Inspect: agents, tools and sandboxes
14. Comparing two harness versions fairly
15. Agent benchmarks: what they measure and what they miss
16. Recap: an agent eval plan

**Drill ideas (7)**
- Write a trace-based eval that checks the agent called `lookup_order` before `issue_refund`.
- Build an outcome eval that inspects a database after the agent runs, not the agent's reply.
- Run 10 cases 5 times each; report pass@1, pass@5 and pass^5, and explain the gap.
- Measure convergence: average steps versus the shortest known path, per case.
- Write a small Inspect task with a dataset, a solver that runs your agent, and a scorer.
- Compare two prompt versions on cost and pass rate with enough repeats to trust the result.
- Interview: "Your agent's answer was right but it took 40 steps. Is that a pass?"

**Sources:** DeepLearning.AI *Evaluating AI Agents* (cards 1, 3-6); DeepLearning.AI *Evaluating and Improving Agentic Applications* (cards 4, 5, 14); Inspect docs (cards 10, 12, 13); Huyen ch 6 agent evaluation (cards 7, 15, link to 10/06); Anthropic *Effective harnesses for long-running agents* testing (card 2); OpenAI Agents SDK and Claude docs on evals where present (card 9 definitions to be fact-checked).

---

### Part 4 · Observability and improvement

#### 14_Tracing_Agents

**Scope.** Every eval and every fix starts with a trace. Learn to design spans for agent runs, model calls and tool calls, using the OpenTelemetry GenAI conventions and OpenInference. Run Phoenix or Langfuse yourself, group traces into sessions, and handle sampling, redaction and cost attribution.

**Planned cards (15)**
1. What an agent trace must answer
2. Spans for runs, steps, model calls and tool calls
3. OpenTelemetry basics for LLM apps
4. OpenTelemetry GenAI semantic conventions
5. OpenInference conventions
6. Auto-instrumentation versus manual spans
7. Sessions and users: grouping traces
8. Token usage and cost on spans
9. Arize Phoenix: traces, datasets, experiments
10. Langfuse: traces, scores, prompt management
11. Sampling: what to keep at high volume
12. Redaction and PII in prompts and tool results
13. From trace to dataset in one click
14. Linking traces to evals and feedback
15. Recap: a tracing design for a new agent

**Drill ideas (7)**
- Add manual OpenTelemetry spans to your hand-written agent loop, with GenAI attributes on model calls.
- Send the same traces to Phoenix and to Langfuse running locally; compare what each shows.
- Find the slowest step and the most expensive step in a 30-step trace.
- Write a redaction processor that masks emails and card numbers before export.
- Pick a sampling rule for 1 million runs a day that still keeps every failure.
- Turn 10 failed traces into dataset rows with one script.
- Interview: "What do you log for an agent, and what do you never log?"

**Sources:** OpenTelemetry GenAI semantic conventions (cards 3, 4, 8); OpenInference spec (card 5); Arize Phoenix docs (cards 6, 9, 13); Langfuse docs (cards 7, 10, 14); DeepLearning.AI *Evaluating and Improving Agentic Applications* Phoenix labs (cards 2, 9); prerequisite links to 04/19 and 10/10 *Logs and traces*; `15_Building_Microservices` observability topic for OTel basics.

#### 15_Production_Monitoring_and_Online_Evals

**Scope.** Offline evals tell you a change is safe to ship. Online evals tell you the shipped agent still works on real traffic. Cover online evaluators on sampled traces, guardrail and tool-error metrics, alerts on eval scores, feedback signals, and safe rollouts of prompt and harness versions.

**Planned cards (14)**
1. Offline versus online evals
2. Online evaluators on sampled traces
3. The agent health dashboard: success, cost, latency, escalations
4. Tool error rates and retry rates
5. Guardrail trigger rates
6. Alerting on eval scores, not only on errors
7. User feedback signals for agents
8. Drift in inputs and in tool behaviour
9. Prompt and harness versioning
10. Canary and shadow runs for a new harness version
11. A/B tests for agents
12. Regression suites from incidents
13. Incident review for an agent failure
14. Recap: a monitoring runbook

**Drill ideas (6)**
- Design the five charts on an agent health dashboard and the alert threshold for each.
- Add an online judge on a 5% sample and estimate its daily cost.
- Shadow-run a new harness version on a day of traffic and compare pass rates.
- Write the incident review for an agent that issued wrong refunds for two hours.
- Turn that incident into three regression cases and add them to CI.
- Interview: "How do you know your agent got worse last Tuesday?"

**Sources:** Huyen ch 10 monitoring and feedback (cards 3, 7, 8, link to 10/10); Phoenix and Langfuse online evaluation docs (card 2); Husain *Field Guide* (cards 12, 13); Langfuse prompt management docs (card 9); `15_Building_Microservices` deployment and testing topics for canary and shadow traffic (cards 10, 11).

#### 16_The_Improvement_Loop

**Scope.** Tie the course together into one loop: trace, analyse, fix, prove, ship, watch. Learn to choose the fix (prompt, tool, context, harness, model), to prove it with evals, and to remove scaffolding when a better model makes it unnecessary. End with how to talk about this loop in an interview.

**Planned cards (13)**
1. The improvement flywheel
2. Prioritising failures by frequency, severity and cost
3. Choosing the fix: prompt, tool, context, harness or model
4. Fixing with tools and context before prompts
5. Proving a fix: before and after on the same eval set
6. Avoiding regressions on other failure modes
7. Harness ablations as models improve
8. When to change the model or fine-tune
9. Experiment tracking for prompts and harnesses
10. Cost and quality trade-off curves
11. Building an eval culture on a small team
12. Telling the story in an interview
13. Recap: one page for the whole course

**Drill ideas (6)**
- Given a failure count table, pick the next three fixes and say how you will prove each.
- Fix one failure mode with a tool change, prove it on the eval set, and check for regressions.
- Remove one scaffolding piece after a model upgrade and show the eval result that justifies it.
- Plot cost against pass rate for three model and harness combinations; choose one.
- Mock interview: "Tell me about an agent you built and how you made it better."
- Write the one-page improvement plan for the capstone agent.

**Sources:** Husain *A Field Guide to Rapidly Improving AI Products* (cards 1-3, 11); Lance Martin *3 Patterns* future of harness design (card 7); Anthropic *Harness design for long-running apps* iterating on the harness (card 7); Huyen ch 7 and ch 10 (card 8, link to 10/07 and 10/10); Phoenix and Langfuse experiment docs (card 9).

## 4. Order, prerequisites and capstone

**Why this order.**
- Part 1 first: you cannot evaluate a harness you have not built. The hand-written loop (topic 2) is the base that tools (3) and context (4) plug into.
- Part 2 builds on the loop: state (5) is needed before recovery (6), because rewind and resume need checkpoints. Permissions (7) need the loop and tools. Long-running (8) needs state, context and recovery. Multi-agent (9) comes last in Part 2 because it multiplies every earlier problem.
- Part 3 starts with the process (10) before datasets (11) and judges (12), because error analysis decides what the dataset and the judges are for. Agent evals (13) combine all three.
- Part 4 comes last but is used early: the capstone adds basic tracing in topic 2, then topic 14 makes it proper. Monitoring (15) and the loop (16) need evals and traces in place.
- Topics 10-12 can be studied in parallel with Part 2 by someone who mainly wants evals.

**Capstone: one agent, built step by step.** A small, real, local agent: a **repository maintenance agent** that reads a Git repository, answers questions about it, and opens a fix on a branch for a failing test. It uses real tools only (file read, ripgrep search, run tests, git), runs in a container sandbox, and needs no paid services beyond one model API.

| After topic | Capstone step |
| --- | --- |
| 1 | Write a one-page design: workflow or agent, which pattern, and why. |
| 2 | Hand-written loop with `read_file` and `search` tools, turn and token budgets, an event log, and basic span logging. |
| 3 | Add `run_tests` and `write_file`; review all tool names, descriptions and error texts; expose one tool over MCP. |
| 4 | Add compaction and tool-result clearing; put the stable prefix first for caching. |
| 5 | Make runs resumable from the event log after a crash. |
| 6 | Add retries, idempotent writes, loop detection and a recovery matrix. |
| 7 | Add a permission policy: reads auto-run, writes ask, `git push` denied; run in a sandbox. |
| 8 | Add a feature list and progress file so a fix can span sessions. |
| 9 | Optional: a search subagent; compare against the single agent. |
| 10 | Collect 30 traces, run error analysis, write the failure taxonomy. |
| 11 | Build a 40-case eval set from traces and synthetic tuples, with seeded repos. |
| 12 | Build and calibrate one judge against 30 hand labels. |
| 13 | Outcome evals (tests pass after the fix), trajectory evals, pass^k on repeat runs, run under Inspect. |
| 14 | Proper OTel GenAI spans exported to a local Phoenix or Langfuse. |
| 15 | A health dashboard, an online judge on a sample, and a regression suite in CI. |
| 16 | Fix the top failure mode, prove it, and write the one-page improvement story. |

## 5. Totals

| # | Topic | Cards | Drills |
| --- | --- | ---: | ---: |
| 1 | Agents, Workflows and the Harness | 14 | 7 |
| 2 | The Agent Loop | 15 | 7 |
| 3 | Tool Design | 16 | 7 |
| 4 | Context Engineering | 15 | 7 |
| 5 | State, Memory and Persistence | 14 | 6 |
| 6 | Error Handling and Recovery | 16 | 7 |
| 7 | Permissions, Guardrails and Human in the Loop | 15 | 6 |
| 8 | Long-Running Agents | 14 | 6 |
| 9 | Multi-Agent Harnesses | 13 | 6 |
| 10 | Eval-Driven Development | 16 | 7 |
| 11 | Building Eval Datasets | 14 | 6 |
| 12 | LLM as a Judge in Practice | 16 | 8 |
| 13 | Evaluating Agents | 16 | 7 |
| 14 | Tracing Agents | 15 | 7 |
| 15 | Production Monitoring and Online Evals | 14 | 6 |
| 16 | The Improvement Loop | 13 | 6 |
| | **Total** | **236** | **106** |

Drill counts are the ideas listed above; the target band is 6-9 per topic, so a few more can be added at drill-writing time.

## 6. Risks and open questions

**Fast-moving facts to fact-check when each card is written:**
- **SDK APIs.** Claude Agent SDK, OpenAI Agents SDK and LangGraph change often. Class names, permission modes, session and handoff APIs, guardrail hooks and subagent config must be checked against current docs on the day the card is written, and the card should name the version checked.
- **OpenTelemetry GenAI conventions.** These were still marked experimental (development status) at last check. Attribute names have been renamed before. Check the current status and names, and say on the card if they are not yet stable.
- **OpenInference versus OTel GenAI.** The two overlap, and vendors are moving toward OTel. Check which one Phoenix and Langfuse emit and accept today.
- **Vendor features.** Phoenix and Langfuse features (online evals, prompt management, datasets, experiments), licences and self-hosting steps change. Check before writing cards 14.9, 14.10, 15.2 and 15.9.
- **Model API details.** Stop reasons, parallel tool call behaviour, prompt caching rules, context editing and tool search are provider features. Check exact names and limits per provider.
- **Inspect.** Agent and sandbox APIs are still moving. Check the current `@task`, solver, scorer and sandbox API.
- **MCP.** The spec has had several revisions (transports, auth). Check the current version.
- **Long-running harness articles** describe specific experiments and model versions. Teach the patterns, not the numbers, and do not claim results the articles do not state.
- **pass^k** naming and definition: confirm the source and wording before card 13.9.

**Open questions for Alex:**
1. Keep the directory name `16_Agent_Harness_and_Evals`, or rename to `16_Agent_Harnesses_Evals_and_Observability`? The longer name is more accurate but long in the sidebar.
2. Sixteen topics and about 236 cards is larger than `10_AI_Engineering`. Cut topic 9 (multi-agent) into topic 8, or merge 15 into 14, if a smaller course is wanted.
3. Which model API should code snippets use by default? The proposal is provider-neutral prose with small labelled snippets, mostly against the Anthropic Messages API and one OpenAI example per SDK comparison.
4. Is the repository maintenance capstone a good fit, or would a support agent with a fake order database be better for interview stories?
5. Do we want a `research/course_outlines.md` in this course, like `10_AI_Engineering`, to record the source list?
6. A course directory with only `OUTLINE.md` will show in the site nav as an empty course. Fine on this branch, but topic folders should exist before this merges to `main`.

## 7. Rules for writing the cards later

- Own words only. Sources give headings and ideas; never copy or closely paraphrase their text.
- No invented companies, products or characters. Use real systems and mechanisms (real SDKs, real APIs, real open-source tools).
- Numbers in examples are labelled as assumptions unless they come from a cited, checked source.
- Code snippets are small. Any snippet that was not run is labelled as not run.
- Each card follows the `10_AI_Engineering` style: plain definition, why and how, trade-offs, interview angle, real-world examples, recap. One diagram per card.
- Link to an existing card in `10_AI_Engineering` or `04_LangChain_and_LangGraph` instead of re-explaining it.
- Plain English, short sentences.
