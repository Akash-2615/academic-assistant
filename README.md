# Student Academic Assistant — Six Workflow Patterns, LangGraph + Agentic RAG

A full-stack prototype for **Exercise 5 (Lecture 9 — The Five Workflow Patterns)**.
It implements all **six** patterns named in the lecture's own "At a Glance" table —
Prompt Chaining, Routing, Parallelization (Sectioning), Parallelization (Voting),
Orchestrator–Workers, **and Evaluator–Optimizer** — as real **LangGraph state
machines**, running against a model provider you choose live in the UI: **OpenAI,
Anthropic, or Groq**. It also implements the lecture's **Decision Framework
(Section 3.2)** as an executable auto-router.

Two things make this more than six prompt scripts:

- **Every pattern is a LangGraph `StateGraph`** — real nodes, conditional edges,
  parallel fan-out via `Send`, and bounded loops — not `if`/`await` chains.
- **Agentic RAG is fused into every pattern.** Upload your notes and any of the
  six workflows will answer from them, with the agent deciding whether to
  retrieve, rewriting its own query, grading what came back, retrying once when
  the passages are weak, and falling back to general knowledge (and saying so)
  when the library has nothing relevant.

The front door is the **Auto-Route** tab: one box, one button. Type anything, and
a written routing rulebook decides which pattern should handle it, retrieval
grounds it, and the pattern runs — all in a single request, with the rule trail
and retrieval loop rendering live as it happens.

```
academic-assistant/
├── backend/
│   ├── app/
│   │   ├── graphs/         LangGraph state machines (RAG subgraph, 6 patterns, router)
│   │   ├── agents/         rulebook, decision classifier, vector store, extraction
│   │   ├── providers/      LangChain chat-model factory (OpenAI / Anthropic / Groq)
│   │   └── api/            FastAPI + SSE endpoints
│   └── smoke_test.py       offline end-to-end test of every graph (no API key needed)
└── frontend/               React (Vite) console UI
```

## What's implemented, mapped to the lecture

| # | Pattern | Graph module | Lecture concept demonstrated |
|---|---|---|---|
| 00 | **Auto-Route (one-shot)** | `graphs/router_graph.py` | Section 3.2's decision tree written out as a numbered rulebook and applied automatically: decide → retrieve → execute → optional combo, in a single request |
| — | **Agentic RAG** | `graphs/rag.py` | Retrieval as an agent decision, not a fixed preprocessing step: skip / rewrite / retrieve / grade / retry once / ground-or-fall-back |
| 1 | Prompt Chaining | `graphs/patterns/chaining.py` | Fixed linear graph, output→input handoff, **gate nodes** as programmatic checkpoints between LLM calls |
| 2 | Routing | `graphs/patterns/routing.py` | Classifier node plus a **conditional edge** into one specialist branch; unmatched classifications **escalate** to General, and the **raw classifier response is logged separately** from the answer, per the lecture's mitigation for "confident misrouting" |
| 3 | Parallelization — Sectioning | `graphs/patterns/sectioning.py` | LangGraph **`Send` fan-out** over independent sections in one superstep, merged by a dedicated aggregation node |
| 4 | Parallelization — Voting | `graphs/patterns/voting.py` | Three *structurally diverse* prompts (not duplicates) as parallel nodes, plus an aggregator that explains what it kept and changed |
| 5 | Orchestrator–Workers | `graphs/patterns/orchestrator.py` | The fan-out itself is built **at runtime** from the orchestrator's JSON plan (count and shape unknown ahead of time), **capped at 5 subtasks** as an over-planning guard |
| 6 | Evaluator–Optimizer | `graphs/patterns/evaluator.py` | Generator + **independently-prompted** evaluator in a **conditional-edge loop**; terminates on criteria met, **score-plateau convergence**, or a **hard iteration cap** — all three termination mechanisms named in the lecture |

Every pattern's UI panel also shows its **primary failure mode** from the lecture
directly under the task line (error propagation, confident misrouting, merge
incoherence, aggregation lies, orchestrator over-planning, evaluator collapse).

## Agentic RAG

Retrieval is a subgraph (`backend/app/graphs/rag.py`) that every pattern graph
starts with, so grounding is a property of the whole system rather than one tab.

```
decide_retrieval ──(library empty / RAG off)──────────────► fallback_general
        │
        └─► rewrite_query ─► retrieve ─► grade_documents ─► relevant?
                  ▲                                          │    │
                  └────────(nothing relevant, 1 retry)────────┘    │
                                                                   ▼
                                                            build_context
```

| Node | What it does |
|---|---|
| `decide_retrieval` | Skips retrieval entirely when the library is empty or the RAG toggle is off — no wasted embedding or LLM calls |
| `rewrite_query` | Turns a conversational prompt into a retrieval query (strips "help me with…", keeps the topic terms) |
| `retrieve` | Vector similarity search over Qdrant, optionally scoped to selected files or a folder |
| `grade_documents` | One LLM call judges each chunk's relevance and drops the noise, so near-miss neighbours don't pollute the context |
| retry edge | If nothing survives grading, the query is **broadened once** and retrieval runs again — a bounded loop, never unbounded |
| `build_context` / `fallback_general` | Grounds the answer in the surviving passages **and cites the filenames**, or answers from general knowledge and labels it as such |

Because grading can reject everything, the honest outcome is visible in the UI:
each run ends with either *"Answered from your documents — N retrieved passages"*
or *"Answered from general knowledge — no relevant passages in the library"*.

**Embeddings run locally.** Anthropic and Groq expose no embeddings API, so the
vector store uses FastEmbed (`sentence-transformers/all-MiniLM-L6-v2` via ONNX,
384 dimensions). Retrieval therefore needs no API key and works identically
whichever chat provider is selected. The model downloads once on first upload
and is cached.

**The vector store is Qdrant**, running in embedded mode against
`backend/data/qdrant` — no server or Docker to start. Embedded mode takes an
exclusive lock on that directory, so run only one backend process at a time
against it. Cosine distance over a single `academic_library` collection; each
point's payload carries `doc_id`, `filename`, `folder`, and `chunk_index`, which
is what makes file- and folder-scoped retrieval possible.

If the embedding model or vector backend ever changes, old vectors become
unreadable. Rather than silently retrieving nothing, the backend detects the
mismatch on startup and **re-embeds catalogued documents from the originals it
kept** in `backend/data/library`, so the library repairs itself instead of
needing a re-upload.

## The routing rule (what Auto-Route applies)

The pattern choice is not vibes — it is a written rule. It lives in one place,
`backend/app/agents/rulebook.py`, and is exported three ways from that single
definition so the copies can never drift apart:

1. it is rendered into the **system prompt** the decision model is given,
2. it is implemented as **executable Python** (`deterministic_route`) used as the
   fallback when the model's answer is unusable,
3. it is served over `GET /api/meta/rulebook` so the **UI lists the real rules**.

**Primary rules — evaluated in order, first match wins:**

| Rule | If | Then |
|---|---|---|
| R1 | Structure is *not* predictable in advance, but quality criteria are explicit enough to score automatically | Evaluator–Optimizer |
| R2 | Structure is *not* predictable, and criteria are too open-ended to automate | Orchestrator–Workers |
| R3 | Structure is predictable, but inputs are categorically distinct (one general prompt would compromise) | Routing |
| R4 | Predictable, one pass isn't enough, and the task needs *diverse perspectives* on the same input | Parallelization — Voting |
| R5 | Predictable, one pass isn't enough, and the task splits into *independent chunks* | Parallelization — Sectioning |
| R6 | Predictable, and a fixed ordered sequence of calls meets the requirement | Prompt Chaining |
| R7 | Nothing above fires decisively, or two rules tie | Prompt Chaining (*"start simple"*) |

**Combo rules — checked after a primary pattern is chosen:**

| Rule | If | Then |
|---|---|---|
| C0 | *Guard:* add no second pattern unless a rule below clearly fires — most tasks need exactly one | (no combo) |
| C1 | Routing was chosen, and the specialist path itself needs several ordered steps | Routing → Prompt Chaining |
| C2 | A first pass produces a draft, and the prompt states explicit criteria to refine against | Prompt Chaining → Evaluator–Optimizer |
| C3 | Sectioning was chosen, and the merged result still needs ordered post-processing | Sectioning → Prompt Chaining |

Because the fallback is real code rather than a hardcoded default, every run
reports the rule ids that fired and whether the **model** applied the rules or
the **deterministic fallback** did.

## Other features

- **Document library**: upload `.txt`, `.md`, `.csv`, `.json`, `.pdf`, or `.docx`
  into folders and browse them as a file tree. Files are chunked, embedded, and
  stored in Qdrant. Click files to scope retrieval to just those, or leave
  everything unselected to search the whole library.
- **Vector DB inspector**: the **Vector DB** button in the header shows the live
  Qdrant collection — engine, mode, point count, dimensions, distance metric,
  chunk settings — plus every stored chunk with a visual preview of its
  embedding, and a search box that runs a similarity query on its own so you can
  check retrieval without running a workflow.
- **Suggested questions**: every tab offers starter questions built from what you
  actually uploaded, scoped to the files you selected. Each one can reveal the
  passage retrieval returns for it, so the suggestion is provably answerable from
  your notes rather than a guess — click one to load it into the prompt. These are
  derived without an LLM call, so they appear instantly and need no API key.
- **Sample knowledge base**: `knowledge-base/` holds eighteen markdown study notes
  on this exercise's own syllabus. Run `./knowledge-base/upload.sh` to load them
  all, then ask "distinguish sectioning from voting" and watch it answer from the
  library. See `knowledge-base/README.md` for details.
- **Provider/model selector**: switch between OpenAI, Anthropic, and Groq per run.
- **Live SSE diagrams**: every node goes idle → active → done in real time as each
  LLM call starts and finishes, including the RAG loop's own nodes.
- **Token usage per node**: each completed node shows `in→out tok`, read from
  LangChain's `usage_metadata` — ties into the lecture's "token spend" discussion.
- **Run history**: the last 25 runs are kept in the browser (`localStorage`) and
  viewable via the **History** button — nothing is sent to the backend for this.

## 1. Backend setup

```bash
cd backend
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env
# open .env and paste in the API key(s) for whichever provider(s) you want to use —
# you only need one to run the app

uvicorn app.main:app --reload --port 8000
```

Backend runs at `http://localhost:8000`. Check `http://localhost:8000/api/health`
and `http://localhost:8000/api/meta/providers`.

To verify the graphs without spending any tokens:

```bash
python smoke_test.py
```

That runs all six pattern graphs, the RAG retry path, the general-knowledge
fallback, and a full Auto-Route combo against a stub model and a throwaway
vector store.

## 2. Frontend setup

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`. The dev server proxies `/api/*` to the backend (see
`vite.config.js`), so no extra configuration is needed.

## Docker (full stack)

Run the backend, frontend, and a persistent library/Qdrant volume with one command:

```bash
cp backend/.env.example backend/.env
# edit backend/.env — add at least one provider API key (e.g. GROQ_API_KEY)

docker compose up --build
```

Then open **http://localhost:5173**. Nginx serves the React app and proxies
`/api/*` to the FastAPI backend (including SSE streams for live diagrams).

| Service  | URL                         | Notes                                      |
|----------|-----------------------------|--------------------------------------------|
| Frontend | http://localhost:5173       | Production build via nginx                 |
| Backend  | http://localhost:8000       | Direct API access (optional)               |
| Data     | Docker volume `academic-assistant-data` | Uploaded docs + Qdrant vectors |

Useful commands:

```bash
docker compose up --build -d    # run in background
docker compose logs -f backend  # tail backend logs
docker compose down             # stop containers (data volume is kept)
docker compose down -v          # stop and delete the library volume
```

The backend image pre-downloads the local embedding model at build time, so the
first document upload is not delayed by a model fetch.

## 3. Using it

1. Pick a **Provider** and **Model** from the top bar.
2. Click **Library** in the header and upload some course notes into a folder —
   or load the eighteen sample notes in one go with
   `./knowledge-base/upload.sh`. (Skip this entirely and everything still works;
   answers just come from general knowledge instead, clearly labelled.) The
   **Vector DB** button shows the chunks and embeddings your upload produced.
3. Once the library has files, each tab offers **Suggested questions** built from
   them. Click one to load it into the prompt, or expand it to see the passage
   retrieval returns for that question.
4. Either:
   - Stay on **00 · Auto-Route**, describe any task in your own words, and hit
     **Answer this**. The rulebook picks the pattern, RAG grounds it, and the
     pattern runs — all in one shot. The **How it chooses** button explains the
     decision tree; or
   - Jump to a specific pattern tab (01–06), edit the sample input, and hit
     **Run pattern**. Each tab has the same **Use RAG** toggle and library scope.
5. Watch the diagram nodes light up live. Expand **Retrieved passages** to see
   exactly which chunks the answer was grounded in.

## Architecture notes

| Concern | Where it lives | Why |
|---|---|---|
| Talking to a specific LLM API | `backend/app/providers/factory.py` | `get_chat_model()` returns a LangChain `BaseChatModel`, so no graph node ever imports a vendor SDK; missing keys raise `ProviderError` for one consistent UI message |
| Agentic retrieval | `backend/app/graphs/rag.py` | One compiled subgraph reused by all six patterns and the router, so grounding behaviour can't diverge between tabs |
| The vector store | `backend/app/agents/rag_store.py` | `langchain-qdrant` + `RecursiveCharacterTextSplitter` + local FastEmbed embeddings, plus the catalog that powers the folder tree and the inspection helpers behind the Vector DB tab |
| The six workflow patterns | `backend/app/graphs/patterns/*` | One compiled `StateGraph` per pattern; each has its own state class because LangGraph reserves state keys against node names |
| Runtime dependencies in a graph | `RunnableConfig` `configurable` | The chat model, event bus, and retrieval options ride on the config rather than in state, so state stays plain data and one bus flows through nested subgraphs |
| The routing rule | `backend/app/agents/rulebook.py` | One definition, rendered into the prompt, executable as a fallback, and served to the UI |
| Decision Framework | `backend/app/agents/decision.py` | One classification call applying the rulebook, validated against the runnable pattern names, falling back to `deterministic_route` if the JSON is unusable |
| Pattern dispatch and combos | `backend/app/graphs/dispatch.py` | Name → compiled graph, plus `PrefixedBus` namespacing (`p1_`, `p2_`) so a combo's two phases don't collide in the event stream |
| Streaming node-by-node progress | `backend/app/agents/events.py` | An `EventBus` turns each graph step into a Server-Sent Event; the contract is `{node, status, output, meta}` |
| Which providers/models are on offer | `backend/app/config.py` (env vars) | Nothing hardcoded; model lists are editable via `.env` |
| Shared RAG UI | `frontend/src/components/RagPanel.jsx` | The scope controls, suggested questions, live retrieval lane, and passage list in one component, so each of the seven tabs adds one element rather than duplicating markup |
| Suggested questions | `backend/app/agents/suggestions.py` | Candidates come from the document's own text (author-written questions first, then headings, then recurring terms), and each is paired with the passage retrieval actually returns — so no LLM call and no API key is needed |
| Run history | `frontend/src/api/history.js` | Browser-local `localStorage`, no backend involvement |

## Extending it

- **Add a fourth provider**: add its key to `config.py` and `.env.example`, then
  one branch in `get_chat_model()` returning the matching LangChain chat class.
  No graph, workflow, or frontend changes needed.
- **Change what a pattern does**: edit its module in `backend/app/graphs/patterns/`.
  Remember that a node name may not equal a state key.
- **Tune retrieval**: `CHUNK_SIZE` / `CHUNK_OVERLAP` in `agents/rag_store.py`,
  `MAX_ATTEMPTS` and the grader prompt in `graphs/rag.py`.
- **Swap the embedding model**: `agents/embeddings.py` — update `EMBED_DIMENSIONS`
  to match. Existing vectors become invalid, but the startup rebuild will
  re-embed them from the stored originals.
- **Point at a Qdrant server** instead of embedded mode: swap the `QdrantClient`
  in `get_client()` for `QdrantClient(url=...)`. Nothing else changes.
- **Add a new combo path**: any two of the six patterns already chain in sequence
  — add a `C`-rule to `COMBO_RULES` in `agents/rulebook.py` to make the router
  suggest it.
- **Change the routing rule**: edit `RULES` / `COMBO_RULES` in
  `agents/rulebook.py`. The prompt, the deterministic fallback, and the rule list
  shown in the UI all update from that one edit.
