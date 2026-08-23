# Agentic Workflows vs Autonomous Agents

## Core distinction

An agentic **workflow** is a system in which large language model calls and tools are orchestrated through predefined code paths that the engineer writes in advance. The control flow is fixed and known before the task arrives, so the sequence of steps can be drawn as a diagram and reviewed. All six patterns studied in this exercise — Prompt Chaining, Routing, Parallelization by Sectioning, Parallelization by Voting, Orchestrator-Workers, and Evaluator-Optimizer — are workflows in this sense.

An autonomous **agent**, by contrast, is a system in which the language model itself directs its own control flow at runtime. The agent decides which tool to call, how many times to loop, and when the task is finished. Nothing in the code says "do exactly three steps"; the model keeps acting until it judges the goal met or a stop condition trips. Autonomy buys flexibility on open-ended problems but costs predictability, latency, and money.

The practical difference is where the decision-making lives. In an agentic workflow the decisions live in code written by a human who can test them; in an autonomous agent the decisions live in model outputs that vary between runs. This is why workflows are far easier to debug, evaluate, and cost-estimate, and why production systems overwhelmingly use workflows rather than free-running agents.

## Why the distinction matters for design

Choosing between a workflow and an autonomous agent is a decision about predictability. If you can name the steps of a task before seeing the work, a workflow is almost always the correct choice, because a fixed sequence is cheaper, more testable, and produces consistent output. If you genuinely cannot name the steps in advance — because the number and nature of subtasks depend on the specific input — then some runtime planning is required, which is what the Orchestrator-Workers pattern provides in a controlled way.

Orchestrator-Workers is best understood as the bridge between the two categories. It introduces genuine runtime planning, since the orchestrator decides how many subtasks exist and what each one is, but it keeps that planning inside a fixed three-phase skeleton of plan, execute, synthesise. It is therefore more flexible than a chain and more predictable than a fully autonomous agent.

## The "start simple" mandate

The central engineering guidance from *Building Effective Agents* is to start with the simplest solution that meets the quality requirement, and to add complexity only when it demonstrably improves an outcome you can measure. A single well-written prompt is the correct answer more often than engineers expect. Multi-step orchestration should be introduced only after a single call has been shown to fail.

The reason for the "start simple" mandate is that every added LLM call multiplies cost, latency, and failure surface. A three-step chain makes three round trips instead of one, so it is roughly three times as expensive and slow, and it has three opportunities to produce a malformed output. Complexity is only justified when the quality gain is real and measurable, not merely plausible.

This mandate is directly encoded in the routing rulebook used by this project as rule **R7**: when no rule fires decisively, or when two rules are equally defensible, the system falls back to Prompt Chaining as the simplest multi-step option rather than escalating to something elaborate.

## Common misconceptions

A frequent misconception is that "agent" means "uses tools". Tool use is orthogonal to autonomy: a fixed workflow can call a retrieval tool at a fixed point, which is exactly what the agentic RAG subgraph in this project does, without any autonomy at all. What makes a system agentic is the presence of model-directed control flow, not the presence of tools.

Another misconception is that more LLM calls produce better answers. Additional calls help only when each one contributes something structurally new, such as a different perspective in Voting or an independent critique in Evaluator-Optimizer. Repeating a similar call adds cost and variance without adding information.

## Exam-style questions

**Q: Define an agentic workflow and contrast it with an autonomous agent.**
A: An agentic workflow orchestrates LLM calls and tools through predefined code paths fixed by the engineer before runtime, so its control flow is known and testable. An autonomous agent lets the model itself decide which tools to call and when to stop, so its control flow is determined at runtime. Workflows trade flexibility for predictability, cost control, and debuggability.

**Q: Why does the "start simple" mandate exist, and where does this project encode it?**
A: Every additional LLM call multiplies cost, latency, and failure surface, so complexity must be justified by a measurable quality gain. This project encodes the mandate as rule R7 of the routing rulebook, which selects Prompt Chaining whenever no other rule fires decisively.

**Q: Why is Orchestrator-Workers described as a bridge between workflows and agents?**
A: Because it introduces real runtime planning — the orchestrator decides the number and content of subtasks after seeing the input — while still confining that planning inside a fixed plan, execute, synthesise skeleton. It is more adaptive than a chain but far more predictable than an unbounded agent loop.
