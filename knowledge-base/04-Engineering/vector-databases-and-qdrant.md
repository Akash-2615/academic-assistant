# Vector Databases and Qdrant

## What a vector database provides

A vector database stores high-dimensional vectors together with associated payloads and supports fast approximate nearest-neighbour search over them. It differs from a conventional database in its primary access pattern: instead of looking up rows by exact key or scanning with predicates, it answers the question "which stored vectors are most similar to this query vector". Everything else it provides — payload storage, filtering, persistence — exists to support that operation.

Four capabilities distinguish a real vector database from an in-memory array of vectors with a similarity loop. It indexes vectors for sub-linear search, typically with HNSW. It stores a payload alongside each vector so results carry metadata such as the source filename. It supports filtering so a search can be restricted to a subset of the collection. And it persists to disk so the index survives a restart.

## Key concepts in Qdrant

A **collection** is a named set of points sharing a vector configuration — a fixed dimensionality and a fixed distance metric. Because dimensionality is fixed at creation, a collection is bound to a particular embedding model, which is why changing the embedding model requires recreating the collection. This project uses one collection configured for three hundred and eighty-four dimensions with cosine distance.

A **point** is the unit of storage: an identifier, a vector, and a payload. Qdrant requires point identifiers to be either unsigned integers or UUIDs, so arbitrary strings such as a document identifier concatenated with a chunk index cannot be used directly. This project derives a deterministic UUID from the document identifier and chunk index, which means the same chunk always maps to the same point identifier and re-ingesting a document overwrites rather than duplicates.

A **payload** is arbitrary JSON attached to a point, used both to return metadata with results and to filter searches. In this project each payload carries the chunk text plus the document identifier, filename, folder, and chunk index. The LangChain integration nests metadata under a `metadata` key, so filter expressions must address fields by their full path such as `metadata.doc_id` rather than by the bare field name — a detail that causes silent filter failures when overlooked.

## Filtering and scoped retrieval

Filtering restricts a search to points whose payload satisfies a condition, which is what makes per-document and per-folder scoping possible. A match-any condition on the document identifier restricts retrieval to a set of selected files, so a student can ask a question against one specific set of notes rather than their whole library.

Not all filter types are equally available. Qdrant's full-text match condition requires an explicit text index on the field, and using it without one raises an error. This project therefore implements folder scoping — which is a prefix match, since a parent folder should include its children — by over-fetching results and applying the prefix test in application code, rather than by a text filter. This is a useful general lesson: a filter that looks natural in the query language may carry an index prerequisite.

Filter-based deletion is more robust than deletion by identifier. Deleting a document by constructing the identifiers of its chunks depends on the recorded chunk count being exactly right; deleting by a filter on the document identifier removes whatever is actually there. This project uses the filter approach so that a mismatch between the catalog and the store cannot leave orphaned vectors behind.

## Deployment modes

Qdrant can run as a server, accessed over HTTP or gRPC, which is the appropriate choice for multi-process or multi-machine deployments. It can also run embedded, reading and writing a local directory from inside the application process, which requires no server, no container, and no network configuration. This project uses embedded mode against a local directory so the application runs with a single command.

Embedded mode has one significant constraint: it takes an exclusive lock on its storage directory, so exactly one process may access it at a time. Attempting to open the same directory from a second process fails. This matters in development, since a reloading development server and a separate script both touching the store will conflict, and it is the principal reason to move to server mode as soon as more than one process needs access. Switching is a one-line change from a path-based client to a URL-based one.

## Comparing vector stores

Qdrant is written in Rust, offers rich payload filtering, and supports both embedded and server deployment, which makes it a strong default for projects that must start simple and scale later. Chroma is optimised for local developer experience and is very easy to start with, but has historically been less capable at complex filtering and less oriented toward large-scale production. FAISS is a library rather than a database, providing excellent index implementations with no payload storage, persistence layer, or filtering, so any metadata handling must be built around it. Hosted services such as Pinecone remove operational work entirely at the cost of a network dependency, per-usage pricing, and sending data off the machine.

The selection criteria that usually matter are whether an embedded mode exists, how expressive the filtering is, whether payloads are stored natively, and how the system behaves as the collection grows. For a student project the first of these dominates, since an embedded store removes all infrastructure setup; for production the others become decisive.

## Operational considerations

Collection dimensionality and metric must match the embedding model, and a mismatch produces either an outright rejection or silently meaningless scores. Vectors should be re-embedded whenever the model changes, which requires retaining the original documents rather than only their vectors — a practice this project follows so that a model or backend change can be repaired automatically.

Inspecting the store is worth building deliberately rather than treating the database as opaque. Reading the collection configuration, scrolling stored points with their payloads, and viewing the actual vectors makes retrieval behaviour debuggable: a retrieval that returns nothing is diagnosed very differently depending on whether the collection is empty, the filter excluded everything, or the scores were simply low.

## Exam-style questions

**Q: What four capabilities distinguish a vector database from an array of vectors with a similarity loop?**
A: Sub-linear approximate nearest-neighbour indexing, typically HNSW; payload storage alongside each vector for metadata; filtering so searches can be scoped to a subset; and disk persistence so the index survives restarts.

**Q: Why is a Qdrant collection bound to a particular embedding model?**
A: Because dimensionality and distance metric are fixed when the collection is created, and vectors from a different model have different dimensionality or different geometry. Changing embedding models therefore requires recreating the collection and re-embedding the corpus.

**Q: Why can a document identifier plus chunk index not be used directly as a Qdrant point identifier, and what is the workaround?**
A: Qdrant requires point identifiers to be unsigned integers or UUIDs, so an arbitrary composite string is invalid. The workaround is to derive a deterministic UUID from the document identifier and chunk index, which also makes re-ingestion overwrite rather than duplicate.

**Q: Why is deletion by payload filter preferable to deletion by identifier?**
A: Deleting by constructed identifiers relies on the recorded chunk count being exactly correct, whereas a filter on the document identifier removes whatever vectors are actually present. The filter approach therefore cannot leave orphaned vectors when the catalog and store disagree.

**Q: State the principal constraint of embedded mode and when you would move to server mode.**
A: Embedded mode takes an exclusive lock on its storage directory, so only one process may access it at a time. Move to server mode as soon as multiple processes or machines need concurrent access; the change is a one-line swap from a path-based to a URL-based client.
