# Pattern 1 — Prompt Chaining

## Definition

Prompt Chaining decomposes a task into a fixed, ordered sequence of LLM calls, where each call operates on the output of the call before it. The sequence is decided by the engineer in advance, so the number of steps and their order never change between runs. Prompt Chaining is the simplest multi-step workflow pattern and the default choice whenever a task has predictable structure.

The defining property of Prompt Chaining is that every step both consumes and produces text, forming a pipeline. Step two does not see the original input except through what step one chose to pass along, which is simultaneously the pattern's greatest strength and its most serious weakness.

## When to use it

Use Prompt Chaining when the task decomposes cleanly into stages you can name before seeing the work, and when each stage is genuinely easier than the whole task. Producing a summary, then extracting key points from that summary, then generating practice questions from those key points is a canonical example: each stage is a simpler problem than "turn this document into study material", and each benefits from the structure the previous stage imposed.

In the routing rulebook of this project, Prompt Chaining is selected by rule **R6** when the structure is predictable and a fixed ordered sequence of calls meets the quality requirement. It is also selected by rule **R7**, the tie-break, whenever no rule fires decisively — making it the system's default pattern in accordance with the "start simple" mandate.

## When not to use it

Do not use Prompt Chaining when a single call already produces acceptable output, because each additional link multiplies cost and latency for no gain. Do not use it when the stages are genuinely independent, since independent work should run in parallel through Sectioning rather than in sequence. Do not use it when the required steps depend on the input in ways you cannot predict, which is the situation Orchestrator-Workers exists to handle.

## Mechanics and implementation

Each step in the chain is a separate LLM call with its own system prompt, narrowly scoped to one job. Keeping the prompts narrow is what makes the pattern work: a prompt that only extracts key points can be tuned and tested independently of the prompt that generates questions. The state passed along the chain should carry the current working text plus any context, such as retrieved passages, that later steps need.

In this project's implementation, Prompt Chaining is a LangGraph `StateGraph` with three sequential nodes named `summary`, `key_points`, and `practice_questions`, preceded by the shared agentic RAG entry node. Each node writes its output into a distinct key of the `ChainingState`, so the full trail of intermediate results remains inspectable after the run rather than being overwritten.

An important implementation detail in this project is that node names must not collide with state keys, because LangGraph raises an error when they do. This is why the state keys are `key_points` and `practice_questions` rather than matching the node names exactly — a small but instructive constraint of the framework.

## Error propagation: the key weakness

The critical failure mode of Prompt Chaining is error propagation. Because each step sees only the previous step's output, a mistake made early is invisible to every later step and is treated as ground truth. If the summarisation step omits a crucial definition, no downstream step can recover it, and the generated practice questions will simply never cover that material. The chain has no mechanism for noticing that something was lost.

Two mitigations are standard. The first is to add programmatic gate checks between steps, validating that each intermediate output satisfies a cheap structural condition — non-empty, correct format, plausible length — before the next call is made. The second is to pass the original input alongside the working text so that later steps can consult the source rather than relying entirely on the previous summary. The second mitigation costs context window but substantially reduces information loss.

## Worked academic example

Consider the task "turn my lecture notes on the OSI model into revision material". The chain runs three steps. The first produces a condensed summary of the notes. The second extracts the key points from that summary as a structured list. The third generates practice questions from those key points. Each prompt is short and single-purpose, and the intermediate outputs are useful to the student in their own right, not merely internal plumbing.

Compare this with the same task attempted in one call. A single prompt asking for a summary, key points, and questions simultaneously typically produces all three at mediocre quality, because the model is dividing its attention. The chain produces better output precisely because each call has one job.

## Trade-offs summary

Prompt Chaining offers high predictability, easy debugging, and simple implementation, since the graph is a straight line and every intermediate result is inspectable. Its costs are latency and price proportional to the number of steps, plus error propagation. Its accuracy per step is high because each prompt is narrow, but its end-to-end robustness is limited by the weakest link.

## Exam-style questions

**Q: Define Prompt Chaining and state its defining property.**
A: Prompt Chaining decomposes a task into a fixed, ordered sequence of LLM calls in which each call operates on the previous call's output. Its defining property is that the sequence is fixed in advance by the engineer, and that each step sees the original input only through what the preceding step passed along.

**Q: What is error propagation in Prompt Chaining, and how is it mitigated?**
A: Error propagation is the failure mode in which a mistake or omission made by an early step is invisible to all later steps and is treated as fact, so the error cannot be recovered downstream. It is mitigated by adding programmatic gate checks that validate each intermediate output before the next call, and by passing the original input alongside the working text so later steps can consult the source.

**Q: Which rulebook rules select Prompt Chaining in this project, and why two?**
A: Rule R6 selects it when the structure is predictable and a fixed ordered sequence meets the quality requirement. Rule R7 also selects it as the tie-break when nothing fires decisively, because the "start simple" mandate says to prefer the simplest option — making Prompt Chaining the system's default.
