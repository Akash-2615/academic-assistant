# Pattern 4 — Parallelization: Voting

## Definition

Voting is the form of parallelisation in which the same task is run multiple times, usually with deliberately varied prompts or perspectives, and the results are compared to produce a more reliable final answer. Unlike Sectioning, where each worker receives different input, in Voting every worker receives the same input. The workers are therefore redundant by design, and that redundancy is precisely what provides the error detection.

The statistical intuition behind Voting is that independent errors tend not to coincide. If three reviewers examine the same argument and only one of them reports a flaw at a particular point, that report is likely to be either a genuine subtle catch or a single reviewer's mistake — and either way the disagreement is informative. Agreement across independent runs is evidence of reliability; disagreement is a signal that something needs attention.

## When to use it

Use Voting when correctness matters more than cost, when the task is high-stakes or error-prone, when you need confidence in a claim, or when a single model pass shows high variance between runs. Verifying a mathematical derivation, checking a factual claim before relying on it, and reviewing code for defects are all appropriate applications, because in each case a missed error is expensive and a false alarm is cheap.

In this project's rulebook, Voting is selected by rule **R4**: the structure is predictable, one LLM pass is not enough, and what the task needs is diverse perspectives on the *same* input in order to reduce variance, catch mistakes, or cross-check a risky claim. The deterministic fallback triggers on signals such as "compare", "double-check", "cross-check", "verify", "second opinion", "perspectives", "consensus", "accurate", "risky", and "high-stakes".

## When not to use it

Do not use Voting for tasks with no single correct answer, such as creative writing, because there is nothing meaningful to agree about and the aggregation step merely averages away distinctiveness. Do not use it when cost or latency is constrained, since it multiplies the number of calls with no latency saving. Do not use it when the workers are not genuinely independent, because correlated workers agree with each other for the wrong reasons and produce false confidence.

## How to obtain diversity

The value of Voting depends entirely on the independence of its voters, so diversity must be engineered deliberately rather than assumed. Running the identical prompt three times at low temperature produces three nearly identical answers, which yields the appearance of consensus without any of its substance. This is the single most important practical point about the pattern.

Several mechanisms create genuine diversity. Assigning each voter a distinct role or lens — for example one checking factual accuracy, another checking logical structure, a third checking completeness — makes the voters examine different failure classes. Varying temperature increases output variation, though it also increases noise. Using different underlying models provides the strongest independence, since different models have genuinely different weaknesses. Reframing the prompt, such as asking one voter to argue for a claim and another against it, produces structured disagreement.

## Aggregation strategies

How votes are combined determines what guarantee the system provides, and the choice should follow from the cost asymmetry of the task. Majority voting takes the most common answer and suits classification with discrete labels. Unanimity requires all voters to agree and is appropriate when false positives are expensive, since any disagreement escalates rather than resolves. Any-flag treats a single dissenting voter as sufficient to raise a concern, which suits safety and code review where a missed defect costs far more than a spurious warning. Synthesis uses a further LLM call to reconcile the responses into one answer that notes points of agreement and disagreement, which is the most flexible option for open-ended text.

In this project, Voting is implemented as a LangGraph `StateGraph` with several independent voter nodes running in parallel followed by an `aggregate` node. The aggregation node receives the original question together with all voter outputs, which lets it perform synthesis rather than mechanical counting, and lets it report disagreement to the user rather than concealing it behind a majority.

## Failure modes

The dominant failure mode is correlated voters, which produce false confidence. Because all voters share the same underlying model and often near-identical prompts, they tend to make the same mistakes, so unanimous agreement on a wrong answer is entirely possible. Voting reduces random variance far more effectively than it reduces systematic bias, and this limitation should be stated explicitly whenever the pattern's reliability is discussed.

A second failure mode is the aggregation step silently discarding a correct minority answer. When two voters are confidently wrong and one is quietly right, majority voting selects the wrong answer and destroys the useful signal. Synthesis aggregation that surfaces disagreement rather than resolving it by count mitigates this, at the cost of returning a less decisive answer.

## Cost analysis

Voting is the most expensive pattern per unit of output, since it costs one call per voter plus aggregation while producing a single answer. Three voters plus synthesis means four calls for one response. It buys no latency improvement over a single call, because although voters run concurrently, the aggregation step still waits for the slowest of them. The pattern is therefore justified only when the cost of an undetected error exceeds the cost of the extra calls.

## Worked academic example

Consider the task "check whether my proof that the halting problem is undecidable is correct". Three voters examine the same proof: one assesses logical validity step by step, one checks whether the definitions and terminology are used correctly, and one looks for missing cases or unstated assumptions. Suppose two voters find the proof sound while the third notes that the diagonalisation step assumes the decider is total without justifying it. Under any-flag aggregation this concern is surfaced to the student, which is the desired behaviour: a possible gap in a proof is worth reporting even when the majority missed it.

## Exam-style questions

**Q: Define Voting and explain the statistical intuition that justifies it.**
A: Voting runs the same task multiple times with varied prompts or perspectives and compares the results. It is justified by the observation that independent errors rarely coincide, so agreement across independent runs is evidence of reliability while disagreement flags material needing attention.

**Q: Why is engineered diversity essential, and how is it achieved?**
A: Without diversity the voters return nearly identical answers, giving the appearance of consensus with none of its substance. Diversity is engineered by assigning each voter a distinct role or lens, varying temperature, using different underlying models, or reframing the prompt so voters argue opposing positions.

**Q: Name four aggregation strategies and give an appropriate use for each.**
A: Majority voting suits discrete classification; unanimity suits cases where false positives are costly, since any disagreement escalates; any-flag suits safety and code review, where a missed defect costs more than a false alarm; and synthesis, which reconciles responses with an additional LLM call, suits open-ended text and can report disagreement explicitly.

**Q: What is the principal limitation of Voting as a reliability mechanism?**
A: Voters drawn from the same model with similar prompts are correlated, so they tend to make the same mistakes and can agree unanimously on a wrong answer. Voting reduces random variance much more effectively than systematic bias, so unanimity must not be interpreted as proof of correctness.
