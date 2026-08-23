# Chunking Strategies

## Why chunking is necessary

Chunking is the splitting of a document into smaller passages before embedding. It is necessary for three independent reasons. Embedding models have a maximum input length and truncate silently beyond it, so a long document embedded whole would lose most of its content. A single vector representing an entire document averages away the specific detail that makes retrieval useful. And retrieved passages consume context window, so returning whole documents wastes budget on irrelevant material.

The central tension in chunking is between coherence and specificity. Large chunks preserve context and are easier to understand in isolation, but their embeddings are diluted averages that match queries less precisely. Small chunks produce sharp, specific embeddings that match well, but may be unintelligible without surrounding context. Every chunking decision is a position on this trade-off.

## Fixed-size chunking

The simplest strategy splits text every N characters or tokens regardless of content. It is trivial to implement and gives predictable chunk sizes, which makes context budgeting easy. Its serious weakness is that boundaries fall arbitrarily, frequently mid-sentence or mid-argument, producing chunks that begin and end incoherently and embed poorly.

Overlap is the standard mitigation. By repeating a fixed number of characters from the end of each chunk at the start of the next, a sentence split across a boundary appears intact in at least one chunk. Overlap increases storage and introduces near-duplicate retrievals, but the reliability gain generally justifies the cost.

## Recursive character splitting

Recursive character splitting is the strategy used in this project and the sensible default for most text. It attempts to split on a prioritised list of separators, falling back to the next only when a chunk still exceeds the target size. The list used here is paragraph breaks, then single newlines, then sentence boundaries, then spaces, then individual characters.

The effect is that the splitter respects document structure whenever it can. A document made of short paragraphs is split at paragraph boundaries, producing semantically coherent chunks. Only a paragraph that is itself longer than the target size gets split internally, and even then the split prefers a sentence boundary over an arbitrary character position. This yields most of the coherence of semantic chunking at almost none of the cost.

This project configures a chunk size of nine hundred characters with an overlap of one hundred and fifty characters. Nine hundred characters is roughly a substantial paragraph, large enough to carry a complete idea and small enough that its embedding remains specific. The overlap of one sixth of the chunk size preserves continuity across boundaries without excessive duplication.

## Structural and semantic chunking

Structural chunking splits on document markup — Markdown headings, HTML sections, or slide boundaries — so each chunk corresponds to an authored unit. This works extremely well on well-structured documents such as lecture notes with clear headings, and poorly on unstructured prose or badly formatted PDFs where the markup is absent or unreliable.

Semantic chunking computes embeddings for individual sentences and places boundaries where consecutive sentences become dissimilar, so chunks correspond to topic shifts rather than to formatting. It produces the most coherent chunks of any strategy, but requires embedding every sentence during ingestion, which makes it considerably more expensive, and it is sensitive to the similarity threshold chosen.

## Writing documents that chunk well

Because chunks are retrieved and read in isolation, the way source documents are written strongly affects retrieval quality — a point often overlooked. A retrieved chunk arrives without its heading, so a paragraph beginning "This pattern is used when..." is ambiguous once separated from the heading that named the pattern. Writing each paragraph to name its own subject explicitly makes every chunk self-contained and dramatically improves both matching and answer quality.

Two further practices help. Keeping paragraphs under the chunk size ensures each is preserved whole by a recursive splitter. And including likely question phrasings in the text, for instance as explicit question-and-answer pairs, gives the retriever lexical and semantic anchors that closely match what a student will actually type. These notes are deliberately written according to all three practices.

Tables and dense formatting chunk poorly and should be used sparingly in a RAG corpus. A table split across a boundary loses its header row, leaving the remaining cells uninterpretable, and even an intact table embeds weakly because its meaning lies in a layout that the embedding model does not perceive. Prose stating the same relationships explicitly retrieves far better.

## Choosing parameters

Chunk size should be chosen from the granularity of the questions expected. Precise factual questions favour smaller chunks of perhaps three to five hundred characters, since the answer occupies a sentence or two and a tight chunk matches it sharply. Conceptual questions requiring explanation favour larger chunks of eight hundred to fifteen hundred characters, because the answer needs surrounding argument to make sense.

Overlap is conventionally set to ten to twenty percent of chunk size. Too little overlap risks splitting key statements across boundaries so that neither chunk contains the complete claim; too much inflates the index and causes multiple near-identical chunks to occupy the top results, crowding out genuinely different material. The one hundred and fifty character overlap on nine hundred character chunks used here sits at the upper end of the conventional range, favouring reliability.

## Exam-style questions

**Q: State three reasons chunking is necessary.**
A: Embedding models have a maximum input length and silently truncate beyond it; a single vector for a whole document averages away the specific detail retrieval depends on; and retrieved text consumes context window, so returning whole documents wastes budget on irrelevant material.

**Q: Describe the central trade-off in choosing chunk size.**
A: Larger chunks preserve context and are comprehensible in isolation but produce diluted embeddings that match queries less precisely. Smaller chunks produce sharp, specific embeddings but may be unintelligible without surrounding context. Every chunk size is a position on this coherence-versus-specificity trade-off.

**Q: Explain how recursive character splitting works and why it is a good default.**
A: It tries a prioritised list of separators — paragraph breaks, then newlines, then sentence boundaries, then spaces, then characters — descending the list only when a chunk still exceeds the target size. It is a good default because it respects document structure whenever possible, achieving most of the coherence of semantic chunking at negligible extra cost.

**Q: How should documents be written to retrieve well, and why?**
A: Each paragraph should name its own subject explicitly rather than relying on headings, because retrieved chunks arrive stripped of their headings and must stand alone. Paragraphs should stay under the chunk size so the splitter preserves them whole, and likely question phrasings should appear in the text to give the retriever close matches. Tables should be avoided, since a split table loses its header row and its meaning lies in layout the embedder cannot perceive.

**Q: What are the consequences of setting overlap too low or too high?**
A: Too low, and a key statement may be split across a boundary so neither chunk contains the complete claim. Too high, and the index inflates while multiple near-identical chunks crowd the top results, displacing genuinely different material.
