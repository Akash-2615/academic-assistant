# Pattern 3 — Parallelization: Sectioning

## Definition

Sectioning is the form of parallelisation in which a task is split into independent subtasks that are genuinely different pieces of work, executed simultaneously, and then merged into a single result. Each worker receives a different portion of the input or a different aspect of the problem, so the workers are complementary rather than redundant. Sectioning is the appropriate pattern when a large input decomposes naturally into parts that do not depend on one another.

The defining requirement of Sectioning is genuine independence between sections. If processing section three requires knowing the conclusion of section one, the sections are not independent and the work belongs in a chain instead. Independence is what makes parallel execution both correct and beneficial.

## When to use it

Use Sectioning when the input is too large to handle well in a single call, when it divides along natural boundaries such as chapters, units, modules, or topics, or when several distinct aspects of one input must each be analysed thoroughly. Producing a per-unit revision guide from a full semester's notes is a canonical example, since each unit can be processed without reference to the others and the results concatenate sensibly.

In this project's rulebook, Sectioning is selected by rule **R5**: the structure is predictable, one LLM pass is not enough, and the task is really about splitting a large input into independent chunks that can be worked on separately and then merged. The deterministic fallback looks for words such as "section", "chapter", "each part", "unit-wise", "split", "module", and "per topic", and additionally treats an input of more than four hundred words containing terms like "pages", "transcript", or "textbook" as chunk-shaped.

## When not to use it

Do not use Sectioning when the subtasks depend on one another, since parallel workers cannot see each other's output and the dependency will simply be violated. Do not use it when the input is small enough for one call to handle well, because the aggregation step then costs more than it saves. Do not use it when the task needs multiple opinions on the *same* material — that is Voting, not Sectioning, and confusing the two is the most common error in applying this pattern.

## Mechanics and implementation

Implementation has three phases. First the input is divided, either by a deterministic rule such as splitting on headings or a fixed token budget, or by a cheap LLM call that proposes sensible boundaries. Then each section is dispatched to a worker call, all of which run concurrently. Finally an aggregation step combines the worker outputs into one coherent result.

The aggregation step deserves more design attention than it usually receives. Naive concatenation produces repetition, inconsistent terminology, and no global structure, because each worker wrote its section without knowledge of the others. A dedicated merge call that is instructed to remove redundancy, harmonise terminology, and impose an overall ordering produces markedly better output than string concatenation.

In this project, Sectioning is implemented as a LangGraph `StateGraph` in which several section nodes run in parallel and a `merge` node combines their outputs. Because the workers run concurrently, total latency is roughly that of the slowest worker plus the merge call, rather than the sum of all workers — which is the principal performance argument for the pattern.

## Latency and cost characteristics

Sectioning is the pattern with the most favourable latency profile relative to the work performed. Processing eight sections sequentially would take eight times one worker's latency, whereas processing them in parallel takes approximately one worker's latency plus aggregation. Monetary cost, however, does not improve: eight sections still consume eight workers' worth of tokens plus the merge call, so Sectioning saves time rather than money.

Practical concurrency limits must be respected. Provider rate limits and token-per-minute quotas mean that dispatching very many workers at once can trigger throttling that makes the parallel version slower than a sequential one. Bounded concurrency, typically implemented with a semaphore, is the standard remedy.

## Failure modes

The most common failure is a bad split. Boundaries drawn in the wrong place separate material that belongs together, so a worker receives half an argument and produces a confused analysis of it. Splitting on semantic boundaries such as headings is markedly safer than splitting on a fixed character count.

A second failure is inconsistency across sections, where different workers adopt different terminology, formats, or levels of detail for equivalent material. This is a direct consequence of workers being unable to see one another's output, and it is the aggregation step's responsibility to resolve. Providing every worker with the same short style instruction reduces, though does not eliminate, the problem.

A third failure is partial worker failure. When one of eight workers errors or times out, the system must decide whether to fail the whole run, retry that section, or merge the seven successful outputs and note the gap. Silently merging seven sections while presenting the result as complete is the worst option, because the omission is invisible to the user.

## Worked academic example

Consider the task "prepare unit-wise revision notes from my full Operating Systems course material". The splitter divides the material by unit — process management, memory management, file systems, and concurrency. Four workers run in parallel, each producing revision notes for its unit. The merge step then removes duplicated explanations of shared concepts such as scheduling, harmonises terminology so "process" and "task" are not used interchangeably, and orders the units to match the syllabus.

## Exam-style questions

**Q: Define Sectioning and state its defining requirement.**
A: Sectioning splits a task into independent subtasks that are different pieces of work, runs them concurrently, and merges the results. Its defining requirement is genuine independence between sections: if one section's processing needs another's output, the work belongs in a chain rather than in parallel workers.

**Q: Does Sectioning reduce cost, latency, or both? Justify your answer.**
A: It reduces latency but not cost. Running eight sections concurrently takes roughly one worker's latency plus aggregation instead of eight workers' latency, but the token consumption is still eight workers' worth plus the merge call, so the monetary cost is if anything slightly higher.

**Q: Why is naive concatenation a poor aggregation strategy?**
A: Because each worker wrote its section without seeing the others, concatenation yields repetition, inconsistent terminology, and no global structure. A dedicated merge call instructed to remove redundancy, harmonise terminology, and impose an overall ordering produces substantially better results.

**Q: Distinguish Sectioning from Voting.**
A: Sectioning gives each worker a *different* piece of input and combines complementary results, so it is used to handle large or multi-aspect inputs. Voting gives every worker the *same* input and compares redundant results, so it is used to reduce variance and catch errors. Confusing the two is the most common error in applying parallelisation.
