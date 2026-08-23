# Pattern 2 — Routing

## Definition

Routing classifies an incoming input into one of several categories and then dispatches it to a specialised follow-up prompt dedicated to that category. It consists of two logical stages: a classifier that decides what kind of request has arrived, and a set of specialist handlers, exactly one of which executes. Routing is the pattern that lets a single entry point serve categorically different kinds of work without compromising on any of them.

The essential insight behind Routing is that separation of concerns improves quality. A prompt written specifically for solving numerical problems can be tuned with worked examples and step-by-step instructions that would be irrelevant or actively harmful in a prompt written for conceptual explanation. Attempting to serve both from one general prompt forces a compromise that degrades both.

## When to use it

Use Routing when the input could be any one of several distinct kinds of request, when each kind benefits from genuinely different handling, and when the categories can be reliably distinguished from the input alone. A student assistant that must handle conceptual questions, numerical problems, code debugging, and exam-strategy advice is a textbook case, because those four request types need different tone, structure, and worked-example style.

In this project's rulebook, Routing is selected by rule **R3**: the structure is predictable, but the inputs are categorically distinct, so a single general prompt would compromise on all of them. The signals the deterministic fallback looks for include phrases such as "any question", "any kind", "different types", "triage", "classify", and "categorise".

## When not to use it

Do not use Routing when all inputs are fundamentally the same kind of request, since the classification call then adds cost and a failure point without any benefit. Do not use it when categories overlap heavily, because misclassification becomes frequent and the specialist prompts start duplicating one another. Do not use it when the number of categories is very large, since maintaining dozens of specialist prompts becomes a serious engineering burden and a cheaper general prompt with retrieval often performs comparably.

## Mechanics and implementation

The classifier is normally a small, cheap LLM call constrained to emit one category label from a closed list, though a conventional classifier or even keyword rules can serve when the categories are lexically obvious. Constraining the output to a closed set matters, because a classifier that can emit arbitrary text will eventually emit something no handler exists for. The specialist handlers are independent prompts, each optimised for its own category.

Two safeguards are essential in practice. The first is a default route that catches inputs the classifier cannot confidently place, so an unexpected label never crashes the workflow. The second is validation of the classifier's output against the list of known categories before dispatch, falling back to the default when validation fails. Without these, an unusual input produces an unhandled state rather than a degraded but sensible answer.

In this project, Routing is implemented as a LangGraph `StateGraph` in which a `classify` node determines the category and a conditional edge dispatches to the matching `route_<category>` node. Only one specialist node executes per run, which is what distinguishes Routing from the parallelisation patterns where several branches run simultaneously.

## Routing versus the parallelisation patterns

A common confusion is between Routing and Parallelization, because both involve multiple branches. The distinction is how many branches execute. In Routing, the branches are alternatives and exactly one runs, selected by the classifier. In Parallelization, the branches are complements and all of them run, with their outputs combined afterwards. Routing therefore costs roughly two calls regardless of how many categories exist, while Parallelization costs one call per branch plus aggregation.

## Failure modes

The dominant failure mode is misclassification, which sends an input to the wrong specialist and produces a confidently wrong-shaped answer. Misclassification is particularly damaging because the specialist prompt will do its job competently on the wrong interpretation, so the output looks polished and is therefore harder to spot as incorrect than an obviously confused answer would be.

A second failure mode is category drift over time. As users send inputs the designer did not anticipate, an increasing share of traffic falls into the default route, and quality quietly degrades. Monitoring the distribution of classifier outputs is the standard defence, since a rising default-route share is an early signal that the category set needs revision.

## Worked academic example

Consider a study assistant that receives "explain why entropy increases in an irreversible process", "compute the entropy change for this expansion", and "my code for computing entropy is returning negative values". These three inputs share a topic but demand entirely different treatment: conceptual explanation, numerical working, and code debugging respectively. A classifier labels each, and the corresponding specialist prompt handles it — the conceptual handler emphasising intuition and analogy, the numerical handler enforcing explicit units and step-by-step arithmetic, and the debugging handler asking for the traceback and reasoning about the code path.

## Combining Routing with other patterns

Routing composes naturally with Prompt Chaining when the specialist path itself needs several ordered steps rather than a single answer. This project encodes exactly that composition as combo rule **C1**: Routing followed by Prompt Chaining. The classifier picks the specialist, and the specialist's work is then carried out as a chain — for example, classifying a request as exam preparation and then chaining summary, key points, and practice questions.

## Exam-style questions

**Q: Define Routing and name its two stages.**
A: Routing classifies an input into one of several predefined categories and dispatches it to a specialist prompt for that category. Its two stages are a classifier that assigns the category and a set of specialist handlers of which exactly one executes.

**Q: Distinguish Routing from Parallelization.**
A: Both involve multiple branches, but in Routing the branches are mutually exclusive alternatives and exactly one runs, chosen by a classifier. In Parallelization all branches run and their outputs are combined. Routing therefore costs about two calls regardless of category count, whereas Parallelization costs one call per branch plus aggregation.

**Q: Why is misclassification an especially dangerous failure mode?**
A: Because the specialist prompt handles the wrong interpretation competently, producing a polished, confident answer of the wrong shape. This is harder for a user to detect than an obviously confused response, so the error is more likely to go unnoticed.

**Q: What two safeguards should every Routing implementation include?**
A: A default route for inputs the classifier cannot confidently place, and validation of the classifier's output against the closed list of known categories before dispatch. Together these ensure an unexpected label degrades gracefully instead of producing an unhandled state.
