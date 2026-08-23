# Pattern 5 — Orchestrator-Workers

## Definition

In the Orchestrator-Workers pattern, a central orchestrator LLM analyses the incoming task, dynamically decomposes it into subtasks, delegates each subtask to a worker LLM, and then synthesises the workers' outputs into a final result. The distinguishing feature is that the decomposition happens at runtime: neither the number of subtasks nor their content is fixed in the code.

This runtime decomposition is what separates Orchestrator-Workers from Sectioning. In Sectioning the engineer decides in advance how the work divides, even if the exact boundaries are computed from the input. In Orchestrator-Workers the model decides what the subtasks are after seeing the input, so one run may produce three subtasks and another seven. This is genuine model-directed control flow, which is why the pattern is described as the bridge between fixed workflows and autonomous agents.

## When to use it

Use Orchestrator-Workers when you cannot predict the required subtasks before seeing the input, when different inputs of the same nominal type need substantially different decompositions, or when the task is genuinely exploratory. "Build me a four-week revision plan for my exams" is a good example, because the correct subtasks depend entirely on which subjects the student is studying, how much time remains, and where their weaknesses lie — none of which the engineer knows at design time.

In this project's rulebook, Orchestrator-Workers is selected by rule **R2**: the task's structure is not predictable in advance, and its quality criteria are too open-ended to automate feedback against, so the subtasks themselves have to be planned at runtime. The deterministic fallback triggers on signals such as "research", "investigate", "explore", "figure out", "plan", "roadmap", "strategy", "break down", "study plan", "from scratch", and "end to end".

Note the interaction with rule **R1**. Both R1 and R2 apply to unpredictable structure; the discriminator is whether explicit quality criteria exist. If the prompt states criteria that a critic could score against, R1 fires first and selects Evaluator-Optimizer. Only when criteria are absent or too vague to automate does R2 select Orchestrator-Workers.

## When not to use it

Do not use Orchestrator-Workers when the decomposition is in fact predictable, because then Sectioning or Prompt Chaining achieves the same result far more cheaply and predictably. Do not use it when cost or latency is tightly constrained, since the pattern requires at minimum a planning call, one call per subtask, and a synthesis call. Do not use it without a cap on the number of subtasks the orchestrator may create, or a pathological input can generate an unbounded number of worker calls.

## Mechanics and implementation

The pattern has three phases. In the planning phase the orchestrator receives the task and emits a structured list of subtasks, ideally as JSON so it can be parsed and validated. In the execution phase each subtask is dispatched to a worker, typically concurrently, with the worker receiving the subtask description plus whatever shared context it needs. In the synthesis phase a final call combines the worker outputs into a coherent whole.

Validation of the plan is essential and frequently omitted. The orchestrator's output must be checked for parseability, for a subtask count within an acceptable range, and for non-empty subtask descriptions before any worker is dispatched. A plan that fails validation should trigger either a single retry or a fallback to a fixed decomposition, because dispatching workers based on a malformed plan wastes the majority of the run's cost.

In this project, Orchestrator-Workers is implemented as a LangGraph `StateGraph` with a planning node, a set of worker nodes, and a `synthesis` node that produces the final answer. The plan is parsed with a tolerant JSON parser, since models frequently wrap JSON in markdown fences or add a preamble, and a strict parser would fail on output that is otherwise perfectly usable.

## Failure modes

The most consequential failure mode is a bad plan, because everything downstream inherits it. If the orchestrator decomposes a revision-planning task into subtasks that omit a subject entirely, no worker will cover that subject and the synthesis step has no way to notice the omission. Plan quality effectively caps output quality, so the planning prompt deserves the most careful tuning of any prompt in the workflow.

A second failure mode is subtask overlap, where the orchestrator produces subtasks that duplicate one another, wasting calls and producing repetitive synthesis. Instructing the orchestrator explicitly that subtasks must be non-overlapping and collectively exhaustive reduces this substantially.

A third failure mode is cost explosion. Because the model chooses the number of subtasks, an ambiguous or very large input can produce a plan with many more subtasks than anticipated. A hard cap enforced in code, rather than merely requested in the prompt, is the only reliable defence.

## Worked academic example

Consider the task "help me prepare for my Machine Learning end-semester exam in three weeks". The orchestrator inspects the request and produces a plan: assess which topics the syllabus covers, identify which of them are historically heavily weighted, allocate study time across three weeks, design a practice-problem schedule, and specify revision checkpoints. Five workers each address one subtask, and the synthesis step assembles a single coherent plan. A different student's request — say, one week rather than three, or a different syllabus — would legitimately produce a different number of subtasks, which is exactly why the decomposition cannot be hard-coded.

## Comparison with Sectioning

Sectioning and Orchestrator-Workers both fan work out to parallel workers and merge the results, and are easily confused. The difference lies in who decides the decomposition. In Sectioning the engineer fixes the decomposition strategy in advance, so the structure is predictable and the pattern is cheap and testable. In Orchestrator-Workers the model decides the decomposition at runtime, which buys adaptability at the cost of predictability, an extra planning call, and the risk of a bad plan.

## Exam-style questions

**Q: Define Orchestrator-Workers and state its distinguishing feature.**
A: An orchestrator LLM analyses a task, dynamically decomposes it into subtasks, delegates each to a worker LLM, and synthesises the results. Its distinguishing feature is that the decomposition happens at runtime, so neither the number nor the content of the subtasks is fixed in code.

**Q: Distinguish Orchestrator-Workers from Sectioning.**
A: Both fan work out to parallel workers and merge results, but in Sectioning the engineer fixes the decomposition strategy in advance, making the workflow predictable and cheap, whereas in Orchestrator-Workers the model decides the decomposition after seeing the input, gaining adaptability at the cost of an extra planning call and the risk of a bad plan.

**Q: R1 and R2 both apply to tasks with unpredictable structure. What discriminates them?**
A: The presence of explicit, automatable quality criteria. If the prompt states criteria a critic could score a draft against, R1 fires and selects Evaluator-Optimizer. If the criteria are absent or too open-ended to automate, R2 fires and selects Orchestrator-Workers so the subtasks can be planned at runtime.

**Q: Why does plan quality cap output quality, and what follows for implementation?**
A: Every worker and the synthesis step operate strictly within the plan, so anything the plan omits is absent from the final output and cannot be recovered downstream. It follows that the planning prompt needs the most careful tuning, and that the plan must be validated for parseability, subtask count, and non-empty descriptions before any worker is dispatched.
