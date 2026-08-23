# Evaluating Agentic Systems

## Why evaluation is the hard part

Building an agentic workflow is comparatively easy; knowing whether it is better than a single prompt is hard. Without measurement, complexity accumulates on the basis of intuition, and the "start simple" mandate becomes unenforceable because there is no evidence that any added step helps. Every claim that a pattern improves quality is a claim about a metric on a dataset, and without both the claim is untestable.

The characteristic difficulty is that LLM outputs are open-ended text with no single correct form, so exact-match scoring is inapplicable to most tasks. Evaluation must therefore rely on some combination of reference-based similarity, rubric scoring by a model judge, human review, and task-specific programmatic checks — each with different costs and blind spots.

## Building an evaluation set

An evaluation set should be small enough to run often and representative enough to be informative; twenty to fifty well-chosen cases usually beat a thousand arbitrary ones. Cases should be drawn from real usage where possible, and should deliberately include the hard and unusual inputs where systems fail, not merely the typical ones where everything works.

Every case needs an input and some notion of what a good output looks like — either a reference answer, a rubric, or a programmatic assertion. Cases should be versioned alongside the code, because an evaluation set that changes silently makes comparisons across versions meaningless. Adding a case for every bug found turns the evaluation set into a regression suite that grows more valuable over time.

## Metrics for the components

Retrieval is measured with ranking metrics. Recall at k asks whether the relevant passage appears among the top k results and is the most important single retrieval metric, since a passage that is never retrieved cannot inform an answer. Precision at k measures what fraction of returned passages are relevant, which matters because irrelevant passages dilute the context. Mean reciprocal rank rewards ranking the correct passage highly.

Generation is measured on faithfulness and answer relevance. Faithfulness asks whether every claim in the answer is supported by the supplied context, and is the metric most directly connected to hallucination. Answer relevance asks whether the response addresses the question. Both are commonly assessed with an LLM judge given the question, the context, and the answer, since neither can be computed by string comparison.

Routing accuracy is specific to systems with a decision step. It measures how often the chosen pattern matches the pattern a knowledgeable human would choose for that task. It is worth measuring separately because a routing error causes a whole run to be wrong in a way that no downstream metric attributes correctly — the chosen pattern may execute flawlessly and still be the wrong pattern.

## Operational metrics

Quality metrics alone are insufficient, because a workflow that is marginally better and five times more expensive may not be worth deploying. Latency should be reported at the median and at the ninety-fifth percentile, since tail latency determines the perceived responsiveness of an interactive tool. Cost should be reported per request in tokens and in currency, broken down by node where possible so the expensive steps are visible.

Call count per request is a useful proxy for both cost and failure surface, and is worth tracking directly. Failure rate should distinguish hard failures, where the run produced nothing, from soft failures, where it produced something unusable — the latter are more common and more damaging because they are invisible unless deliberately measured.

## LLM-as-judge and its limitations

Using a language model to score outputs makes evaluation cheap enough to run continuously, which is its decisive advantage. A judge given a clear rubric, the question, the context, and the answer can produce a per-criterion score with reasonable agreement with human raters on many tasks.

The limitations are systematic and must be managed. Judges exhibit position bias, favouring whichever response appears first in a pairwise comparison, which is mitigated by evaluating both orderings and averaging. They exhibit verbosity bias, rating longer answers more favourably regardless of substance. They tend to favour outputs from the same model family. And a judge cannot detect an error it would itself make, which means an LLM judge systematically under-reports the failure classes that matter most. Periodic human review of a sample is the only reliable correction.

## Ablation as the discipline behind "start simple"

The only way to justify a workflow's complexity is ablation: run the same evaluation set against progressively simpler versions and compare. Measure a single prompt, then a single prompt with retrieval, then the full workflow. If the full workflow does not beat the single grounded prompt by a margin that matters, the complexity is not earned and should be removed.

This discipline is what converts the "start simple" mandate from a slogan into an engineering practice. It also frequently produces the uncomfortable finding that most of the gain came from retrieval rather than from orchestration — which is worth knowing, because retrieval is far cheaper than a multi-call workflow.

## Exam-style questions

**Q: Why can most agentic system outputs not be scored by exact match?**
A: Because they are open-ended text with many acceptable forms, so a correct answer may share little surface form with a reference. Evaluation must instead use reference-based similarity, rubric scoring by a model judge, human review, or task-specific programmatic checks.

**Q: Which single retrieval metric matters most, and why?**
A: Recall at k, because a relevant passage that is never retrieved cannot possibly inform the answer. No amount of generation quality can compensate for evidence that was never supplied.

**Q: Why should routing accuracy be measured separately from answer quality?**
A: Because a routing error makes an entire run wrong in a way downstream metrics misattribute: the selected pattern may execute perfectly while still being the wrong pattern for the task. Measuring it separately localises the fault to the decision step.

**Q: Name four biases of LLM-as-judge evaluation and the fundamental limitation.**
A: Position bias favouring the first response, verbosity bias favouring longer answers, family bias favouring outputs from the same model, and leniency on borderline cases. The fundamental limitation is that a judge cannot detect an error it would itself make, so it systematically under-reports the most important failure classes; periodic human review of a sample is the only reliable correction.

**Q: Define ablation in this context and explain why it is the discipline behind "start simple".**
A: Ablation runs the same evaluation set against progressively simpler versions of the system — single prompt, prompt with retrieval, full workflow — and compares results. It operationalises "start simple" by requiring each added layer of complexity to demonstrate a margin of improvement that matters, and it often reveals that most of the gain came from retrieval rather than orchestration.
