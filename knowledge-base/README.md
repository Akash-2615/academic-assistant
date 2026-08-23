# Knowledge Base — Sample Corpus for the Document Library

Study notes covering the subject matter of this exercise: the six agentic
workflow patterns, the decision framework, agentic RAG, and the engineering
around them. Upload these into the app's document library and the assistant
answers from them instead of from general knowledge — so retrieval is
demonstrable with questions you already know the answers to.

## Contents

| Folder | Files | Covers |
| --- | --- | --- |
| `01-Foundations` | 3 | Workflows vs autonomous agents, when an agentic system is justified, prompting and context engineering |
| `02-Workflow-Patterns` | 7 | All six patterns in depth, plus the decision framework and routing rulebook |
| `03-Agentic-RAG` | 5 | RAG fundamentals, the agentic loop, embeddings and vector search, chunking, grounding and hallucination |
| `04-Engineering` | 3 | LangGraph state machines, vector databases and Qdrant, evaluating agentic systems |

Eighteen files in total. Every one follows the same structure: definition, when
to use it, when not to, mechanics, failure modes, a worked academic example, and
exam-style questions with answers. Together they ingest to roughly 200 chunks,
so the collection is large enough for retrieval quality to be meaningful.

## Uploading

Run the backend, then from the project root:

```bash
./knowledge-base/upload.sh
```

The script walks the folders and uploads each `.md` file with its folder path
preserved, so the library tree mirrors the layout above. Pass a different base
URL as the first argument if the backend is not on port 8000:

```bash
./knowledge-base/upload.sh http://localhost:8013
```

To upload by hand instead, open **Library** in the app, type a folder path such
as `02-Workflow-Patterns`, and pick the file. Re-running the script adds a
second copy of each file rather than replacing the first, so delete the old
folders in the Library tab before re-uploading.

## Questions that demonstrate retrieval

Ask these in any tab and check the passages panel to confirm the answer is
grounded in these notes rather than invented:

- What discriminates rule R1 from rule R2 in the routing rulebook?
- Why is retrieving irrelevant passages worse than retrieving nothing at all?
- Distinguish Sectioning from Voting.
- What is the node-name collision constraint in LangGraph?
- Why can't a document id plus chunk index be used as a Qdrant point id?
- Explain the lost-in-the-middle effect and what it means for RAG.

The first and last are useful checks because the answers are specific to these
notes and to this codebase, so a grounded answer is clearly distinguishable
from a plausible general-knowledge guess.

## Why these notes are written the way they are

The prose is shaped by how the ingestion pipeline works, which is itself
covered in `03-Agentic-RAG/chunking-strategies.md`:

- **Paragraphs name their own subject.** Retrieved chunks arrive stripped of
  their headings, so a paragraph starting "This pattern is used when…" would be
  ambiguous in isolation.
- **Paragraphs stay under 900 characters**, the configured chunk size, so the
  recursive splitter keeps each one whole instead of cutting mid-argument.
- **Exam-style questions are included in the text**, giving the retriever
  phrasings that closely match what a student actually types.
- **Tables are avoided in the body.** A split table loses its header row, and
  its meaning lives in a layout the embedding model cannot see.
