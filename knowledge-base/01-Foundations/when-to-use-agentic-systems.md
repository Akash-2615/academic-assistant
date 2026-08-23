# When to Use an Agentic System

## The cost-benefit test

Agentic systems trade latency and cost for better task performance, so the first question to ask about any candidate application is whether that trade is worth making. A system that answers a factual lookup does not need multiple LLM calls; a system that drafts, critiques, and revises a piece of technical writing plausibly does. The test is whether the extra calls buy a quality improvement that a user or an evaluation metric can actually detect.

The recommended escalation ladder runs from cheapest to most complex. First try a single optimised prompt. If that fails, add retrieval or in-context examples so the model has better information to work from. If that still fails, introduce a fixed multi-step workflow. Only if the task genuinely cannot be decomposed in advance should runtime planning or autonomy be considered. Each rung on this ladder should be justified by an observed failure of the rung below it.

## Signals that a single prompt is enough

A single LLM call is usually sufficient when the task has one clear objective, a bounded input that fits comfortably in the context window, and no requirement for verification or iteration. Summarising a two-page article, answering a definitional question, or reformatting text are all single-call tasks. Wrapping these in a multi-step workflow adds cost and latency while producing output that is no better and sometimes worse, because each hand-off between steps can lose information.

Retrieval augmentation is not the same as multi-step orchestration, and it should be considered before any workflow pattern. If the model is failing because it lacks the specific facts of a course, a textbook, or a set of lecture notes, the correct fix is to give it those facts through retrieval, not to call it three times in sequence. A single grounded call frequently outperforms an elaborate ungrounded workflow.

## Signals that a workflow is needed

A workflow becomes appropriate when the task contains genuinely distinct stages whose outputs feed one another, when the input must be split because it exceeds what one call can handle well, when independent perspectives are needed to reduce error, or when explicit quality criteria exist that a critic can score a draft against. Each of these signals maps onto a specific pattern, which is what the decision framework formalises.

Distinct ordered stages point to Prompt Chaining. Categorically different kinds of input point to Routing. A large input that splits into independent parts points to Sectioning. A need for cross-checking or variance reduction on one input points to Voting. Unpredictable decomposition points to Orchestrator-Workers. Explicit, scoreable quality criteria point to Evaluator-Optimizer.

## Signals that you should not build an agentic system

Agentic systems are the wrong choice when latency budgets are tight, when the task is high-volume and low-margin so per-call cost dominates, when outputs must be perfectly reproducible for audit purposes, or when a deterministic program would simply be correct. Sorting records, validating a schema, and computing statistics should be code, not prompts. Using an LLM where arithmetic or a database query would do is a common and expensive design error.

Reproducibility deserves particular attention in academic and regulated settings. Because LLM outputs vary between runs even at low temperature, an agentic system cannot guarantee identical output for identical input. If a task requires bit-identical reproducibility, it needs deterministic code, or at minimum a cached and versioned record of every model response.

## Human oversight and stopping conditions

Any system with a loop needs a hard stopping condition, because a model asked to keep improving something will usually find something to change. Evaluator-Optimizer in this project caps revision at a fixed maximum number of rounds, and the agentic RAG subgraph permits exactly one re-query after weak retrieval. These caps are not incidental details; without them, cost is unbounded and the system can oscillate indefinitely between two equally acceptable drafts.

Checkpoints for human review should be placed wherever the cost of a wrong action is high or irreversible. A system that drafts an email for approval is far safer than one that sends it. In educational tooling the equivalent principle is transparency: showing the student which passages grounded an answer and which pattern was chosen lets them catch an error the system could not detect itself.

## Exam-style questions

**Q: State the escalation ladder for deciding how complex an LLM system should be.**
A: Begin with a single optimised prompt; add retrieval or in-context examples if it fails; introduce a fixed multi-step workflow if that still fails; and only consider runtime planning or autonomy if the task genuinely cannot be decomposed in advance. Each step must be justified by an observed failure of the previous one.

**Q: Give three situations in which an agentic system is the wrong choice.**
A: When latency budgets are tight and multiple round trips cannot be afforded; when outputs must be exactly reproducible for audit; and when a deterministic program such as a database query or arithmetic computation would simply be correct. High-volume low-margin workloads are a fourth case, since per-call cost dominates.

**Q: Why must every loop in an agentic system have a hard cap?**
A: Because a model asked to keep improving output will almost always find something further to change, so cost becomes unbounded and the system may oscillate between equally acceptable drafts. This project caps Evaluator-Optimizer at a fixed number of revision rounds and allows the RAG subgraph exactly one re-query.
