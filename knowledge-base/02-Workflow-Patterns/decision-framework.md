# The Decision Framework and Routing Rulebook

## Purpose

The decision framework is the procedure for choosing which workflow pattern should run a given task. In its original lecture form it is a question tree; in this project it is compiled into a numbered rulebook of seven primary rules and four combination rules, so that the same rule set can be injected into a model's prompt, executed deterministically in code, and displayed to the user without the three versions ever drifting apart.

The single-source-of-truth design is the important engineering idea here. The rulebook is defined once in Python, and three consumers render it: a function builds the system prompt for the deciding model, a second function executes the same rules in pure Python as a fallback, and the raw rules are served as JSON to the user interface. A rule can therefore never be enforced in code but missing from the prompt, or shown to the user but not actually applied.

## The question tree

The framework asks a short sequence of questions about the task. First, is the task's structure predictable in advance — can you name the steps before seeing the work? If it is not predictable, the follow-up question is whether the quality criteria are explicit enough to score automatically; if they are, the answer is Evaluator-Optimizer, and if they are not, the answer is Orchestrator-Workers.

If the structure is predictable, the next question is whether the inputs are categorically distinct, meaning the prompt could be any one of several different kinds of request. If they are, the answer is Routing. If they are not, the final question is whether a single LLM pass is sufficient. If one pass is not enough, the discriminator is whether the task needs diverse perspectives on the same input, giving Voting, or the splitting of a large input into independent chunks, giving Sectioning. If one ordered sequence of calls is sufficient, the answer is Prompt Chaining.

## The seven primary rules

Rules are evaluated strictly in order, and the first rule whose condition holds wins. **R1** selects Evaluator-Optimizer when structure is unpredictable but quality criteria are explicit enough to score automatically. **R2** selects Orchestrator-Workers when structure is unpredictable and criteria are too open-ended to automate, so subtasks must be planned at runtime. **R3** selects Routing when structure is predictable but inputs are categorically distinct, so a single general prompt would compromise on all of them.

**R4** selects Voting when structure is predictable, one pass is insufficient, and the task needs diverse perspectives on the same input to reduce variance or cross-check a risky claim. **R5** selects Sectioning when structure is predictable, one pass is insufficient, and the task is really about splitting a large input into independent chunks to be merged. **R6** selects Prompt Chaining when structure is predictable and a fixed ordered sequence of calls meets the quality requirement. **R7** is the tie-break: when nothing fires decisively or two rules are equally defensible, take the simplest option — Prompt Chaining — in accordance with the "start simple" mandate.

The ordering of the rules is not arbitrary and is itself examinable. Because R1 precedes R2, a task with unpredictable structure is checked for explicit criteria before being sent to runtime planning. Because R4 precedes R5, a task showing both cross-checking and chunking signals is treated as a Voting problem. And because R7 exists at all, the system always produces an answer rather than failing to classify.

## The combination rules

Combination rules allow a second pattern to run on the first pattern's output, but they are deliberately guarded. **C0** is the guard itself: do not add a second pattern unless one of the rules below clearly fires, because most tasks need exactly one pattern. This guard exists because chaining patterns together multiplies cost, and an unnecessary combination is a common over-engineering error.

**C1** applies Routing followed by Prompt Chaining, when Routing was chosen and the specialist path it routes to itself needs several ordered steps rather than one answer. **C2** applies Prompt Chaining followed by Evaluator-Optimizer, when a first pass produces a draft and the prompt states explicit criteria the draft must then be refined against. **C3** applies Sectioning followed by Prompt Chaining, when Sectioning was chosen and the merged result still needs ordered post-processing such as condensing, then restructuring, then formatting.

## The hybrid decision mechanism

The system decides in two ways, and understanding why both exist is central to this exercise. The primary path renders the rulebook into a system prompt and asks the model to apply it, returning structured JSON that reports the answers to each question, the chosen primary pattern, any combination pattern, the rule identifiers actually applied, and a short justification. This path handles nuance and paraphrase that no keyword rule could catch.

The fallback path executes the same rules in pure Python with no model call, using keyword families to detect the conditions the rules describe. Criteria words such as "rubric" and "word limit" detect explicit criteria; open-ended words such as "investigate" and "roadmap" detect unpredictable structure; distinctness words such as "any question" and "triage" detect categorical variety; chunking words such as "chapter" and "unit-wise" detect splittable input; and diversity words such as "cross-check" and "second opinion" detect the need for multiple perspectives. An input longer than four hundred words containing terms like "pages" or "transcript" is also treated as chunk-shaped.

The fallback exists because the model's output can be unusable — malformed JSON, an invented pattern name, or an invented rule identifier. When validation fails, the deterministic route runs and returns exactly the same dictionary shape, so downstream code cannot tell which path produced the decision. This is a general and reusable design principle: any LLM-produced decision that controls program flow should have a deterministic fallback of identical shape.

## Transparency as a design goal

Because this system is educational, the decision is not merely executed but explained. The interface reports which rules fired, what the model concluded about each question in the tree, and whether the decision came from the model or the deterministic fallback. Exposing the reasoning lets a student check the system's judgement against their own, which is more valuable pedagogically than a correct but opaque answer.

## Exam-style questions

**Q: Why is the rulebook defined once and rendered three ways?**
A: So the rule the model is told to follow, the rule the fallback code executes, and the rule shown to the user can never drift apart. A single Python definition is rendered into the system prompt, executed deterministically as a fallback, and served as JSON to the interface.

**Q: State the discriminator between R1 and R2, and between R4 and R5.**
A: R1 and R2 both handle unpredictable structure; R1 fires when quality criteria are explicit enough to score automatically, giving Evaluator-Optimizer, while R2 fires when they are not, giving Orchestrator-Workers. R4 and R5 both handle predictable structure needing more than one pass; R4 fires when diverse perspectives on the same input are needed, giving Voting, while R5 fires when a large input splits into independent chunks, giving Sectioning.

**Q: What is the purpose of rule R7 and of rule C0?**
A: R7 is the tie-break guaranteeing the system always reaches a decision, selecting the simplest option, Prompt Chaining, when nothing fires decisively. C0 is the combination guard, stating that no second pattern should be added unless a specific combination rule clearly fires, because most tasks need exactly one pattern.

**Q: Why must an LLM-produced routing decision have a deterministic fallback of identical shape?**
A: Because the model may return malformed JSON, an invented pattern name, or an invented rule identifier, and program flow depends on the decision. A fallback returning the identical dictionary shape means downstream code works unchanged regardless of which path produced the decision.
