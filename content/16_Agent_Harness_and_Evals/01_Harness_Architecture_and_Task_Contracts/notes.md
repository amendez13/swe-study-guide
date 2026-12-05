# Harness Architecture and Task Contracts

What a harness is, how to choose between a workflow and an agent, and what to write down before the first prompt: a task contract, baseline cases and checks that read the end state. It closes with the three harness patterns (lean on the model, strip the harness down, set boundaries) and a one-page decision record. The agent loop itself is topic 2.

## Key Points

- **The harness is the product** — the model proposes; your code decides context, tools, permissions, stopping, state and recovery. Answer "tell me about your agent" in those layers.
- **Workflow or agent** — a workflow follows a path your code fixes; an agent lets the model choose the next step. Build the task both ways and pay for an agent only where inputs vary.
- **Control-flow shapes** — chain, route, parallelise, orchestrate, evaluate and optimise. Each branch point is a place to misclassify, so each gets its own cases.
- **When not to build an agent** — structured inputs, costly irreversible writes, or no written definition of success.
- **Own your control flow** — stops, pauses, approvals and budgets live in code you can read and test (12-Factor Agents, factor 8).
- **Task contract** — success, refusal and escalation as end states, written before any prompt and versioned like code.
- **Baseline cases** — about ten fixed cases from the first commit: each outcome twice, plus known edges such as day 30 of a 30-day window.
- **Deterministic checks** — read the database, not the reply. Every check has a negative control that it must reject.
- **Action classes** — read, write, never. Enforce "never" by not registering the tool.
- **Lean on the model** — a few general tools often beat many narrow ones, as long as there is a boundary around them.
- **Strip the harness down** — scaffolding patches a model weakness; re-test it when the model changes and remove what no longer helps.
- **Set boundaries** — fix cost, UX and security limits in code. Boundaries stay when scaffolding goes.
- **Decision record** — contract, shape, model, tools, boundaries, scaffolding, rejected options, evidence. One page.

## Example

A success check with its negative controls, the first test in the repo:

```python
import sqlite3


def check_success(db: sqlite3.Connection, order_id: int) -> bool:
    (n,) = db.execute("select count(*) from returns where order_id = ?", (order_id,)).fetchone()
    return n == 1


for rows in ([1001], [1001, 1001], []):
    db = sqlite3.connect(":memory:")
    db.execute("create table returns (id integer primary key, order_id int)")
    db.executemany("insert into returns (order_id) values (?)", [(r,) for r in rows])
    print(rows, check_success(db, 1001))
# Output:
# [1001] True
# [1001, 1001] False
# [] False
```

## Prerequisites

- [What an agent is](#10_AI_Engineering/06_RAG_and_Agents/concepts/what-an-agent-is), [write tools](#10_AI_Engineering/06_RAG_and_Agents/concepts/write-tools) and [compounding error in agents](#10_AI_Engineering/06_RAG_and_Agents/concepts/compounding-error-in-agents) in the AI Engineering course.
- [Agent vs chain](#04_LangChain_and_LangGraph/10_Agents/concepts/agent-vs-chain) and [when to write your own agent loop](#04_LangChain_and_LangGraph/10_Agents/concepts/when-to-write-your-own-agent-loop) in the LangChain and LangGraph course.
- Python 3 with `sqlite3`, and pytest for the drills.
