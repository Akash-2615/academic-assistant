# Embeddings and Vector Search

## What an embedding is

An embedding is a dense vector of real numbers that represents the semantic content of a piece of text in a fixed-dimensional space. An embedding model is trained so that texts with similar meaning map to nearby points, which allows meaning to be compared by geometry. The model used in this project, `sentence-transformers/all-MiniLM-L6-v2`, produces vectors of three hundred and eighty-four dimensions.

The crucial property of embeddings is that they capture semantic rather than lexical similarity. The phrases "reliable ordered delivery of bytes" and "TCP guarantees packets arrive in sequence" share almost no words, yet their embeddings are close because they mean nearly the same thing. Keyword search would miss the connection entirely, which is why embeddings underpin modern retrieval.

## Similarity metrics

Cosine similarity measures the angle between two vectors, ignoring their magnitudes, and is the standard choice for text embeddings. It ranges from minus one for opposite meanings through zero for unrelated content to one for identical direction. Magnitude in text embeddings often reflects incidental properties such as passage length, so ignoring it is desirable.

Euclidean distance measures straight-line separation and is sensitive to magnitude, which makes it less suitable for text unless vectors are normalised. The dot product combines angle and magnitude and is equivalent to cosine similarity when all vectors are unit-normalised, which many embedding models guarantee. This project configures its Qdrant collection with cosine distance, so higher scores mean more similar.

An important practical caution is that similarity scores are relative, not absolute. A score of 0.65 does not mean the passage is sixty-five percent correct; it means this passage is the closest available in this particular corpus. A query about a topic entirely absent from the library will still return its nearest chunks with non-trivial scores, which is exactly why relevance grading is necessary rather than a simple score threshold.

## Approximate nearest neighbour search

Comparing a query vector against every stored vector — exhaustive or flat search — gives exact results but costs time linear in the collection size, which becomes prohibitive at scale. Approximate nearest neighbour algorithms trade a small amount of recall for large speed gains, and are what production vector databases use.

HNSW, or Hierarchical Navigable Small World, is the most widely deployed approach and is the algorithm Qdrant uses by default. It builds a layered proximity graph in which upper layers contain few nodes with long-range links and lower layers contain all nodes with short-range links. A search descends from the sparse top layer, taking large jumps toward the query region, then refines within the dense lower layers. This yields approximately logarithmic search time.

HNSW exposes a characteristic set of tuning parameters. The parameter controlling how many neighbours each node keeps trades index size and build time against recall. The parameter controlling how wide the search beam is at query time trades latency against recall directly, and can be adjusted per query. Because the search is approximate, a relevant passage can occasionally be missed even when it exists, which is a further reason not to treat retrieval as infallible.

## Local versus API embeddings

Embeddings can be produced by a hosted API or by a model running locally. API embeddings such as OpenAI's require a key and a network round trip per batch, and cost money per token, but need no local compute. Local embeddings run on the user's machine with no key, no per-token cost, and no data leaving the device, at the price of local CPU time and an initial model download.

This project uses local embeddings via FastEmbed for a specific architectural reason: neither Anthropic nor Groq offers an embeddings API, so an API-based approach would force an OpenAI dependency even for users who selected a different chat provider. Local embeddings decouple retrieval from the chat provider entirely, so the document library works identically whichever model answers the question, and works even with no API key configured at all.

FastEmbed runs the model through ONNX Runtime rather than PyTorch, which keeps the dependency footprint small and startup fast. The model is downloaded once on first use and cached thereafter, which is why the first upload in a fresh installation is noticeably slower than subsequent ones.

## Consequences of changing the embedding model

Vectors produced by different embedding models are not comparable, because each model defines its own space with its own geometry and often its own dimensionality. Changing the embedding model therefore invalidates every stored vector: old vectors cannot be meaningfully compared against new query vectors, and if the dimensionality differs the database will reject the query outright.

The correct response to an embedding model change is to re-embed the entire corpus. This project handles the situation by retaining the original uploaded files and detecting at startup when the catalog lists documents that the vector store does not contain, then re-embedding them automatically. This makes a backend or model change self-healing rather than silently degrading retrieval to nothing.

## Exam-style questions

**Q: Define an embedding and state the property that makes it useful for retrieval.**
A: An embedding is a dense fixed-dimensional vector representing the semantic content of text, produced by a model trained so that similar meanings map to nearby points. Its useful property is that it captures semantic rather than lexical similarity, so passages with no shared vocabulary can still be recognised as related.

**Q: Why is cosine similarity preferred over Euclidean distance for text embeddings?**
A: Cosine similarity measures only the angle between vectors and ignores magnitude, which in text embeddings often reflects incidental properties such as passage length. Euclidean distance is magnitude-sensitive and therefore conflates length with meaning unless vectors are normalised.

**Q: Explain why a similarity score of 0.65 cannot be interpreted as an absolute measure of relevance.**
A: Because similarity is relative to the contents of the corpus. The search returns the closest available chunks, so a query on a topic entirely absent from the library still yields non-trivial scores. This is why relevance grading is required rather than a fixed score threshold.

**Q: Describe how HNSW achieves fast approximate search and name the resulting caveat.**
A: HNSW builds a layered proximity graph where sparse upper layers have long-range links and dense lower layers have short-range links; a search takes large jumps at the top then refines below, giving roughly logarithmic time. The caveat is that the search is approximate, so a relevant passage can occasionally be missed even though it is present.

**Q: Why does this project use local embeddings, and what happens if the embedding model changes?**
A: Because neither Anthropic nor Groq provides an embeddings API, local embeddings avoid forcing an OpenAI dependency and let retrieval work with any chat provider or none. Changing the embedding model invalidates all stored vectors, so the corpus must be re-embedded; this project detects the mismatch at startup and re-embeds from the retained original files.
