# Prompting and Context Engineering

## The augmented LLM as the building block

Every agentic system is built from one primitive: an LLM augmented with retrieval, tools, and memory. Before adding any orchestration, the effort should go into making this single augmented call as strong as possible, because every pattern is composed of such calls and a weakness in the primitive is multiplied by however many calls the workflow makes.

Three augmentations matter. Retrieval supplies facts the model does not have, which is what the document library provides in this project. Tools let the model take actions or compute things it cannot do reliably in its weights, such as arithmetic or a database lookup. Memory carries state across turns. A workflow pattern is not a substitute for any of these: no amount of chaining will supply a fact the system never retrieved.

## Structure of an effective prompt

A well-structured prompt separates its parts explicitly. The role or system instruction establishes what the model is and what it should optimise for. The task states precisely what to do. The context supplies the material to work from, such as retrieved passages. The constraints state what must and must not happen, including length, format, and prohibitions. The output format specifies the exact shape expected, and examples demonstrate it when the format is unusual.

Specificity in the constraints is what most improves output quality. "Summarise this" invites an arbitrary length and register; "summarise this in under one hundred and fifty words for a student who has not seen the material, defining each technical term on first use" specifies length, audience, and a concrete requirement, all of which are checkable. Constraints that can be checked are also constraints an evaluator can score, which is what makes the Evaluator-Optimizer pattern usable.

Delimiting the context clearly matters when passages are inserted into a prompt. Marking retrieved material with explicit boundaries and labels prevents the model from confusing instructions with content, and prevents text inside a document from being read as a directive. This is both a quality measure and a basic defence against prompt injection through uploaded files.

## Zero-shot, few-shot, and chain-of-thought

Zero-shot prompting gives instructions with no examples and is sufficient for most common tasks with modern models. Few-shot prompting includes worked examples of input and desired output, and is the most reliable way to communicate an unusual format or a subtle stylistic requirement that would be verbose to describe. Two or three well-chosen examples typically capture most of the available gain.

Chain-of-thought prompting asks the model to reason step by step before answering, which improves accuracy on multi-step reasoning, arithmetic, and problems requiring intermediate results. Its costs are more output tokens and higher latency. Note that chain-of-thought is reasoning *within* a single call, whereas Prompt Chaining is reasoning *across* several calls with separate prompts — a distinction frequently confused, and worth stating precisely in an exam answer.

## Context window management

The context window is a finite budget shared by the system prompt, the retrieved passages, the conversation history, and the space reserved for the response. Exceeding it causes truncation, and truncation is often silent, so material can vanish without any error being raised. Budgeting deliberately is therefore part of designing a prompt rather than an afterthought.

Model attention is not uniform across a long context. Material at the beginning and end of a long prompt is used more reliably than material in the middle, an effect known as lost-in-the-middle. The practical consequence for RAG is that the most relevant retrieved passage should be placed at an extreme of the context rather than buried among lower-ranked ones, and that returning fewer, better passages usually beats returning many mediocre ones.

Because retrieved passages compete for the same budget as everything else, the number retrieved is a genuine design parameter rather than a value to maximise. Retrieving twenty passages when three are relevant dilutes attention across seventeen distractors, and typically produces a worse answer than retrieving three.

## Temperature and determinism

Temperature controls the randomness of token selection. Low temperature produces more deterministic, conservative output and suits factual, extractive, and format-constrained tasks. Higher temperature increases variety, which is useful for creative generation and for deliberately diversifying the voters in a Voting workflow, but also increases the range of plausible inventions on factual tasks.

Low temperature is not the same as determinism. Even at temperature zero, outputs can differ between runs because of batching and floating-point non-determinism in inference infrastructure. Any claim of reproducibility in an agentic system must therefore rest on caching and versioning responses rather than on temperature settings.

## Structured output

Whenever a model's output controls program flow, it should be requested as structured data and validated before use. The reliable recipe has four parts: state the exact schema in the prompt, instruct the model to emit nothing but the structured value, parse tolerantly because models frequently add markdown fences or a preamble, and validate the parsed result against the expected fields and permitted values.

Validation must include a fallback for when it fails. A model asked to choose from a closed set will occasionally return something outside it, so the code must decide what happens next — retry once, or fall back to a deterministic default. This project applies exactly this discipline to its routing decision, where an invalid model response falls through to a pure-Python rulebook that returns the identical structure.

## Exam-style questions

**Q: What is the augmented LLM, and why does it deserve attention before orchestration?**
A: It is a single LLM call augmented with retrieval, tools, and memory, and it is the primitive from which every pattern is composed. Because a workflow multiplies this primitive across many calls, a weakness in it is multiplied too, and no amount of orchestration can supply a fact that was never retrieved.

**Q: Distinguish chain-of-thought prompting from Prompt Chaining.**
A: Chain-of-thought elicits step-by-step reasoning within a single LLM call, costing extra output tokens. Prompt Chaining distributes reasoning across several separate calls, each with its own prompt and each consuming the previous one's output. One is intra-call, the other inter-call.

**Q: Explain the lost-in-the-middle effect and its consequence for RAG.**
A: Models use material at the start and end of a long context more reliably than material in the middle. The consequence is that the highest-ranked retrieved passage should be placed at an extreme of the prompt rather than buried among lower-ranked ones, and that fewer, better passages generally outperform many mediocre ones.

**Q: Why is low temperature not the same as determinism?**
A: Because even at temperature zero, batching and floating-point non-determinism in inference infrastructure can change outputs between runs. Reproducibility must therefore come from caching and versioning responses, not from the temperature setting.

**Q: State the four-part recipe for reliable structured output.**
A: State the exact schema in the prompt; instruct the model to emit nothing but the structured value; parse tolerantly, since models often add markdown fences or preamble; and validate the parsed result against expected fields and permitted values, with a defined fallback for validation failure.
