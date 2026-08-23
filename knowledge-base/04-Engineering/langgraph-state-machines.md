# LangGraph and State Machines

## Why a graph framework

LangGraph models an LLM application as a state machine: a set of nodes that transform a shared state object, connected by edges that determine execution order. This is a natural fit for agentic workflows, because every one of the six patterns is fundamentally a control-flow graph — a chain is a line, routing is a branch, parallelisation is a fan-out and fan-in, and the evaluator loop is a cycle.

The alternative is orchestrating calls with ordinary imperative code, which works but loses several properties. A graph makes the control flow declarative and therefore inspectable, so the structure can be visualised and reasoned about separately from the node logic. It provides a uniform place to attach streaming, checkpointing, and error handling. And it makes cycles a first-class construct rather than a hand-rolled while loop, which matters for the Evaluator-Optimizer pattern and the RAG retry.

## Core concepts

A **state** is a typed dictionary, declared in this project as a `TypedDict`, holding everything the graph needs. Nodes receive the current state and return a partial update, which LangGraph merges in rather than requiring the node to reconstruct the whole object. This partial-update convention is what allows parallel nodes to write different keys of the same state without conflicting.

A **node** is a function, usually asynchronous, that takes the state and returns a dictionary of updates. Nodes are where the LLM calls, retrieval, and parsing happen. An **edge** connects nodes; a plain edge always fires, while a **conditional edge** invokes a routing function that inspects the state and returns the name of the next node, which is how branching and looping are expressed. The special `START` and `END` markers denote graph entry and exit.

**Compilation** turns the graph definition into an executable object. A compiled graph is immutable and reusable, so this project compiles each pattern graph once at import time and reuses it across requests rather than rebuilding per call. Compilation is also where LangGraph validates the graph, catching problems such as unreachable nodes or a node name colliding with a state key.

## State design and the node-name collision constraint

LangGraph forbids a node from sharing a name with a state key, because the two occupy the same namespace internally. This is an easy constraint to violate accidentally: a natural design has a node called `summary` that writes a state key called `summary`, which fails at compile time. The remedy is to name state keys and nodes distinctly, which is why this project's chaining state uses keys `key_points` and `practice_questions` while the corresponding nodes are named differently.

A second design decision concerns state sharing across patterns. A single state class shared by all six patterns accumulates every key any pattern needs, which makes each pattern's actual data requirements unclear and increases the chance of a name collision. This project instead defines a `BaseState` holding the fields every pattern needs — the question, task, mode, retrieved passages, and final answer — and derives a specific state class per pattern for its own intermediate keys. This keeps each pattern's contract explicit.

## Expressing the six patterns as graphs

Prompt Chaining is a linear graph: each node connects by a plain edge to the next. Routing uses a classifier node followed by a conditional edge whose routing function returns the name of the specialist node to run, so exactly one branch executes. Sectioning and Voting both fan out, adding plain edges from one node to several which LangGraph then executes concurrently, and fan back in to a merge or aggregation node.

Orchestrator-Workers combines a planning node, a set of worker executions, and a synthesis node. Evaluator-Optimizer is the only inherently cyclic pattern: a conditional edge after the evaluator node either loops back to the generator or proceeds to the final node, with the routing function inspecting both the evaluator's verdict and the round count so the loop terminates on acceptance or exhaustion.

## Subgraphs and composition

A compiled graph can be used as a node inside another graph, which is what makes the agentic RAG subgraph reusable. This project compiles the RAG loop once and invokes it from a shared entry node that every pattern graph begins with, so the retrieval logic exists in exactly one place. Changing how grading works updates all six patterns simultaneously, which would not be true if each pattern implemented retrieval itself.

Composition raises the question of duplicate work. Because Auto-Route runs a decision step before dispatching to a pattern, and the pattern graph itself begins with the RAG entry node, retrieval could run twice for one request. This project prevents that with a short-circuit: the entry node returns immediately without retrieving if grounding is already present in the state. This is a general pattern worth remembering — a reusable subgraph should be idempotent with respect to work already done.

## Streaming and observability

Long-running graphs need to report progress, because a workflow making eight LLM calls would otherwise leave the user staring at a blank screen for many seconds. This project streams node-level events over Server-Sent Events, emitting a message when each node starts and another when it completes with its output, which lets the interface light up the corresponding graph node live.

The streaming contract is deliberately narrow: each event carries a node name, a status, an output, and a metadata object. Keeping the contract stable meant the entire backend could be rewritten from bespoke orchestration onto LangGraph without changing the frontend, which illustrates why a thin, well-defined interface between layers is worth designing carefully up front.

Token usage is captured from the model response metadata rather than estimated, since LangChain surfaces prompt and completion token counts on the returned message. Attaching these to the streamed events lets the interface display real cost per node, which makes the expense of each pattern concrete rather than theoretical.

## Robustness practices

Every node that parses model output should parse tolerantly. Models routinely wrap JSON in markdown fences or prepend a sentence of preamble, and a strict parser rejects output that is otherwise perfectly usable. A tolerant parser that strips fences and extracts the first balanced JSON object converts a large class of spurious failures into successes.

Every LLM-produced decision that controls program flow needs a deterministic fallback returning the same shape, so a malformed response degrades the decision quality rather than crashing the run. Every loop needs a cap enforced in code. And errors should be surfaced as a distinct event status rather than as a final answer, since presenting an error message in the position where the answer belongs misleads the user into thinking it is the result.

## Exam-style questions

**Q: What are the four core concepts of a LangGraph application?**
A: A state, which is a typed dictionary carrying everything the graph needs; nodes, which are functions transforming the state and returning partial updates; edges, which determine execution order and may be conditional on the state; and compilation, which validates the definition and produces a reusable executable graph.

**Q: Why do nodes return partial updates rather than a complete state?**
A: Because LangGraph merges the returned keys into the existing state, which lets concurrently executing nodes write different keys without conflicting and spares each node from reconstructing the entire object.

**Q: Explain the node-name collision constraint and how this project handles it.**
A: LangGraph forbids a node from sharing a name with a state key, since both occupy one internal namespace, so a `summary` node writing a `summary` key fails at compile time. This project names state keys distinctly from nodes, using keys such as `key_points` and `practice_questions`.

**Q: How does this project avoid retrieving twice when Auto-Route dispatches to a pattern?**
A: The shared RAG entry node short-circuits, returning immediately without retrieving when grounding is already present in the state. This makes the reusable subgraph idempotent with respect to work already performed upstream.

**Q: Why was the streaming event contract kept deliberately narrow?**
A: Because a thin, stable interface between backend and frontend allowed the entire orchestration layer to be rewritten onto LangGraph without any frontend change. Each event carries only a node name, status, output, and metadata object.
