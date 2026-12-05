# SOURCES-CHECK: course 16 (Agent Harnesses, Evals and Observability)

Checked 2026-12-05 (Europe/Madrid) from the box with curl and WebFetch. "Confirmed" means the page loads and the heading or idea the outline attributes to it is on the page. Nothing was copied; only heading names and ideas are recorded. Huyen's *AI Engineering* is a book and was not re-checked here.

## Summary

- All 23 listed URLs load (HTTP 200) except Phoenix docs, which return 403 to curl (bot block) but load through WebFetch. No dead sources.
- Nothing is attributed to a source that does not say it. Four things need a wording fix in the outline (items A to D below) and four are caveats for the card writers.

## Fixes needed in OUTLINE.md

| # | Where | Problem | Fix |
|---|---|---|---|
| A | Topic 4 sources ("LangGraph persistence docs (5, 14)"), cards 4.5, 4.6, 4.14 | The LangGraph `/persistence` page is now a short overview (checkpointer vs store, troubleshooting). The old `/durable-execution` URL redirects to it. The real material is on `/checkpointers`, `/use-time-travel` and `/interrupts`. | Cite those three pages. |
| B | Cards 4.6 and 4.7 ("replay") | In LangGraph, "replay" means re-running nodes after an earlier checkpoint, and that **does call the model and tools again**. The outline's "replay without calling the model" is the course's own meaning. | Name the course term explicitly ("journal replay") and add a line that LangGraph uses the word differently. |
| C | Card 4.14 ("checkpointers are not durable execution") | LangGraph docs say checkpointers give fault tolerance and keep per-node "pending writes" so finished nodes are not re-run when a sibling node fails. So the claim is too blunt. | Reword: checkpoints give resume at super-step granularity but not exactly-once side effects, so an ambiguous write still needs verify-before-retry. |
| D | Risks section, OTel ("experimental at last check") | Status is now stated as **Development** on every span page. Conventions now live in `open-telemetry/semantic-conventions-genai`; the old opentelemetry.io page says "Moved". The repo README still lists the schema URL as TODO. Spans are split into client-inference (`chat`), invoke-agent (`invoke_agent`, also `create_agent`) and execute-tool pages. | Update the risk bullet; cards 3.5 and 3.8 must cite the new repo and say the attribute names can still change. |

## Caveats for card writers (not errors)

1. **Phoenix licence is Elastic License 2.0** (source-available, free to self-host, not OSI open source). Langfuse is mostly MIT with some separately licensed enterprise parts (the LICENSE file says "Portions ... licensed as follows"). Do not call Phoenix "open source" in a card.
2. **DeepLearning.AI "Evaluating AI Agents"** page confirms observability, component evals, router and skill evals, trajectory evals and a convergence score, taught with Arize. It does **not** mention Phoenix by name (the other course page does). The original reading list's "both use Phoenix in the labs" is unverified for this one.
3. **pass^k** primary source: tau-bench (arXiv 2406.12045) defines pass^k as a reliability metric over repeated trials. The abstract confirms the metric and the benchmark's database-state scoring. Use it as the primary source and state the independence assumption when deriving.
4. **Prevalence correction** primary source: Rogan and Gladen, *Estimating prevalence from the results of a screening test*, Am J Epidemiol 107(1):71-6, 1978. Formula matches the outline: (apparent + specificity - 1) / (sensitivity + specificity - 1). Estimates can fall outside 0 to 1 when apparent prevalence is below 1 - specificity or above sensitivity, so do not clip silently.

## Per-source results

| Source | URL | Status | Confirmed | Wrong or missing |
|---|---|---|---|---|
| Anthropic, Building effective agents | anthropic.com/research/building-effective-agents | 200 (pub. 2024-12-19) | Headings: when to use agents, frameworks, augmented LLM, five workflow patterns (prompt chaining, routing, parallelization, orchestrator-workers, evaluator-optimizer), agents, Appendix 1 (customer support, coding), Appendix 2 prompt engineering your tools (incl. poka-yoke) | none |
| Anthropic, Effective context engineering | anthropic.com/research/effective-context-engineering-for-ai-agents | 200 (2025-09-29) | context vs prompt engineering, anatomy of context, agentic search and just-in-time retrieval, long-horizon: compaction, structured note-taking, sub-agent architectures | Tool-result clearing is **not** in the essay; it is a provider feature (see context-editing docs, 200) |
| Anthropic, Effective harnesses for long-running agents | anthropic.com/research/effective-harnesses-for-long-running-agents | 200 (2025-11-26) | initializer agent, feature list, progress file, `init.sh`, incremental progress with git, end-to-end testing, getting up to speed, failure modes and solutions | none |
| Anthropic, Harness design for long-running apps | anthropic.com/research/harness-design-long-running-apps | 200 (2026-03-24) | planner, generator, evaluator, sprint contracts, removing the sprint construct, gradable subjective quality | none |
| Lance Martin, Agent Harness Design: 3 Patterns | claude.com/resources/articles/harnessing-claudes-intelligence | 200 | Author is Lance Martin (Claude Platform team). Three patterns match the outline: lean on the model, strip the harness down, set boundaries carefully | none |
| 12-Factor Agents | github.com/humanlayer/12-factor-agents | 200 (last commit 2025-09-21) | All 12 factor names match the crosswalk. The pre-fetch item is "Factor 13" in an Honorable Mentions appendix. Content licence CC BY-SA 4.0, code Apache-2.0 | Outline calls it "Appendix: pre-fetch context": fine. Factor 11 title is "Trigger from anywhere, meet users where they are" |
| OpenAI, Practical guide to building agents | openai.com/business/guides-and-resources/a-practical-guide-to-building-ai-agents/ | 200 | what is an agent, when to build one, foundations (models, tools, instructions), orchestration (single, manager pattern, decentralized handoffs), guardrails (types, building) | none |
| LangGraph persistence | docs.langchain.com/oss/python/langgraph/persistence | 200 | checkpointers vs stores, troubleshooting. See fixes A to C | Page is thin now; use `/checkpointers`, `/use-time-travel`, `/interrupts` (all 200) |
| OpenAI Agents SDK | openai.github.io/openai-agents-python/ | 200 | sessions (incl. "resuming interrupted runs with the same session"), guardrails (input, output, tool, tripwires), handoffs, tracing pages all 200 | none |
| Claude Agent SDK | code.claude.com/docs/en/agent-sdk/overview | 200 | permissions (modes, allow/deny rules), subagents, sessions (continue, resume, fork), hooks pages all 200 | none |
| Husain, Your AI Product Needs Evals | hamel.dev/blog/posts/evals/index.html | 200 | Level 1 unit tests (scoped tests, test cases, run regularly), Level 2 human and model eval (logging traces, looking at traces, LLM eval), Level 3 A/B, evaluating RAG, debugging | none |
| Husain, Field Guide to Rapidly Improving AI Products | hamel.dev/blog/posts/field-guide/ | 200 | error analysis (bottom-up vs top-down), simple data viewer, domain experts, synthetic data, trust in evals incl. criteria drift, binary decisions over scales, critiques, alignment with human judgement, count experiments not features | none |
| Husain, AI Evals FAQ | hamel.dev/blog/posts/evals-faq/ | 200 | ~70 questions incl. error analysis (open and axial coding), how many examples, sampling production traces, binary vs Likert, trusting automated evals, annotators and disagreements, CI vs production, evaluating agentic workflows and coding agents, sensitive data | none |
| Husain, Using LLM-as-a-Judge | hamel.dev/blog/posts/llm-judge/index.html | 200 | principal domain expert, dataset dimensions, pass/fail with critiques, iterate the judge, error analysis, specialised judges, FAQ incl. validating a judge against human labels; TPR and TNR with correction of estimates | Cohen's kappa is **not** in the guide (it is in the DeepLearning.AI course) |
| DeepLearning.AI, Evaluating AI Agents | deeplearning.ai/courses/evaluating-ai-agents | 200 | with Arize AI; observability, router and skill evals, trajectory evals, convergence score, experiments, production monitoring | No mention of Phoenix by name (caveat 2) |
| DeepLearning.AI, Evaluating and Improving Agentic Applications | deeplearning.ai/courses/evaluating-and-improving-agentic-applications | 200 | error analysis and test sets, code evaluators and LLM judges with precision, recall and Cohen's kappa, trajectory and outcome checks, comparing versions, production failures into regression tests; Phoenix labs | none |
| Arize Phoenix | arize.com/docs/phoenix | 403 to curl, OK via WebFetch | tracing over OTLP, built on OpenTelemetry and OpenInference, evaluation (LLM, code, human), datasets and experiments, prompt playground | Licence ELv2 (caveat 1). Page is bot-blocked for scripts |
| Langfuse | langfuse.com/docs | 200 | observability, prompts, evaluation (production traffic and datasets), self-hosting page exists | Licence is mixed (caveat 1) |
| Inspect (UK AISI) | inspect.aisi.org.uk | 200 | tasks, solvers, scorers, agents page, sandboxing page; MIT licence | none |
| OTel GenAI conventions | github.com/open-telemetry/semantic-conventions-genai | 200, active (commit 2026-12-04) | spans for inference, embeddings, retrieval, invoke-agent, execute-tool; MCP and provider pages; `gen_ai.operation.name`, `gen_ai.usage.input_tokens`, `gen_ai.usage.output_tokens`, `gen_ai.tool.name`, `gen_ai.agent.name`, `gen_ai.conversation.id`; status Development | Outline's "experimental" is stale wording (fix D) |
| OpenInference | github.com/Arize-ai/openinference | 200, Apache-2.0 | `spec/` folder with attributes, spans, semantic conventions | none |
| MCP specification | modelcontextprotocol.io/specification/latest | 200, resolves to the 2026-07-28 revision | spec exists | Pin the revision in cards |
| Temporal workflows | docs.temporal.io/workflows | 200 | page exists | not checked in depth; check at card 4.13 time |
| Who Validates the Validators? | arxiv.org/abs/2404.12272 | 200 | Shankar et al., Apr 2024; EvalGen; **criteria drift** (criteria depend on seeing outputs); human grading of a subset to align evaluators | none |
| tau-bench (pass^k) | arxiv.org/abs/2406.12045 | 200 | defines pass^k, scores by comparing database state with goal state | none |
| Rogan and Gladen 1978 | doi.org/10.1093/oxfordjournals.aje.a112510 | 200 (abstract) | frequency of positive tests is a biased prevalence estimate; adjustment given | PDF-only; formula checked via secondary sources (epiR docs, Speybroeck et al. 2012) |

## Not checked

Huyen's *AI Engineering* chapters (book), the `10_AI_Engineering` and `04_LangChain_and_LangGraph` card titles the coverage map cites (Opus read them in the repo), provider pricing and caching rules (to be checked at card time), Temporal and MCP content beyond page existence.
