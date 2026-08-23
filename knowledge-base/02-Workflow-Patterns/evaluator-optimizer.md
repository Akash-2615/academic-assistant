# Pattern 6 — Evaluator-Optimizer

## Definition

The Evaluator-Optimizer pattern places two LLM roles in a loop. A generator produces a draft, an evaluator critiques that draft against stated criteria, and the generator revises using the critique. The cycle repeats until the evaluator accepts the draft or a maximum number of rounds is reached. It is the pattern that implements iterative refinement, and it is the only one of the six that contains a genuine feedback loop.

The pattern rests on a specific empirical observation: language models are frequently better at critiquing text than at producing flawless text in one pass. Separating the roles exploits this asymmetry. A model asked to write and self-check simultaneously tends to do neither thoroughly, whereas a model given a finished draft and asked only to find problems with it will identify issues it would not have avoided while writing.

## When to use it

Use Evaluator-Optimizer when clear evaluation criteria exist, when iterative refinement measurably improves the output, and when the cost of additional calls is justified by the quality gain. Tasks with an explicit rubric, a word limit, a required format, or an instruction to "keep improving until" are natural fits, because the evaluator has something concrete to check against.

In this project's rulebook, Evaluator-Optimizer is selected by rule **R1**, the first rule evaluated: the task's structure is not predictable in advance, and its quality criteria are explicit enough to score automatically. The deterministic fallback triggers on signals including "rubric", "criteria", "score", "grade", "marks", "until", "refine", "polish", "improve", "revise", "at least", "word limit", "no more than", "must include", and "publication-ready".

## When not to use it

Do not use Evaluator-Optimizer when the evaluation criteria cannot be articulated, because a vague critique produces vague revisions and the loop drifts without converging. Do not use it when a single pass already meets the requirement, since the extra calls are then pure overhead. Do not use it when the output is short or purely factual, because there is little to refine in a one-sentence answer. Do not use it when latency is critical, as the loop is inherently sequential and cannot be parallelised.

## The critical requirement: articulable criteria

The single most important precondition for this pattern is that the criteria must be articulable. "Make it better" is not a criterion; "each key point must cite a specific passage, the summary must not exceed two hundred words, and every technical term must be defined on first use" is. Without concrete criteria the evaluator produces generic advice such as "add more detail", the generator complies superficially, and the loop consumes calls without converging on anything.

This requirement is precisely what rule R1 tests when it asks whether quality criteria are "explicit enough to score automatically". The presence of a rubric, a word count, a required format, or an explicit "keep improving until" instruction is evidence that an evaluator will have something checkable to work with. Its absence sends the task to Orchestrator-Workers under rule R2 instead.

## Mechanics and implementation

The generator and evaluator should use separate prompts with genuinely different framings, and the evaluator must be asked for structured output rather than prose. A useful evaluator contract returns a verdict — accept or revise — together with specific, actionable feedback and optionally a score against each criterion. Structured output matters because the loop's continuation condition has to be read programmatically, and parsing "this is quite good but could be improved" into a decision is unreliable.

The loop requires a hard iteration cap enforced in code. Two or three rounds is typical, since gains diminish sharply after the second revision while cost continues to accumulate linearly. Without a cap the pattern can loop indefinitely, because an evaluator asked to find problems will nearly always find something further to say. When the cap is reached without acceptance, the system should return the best draft so far and disclose that the criteria were not fully met, rather than presenting an unaccepted draft as final.

In this project, Evaluator-Optimizer is implemented as a LangGraph `StateGraph` in which a generator node and an evaluator node are connected by a conditional edge that either loops back for revision or proceeds to a `final` node. The conditional edge inspects both the evaluator's verdict and the current round count, so the loop terminates on either acceptance or exhaustion.

## Failure modes

The most common failure mode is a sycophantic evaluator that accepts the first draft unconditionally, which reduces the pattern to a single generation call plus a wasted evaluation. This is mitigated by instructing the evaluator to assume the draft has flaws and to report the most significant one, and by requiring it to justify an acceptance against each stated criterion rather than merely asserting it.

The opposite failure is an insatiable evaluator that never accepts, so every run exhausts the iteration cap. This is usually a symptom of criteria that are impossible to satisfy simultaneously, or of an evaluator prompt that rewards finding fault regardless of severity. Requiring the evaluator to distinguish blocking problems from optional improvements addresses this.

A third failure mode is oscillation, in which successive revisions alternate between two states because the evaluator's feedback is inconsistent between rounds. Passing the full revision history to the evaluator, so it can see what has already been tried, reduces oscillation considerably.

## Worked academic example

Consider the task "write a two-hundred-word abstract for my project report; it must state the problem, the method, and the result, and must not exceed the word limit". The generator produces a draft. The evaluator checks each criterion in turn and reports that the method is described but the result is stated only vaguely, and that the draft runs to two hundred and forty words. The generator revises to address both points. The evaluator now finds all criteria satisfied and accepts, ending the loop after two generation calls and two evaluation calls.

## Combination with Prompt Chaining

Evaluator-Optimizer composes naturally with Prompt Chaining when a first pass produces a draft and the prompt states explicit criteria the draft must then be refined against. This project encodes that composition as combo rule **C2**: Prompt Chaining followed by Evaluator-Optimizer. The chain does the structured production work, and the evaluator loop then polishes the result against the stated criteria. Notably, the deterministic fallback applies C2 automatically whenever rule R6 selects Prompt Chaining and criteria words are also detected in the prompt.

## Exam-style questions

**Q: Define Evaluator-Optimizer and state the empirical observation that motivates it.**
A: A generator produces a draft, an evaluator critiques it against stated criteria, and the generator revises, looping until acceptance or an iteration cap. It is motivated by the observation that models are frequently better at critiquing existing text than at producing flawless text in one pass, so separating the two roles exploits that asymmetry.

**Q: What is the critical precondition for this pattern, and what happens without it?**
A: The evaluation criteria must be articulable and checkable. Without concrete criteria the evaluator produces generic advice such as "add more detail", the generator complies superficially, and the loop consumes calls without converging.

**Q: Describe two opposing failure modes of the evaluator and how each is mitigated.**
A: A sycophantic evaluator accepts the first draft unconditionally, reducing the pattern to one generation plus a wasted call; it is mitigated by instructing the evaluator to assume flaws exist and to justify acceptance against each criterion. An insatiable evaluator never accepts, exhausting the cap every run; it is mitigated by requiring the evaluator to separate blocking problems from optional improvements.

**Q: Why must the iteration cap be enforced in code rather than requested in the prompt, and what should happen when it is reached?**
A: Because an evaluator asked to find problems will nearly always find something further to say, so a prompt-level request does not bound cost reliably. When the cap is reached without acceptance, the system should return the best draft so far and disclose that the criteria were not fully met.
