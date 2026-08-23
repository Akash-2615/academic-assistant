# Retrieval-Augmented Generation (RAG)

## Definition

Retrieval-Augmented Generation is the technique of retrieving relevant text from an external corpus at query time and placing it into the model's prompt, so that the model answers from supplied evidence rather than from parametric memory alone. A RAG system therefore has two components: a retriever that finds relevant passages, and a generator that produces an answer conditioned on those passages.

The motivation for RAG is that a language model's weights encode a fixed snapshot of general knowledge and contain nothing about a specific student's lecture notes, a particular institution's syllabus, or any document written after training. Retrieval supplies exactly that missing private and current information at the moment it is needed, without retraining the model.

## Why RAG rather than fine-tuning

RAG and fine-tuning solve different problems and are often wrongly treated as alternatives. Fine-tuning adjusts model weights and is appropriate for teaching a model a *behaviour*, such as a house style, an output format, or a domain-specific tone. RAG supplies *facts* at inference time and is appropriate when the knowledge changes, is private, or must be cited.

RAG has three decisive practical advantages for a knowledge task. Updating the corpus is as cheap as adding a file, whereas updating fine-tuned knowledge requires another training run. Retrieved passages provide citations, so an answer can be traced to its source, which fine-tuning cannot offer. And retrieval can be scoped per user or per query, so different students can be served from different document sets by the same model.

## The retrieval pipeline

Ingestion proceeds in four stages. Extraction converts a source file into plain text, handling the format-specific work of reading PDFs, DOCX files, CSVs, and Markdown. Chunking splits that text into passages small enough to be individually meaningful and to fit a context budget. Embedding converts each chunk into a dense numeric vector capturing its semantics. Indexing stores those vectors in a vector database that supports fast nearest-neighbour search.

Querying reverses the process. The user's question is embedded with the *same* model used for the documents, the vector database returns the nearest chunks by a similarity metric, and those chunks are formatted into the prompt as context with an instruction to answer from them. Using the same embedding model for queries and documents is not optional: vectors from different models occupy different spaces, and comparing across them produces meaningless similarity scores.

## Grounded answers versus general knowledge

A well-designed RAG system distinguishes clearly between answers grounded in retrieved documents and answers drawn from the model's general knowledge, and it tells the user which it produced. This distinction matters because the two have very different reliability profiles: a grounded answer can be verified against a cited passage, whereas a general-knowledge answer cannot be checked and may be confidently wrong.

This project implements exactly that distinction. When retrieval finds relevant passages the answer is marked as grounded and the source passages are displayed with their similarity scores and filenames. When retrieval finds nothing relevant, the system falls back to general knowledge and labels the answer accordingly, rather than pretending an empty context was sufficient or refusing to answer at all.

## Failure modes of naive RAG

Naive RAG retrieves a fixed number of chunks for the raw query and stuffs them into the prompt, which fails in several characteristic ways. Retrieval failure occurs when the relevant passage exists in the corpus but is not returned, usually because the query's wording differs from the document's wording. Context dilution occurs when too many marginally relevant chunks are included, burying the useful passage among noise and degrading the answer.

A subtler and more damaging failure is the retrieval of irrelevant passages that the model then dutifully uses, producing an answer that is grounded in the wrong evidence. This is worse than retrieving nothing, because the answer carries citations that lend it false credibility. Detecting and discarding irrelevant retrievals is precisely the problem that agentic RAG addresses through relevance grading.

Naive RAG also retrieves unconditionally, which wastes work and can actively harm answers on questions that need no documents at all. Asking "what is two plus two" or "rewrite this sentence more formally" does not benefit from a search over lecture notes, and injecting unrelated passages into such a prompt only adds noise.

## Evaluating a RAG system

RAG evaluation must separate retrieval quality from generation quality, because the two fail independently and the fixes differ. Retrieval is assessed with ranking measures: recall at k asks whether the relevant passage appears in the top k results, precision at k asks what fraction of the returned passages are relevant, and mean reciprocal rank rewards placing the correct passage near the top.

Generation given retrieval is assessed on faithfulness, meaning whether every claim in the answer is supported by the supplied passages, and on answer relevance, meaning whether the answer addresses the question asked. A system can retrieve perfectly and still generate an unfaithful answer, or retrieve poorly and still produce a plausible-sounding one, so reporting a single end-to-end score conceals which component needs work.

## Exam-style questions

**Q: Define RAG and state its two components.**
A: Retrieval-Augmented Generation retrieves relevant text from an external corpus at query time and places it in the model's prompt so the model answers from supplied evidence rather than parametric memory alone. Its two components are a retriever that finds relevant passages and a generator that answers conditioned on them.

**Q: When should you prefer RAG to fine-tuning, and why?**
A: Prefer RAG when the knowledge is private, changes over time, or must be cited, because updating the corpus costs only a file addition, retrieved passages provide traceable citations, and retrieval can be scoped per user or query. Fine-tuning is preferable for teaching behaviour such as style, format, or tone rather than facts.

**Q: Why must the same embedding model be used for documents and queries?**
A: Because different embedding models produce vectors in different spaces with no shared geometry, so similarity computed across models is meaningless. Query and document vectors must come from the same model for nearest-neighbour search to be valid.

**Q: Why is retrieving irrelevant passages worse than retrieving nothing?**
A: Because the model will use the irrelevant evidence to construct an answer, and that answer carries citations which lend it false credibility. An empty retrieval at least allows the system to fall back to general knowledge and label the answer as ungrounded.

**Q: Name the retrieval and generation metrics used to evaluate RAG separately.**
A: Retrieval is measured with recall at k, precision at k, and mean reciprocal rank. Generation is measured with faithfulness, whether every claim is supported by the retrieved passages, and answer relevance, whether the answer addresses the question. They must be reported separately because the components fail independently.
