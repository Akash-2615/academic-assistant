# The Agentic RAG Loop

## Definition

Agentic RAG adds decision-making and self-correction to the retrieval pipeline. Where naive RAG always retrieves a fixed number of chunks for the raw query and uses whatever comes back, agentic RAG decides whether to retrieve at all, improves the query before searching, judges whether the results are actually relevant, retries with a different formulation when they are not, and falls back to general knowledge when retrieval genuinely cannot help.

The core idea is that retrieval is a tool whose use and outcome should be reasoned about rather than assumed. Each added step corresponds to a specific failure mode of naive RAG: the retrieval decision prevents pointless searches, query rewriting addresses vocabulary mismatch, relevance grading catches wrong-evidence answers, and the fallback prevents the system from grounding an answer in noise.

## The six stages implemented in this project

The agentic RAG subgraph in this project runs six stages in order. **Decide retrieval** determines whether the question needs documents at all; questions requiring no external facts skip retrieval entirely. **Rewrite query** converts a conversational question into a search-optimised query by stripping filler and formatting instructions while keeping topic words, key terms, and named entities. **Retrieve** performs vector similarity search against the Qdrant collection, optionally scoped to selected files or a folder.

**Grade documents** judges whether the retrieved passages are genuinely relevant to the question rather than merely lexically similar. **Build context** formats the accepted passages into the prompt for the pattern that follows. **Fallback to general knowledge** engages when no relevant passages survive grading, producing an answer from the model's own knowledge and labelling it as ungrounded so the user is not misled.

Between grading and generation sits a conditional edge implementing the retry. If grading finds the retrieved passages weak, the graph loops back to rewrite the query differently and retrieves once more. This retry is capped at exactly one additional attempt, because each retry costs a rewrite call, a search, and another grading call, and the marginal benefit of a third formulation is small.

## Why decide whether to retrieve

Retrieving unconditionally is both wasteful and harmful. Many questions need no documents: arithmetic, rewriting a sentence, general definitional questions well covered by the model's training, or requests about the conversation itself. Searching a library of lecture notes for such a question returns the least-irrelevant chunks available, which is not the same as relevant, and injecting them adds noise that can measurably degrade the answer.

The retrieval decision is therefore a cheap gate that protects answer quality as well as cost. In this project the decision node also records its reasoning, so the interface can show the student that retrieval was deliberately skipped rather than having silently failed — an important distinction when debugging why an answer was not grounded.

## Why rewrite the query

Users ask questions in conversational language that is poorly suited to similarity search. A question such as "hey, can you help me understand what my professor meant about the transport layer thing?" contains a great deal of text irrelevant to retrieval and relatively little of the topical vocabulary that would match the source document. Embedding the raw question dilutes the signal.

Query rewriting strips conversational scaffolding and formatting instructions while preserving topic words, technical terms, and named entities — the tokens that actually appear in the source material. The rewritten query for the example above would be approximately "transport layer", which retrieves far more precisely. Rewriting also serves the retry: a second, differently phrased query gives the retriever another chance when the first formulation failed.

## Why grade relevance

Vector similarity returns the nearest chunks in embedding space, but nearest is not the same as relevant. If a corpus contains nothing about a question, similarity search still returns its top k results with respectable-looking scores, because the metric is relative to what exists rather than absolute. A system that treats any returned chunk as evidence will therefore ground answers in unrelated material.

Relevance grading interposes a judgement between retrieval and generation, asking explicitly whether these passages contain information that helps answer this question. Passages that fail are discarded. If none survive, the system knows that its corpus does not cover the question and can fall back honestly rather than fabricating a grounded-looking answer. This single step is the largest quality difference between naive and agentic RAG.

## Cost of the agentic approach

Agentic RAG is more expensive than naive RAG, and the trade should be understood explicitly. Naive RAG costs one embedding of the query plus the generation call. Agentic RAG adds a decision call, a rewrite call, and a grading call, plus a second rewrite, retrieval, and grading when the retry fires. In the worst case this roughly triples the number of auxiliary calls before generation begins.

The justification is that these auxiliary calls are typically short and can use a cheap model, whereas the failure they prevent — a confidently wrong answer grounded in irrelevant passages — is expensive in a study tool where the student may not know enough to detect the error. Cost can be reduced by using a small model for the decision and grading steps while reserving the strong model for generation.

## Integration with the workflow patterns

In this project the agentic RAG subgraph is not a separate mode but a shared entry stage fused into every pattern. Each of the six pattern graphs begins with the same RAG entry node, so grounding happens once at the start and the retrieved context is then available to every subsequent node of whichever pattern runs. A short-circuit prevents duplicate retrieval when the context was already established upstream, which matters for Auto-Route where a decision step precedes the pattern.

This design means retrieval runs exactly once per user request regardless of how many LLM calls the chosen pattern makes. A Voting run with three voters and an aggregation step still performs a single retrieval, and all four calls see the same grounding passages, which keeps the voters comparable and the cost predictable.

## Exam-style questions

**Q: Name the six stages of the agentic RAG loop and the failure mode each addresses.**
A: Deciding whether to retrieve prevents pointless searches that inject noise; query rewriting addresses vocabulary mismatch between conversational questions and source text; retrieval performs the similarity search; relevance grading catches passages that are similar but not useful; context building formats accepted passages; and the general-knowledge fallback prevents grounding an answer in noise when nothing relevant exists.

**Q: Why is relevance grading the most important agentic addition?**
A: Because vector similarity is relative rather than absolute, a corpus containing nothing relevant still returns its nearest chunks with plausible scores. Without grading, the system grounds answers in unrelated material and presents them with citations that lend false credibility.

**Q: Why is the retry capped at one additional attempt?**
A: Because each retry costs a rewrite call, a retrieval, and another grading call, while the marginal probability that a third phrasing succeeds where two failed is small. The cap bounds cost and latency at the point where returns diminish.

**Q: How does this project avoid retrieving separately for every LLM call in a pattern?**
A: The agentic RAG subgraph runs once as a shared entry node at the start of every pattern graph, and a short-circuit skips it when grounding was already established upstream. The retrieved context is then reused by every subsequent node, so one user request performs exactly one retrieval regardless of pattern.
