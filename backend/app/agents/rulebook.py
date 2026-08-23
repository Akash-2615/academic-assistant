"""
The routing rulebook - the single written rule the system uses to decide which
workflow pattern any arbitrary prompt should be run through.

The lecture's Decision Framework (Section 3.2) is a question tree. This module
turns that tree into a numbered, checkable rulebook exported three ways from one
definition, so the rule the model is told to follow, the rule the fallback code
executes, and the rule shown to the user in the UI can never drift apart:

  1. `build_system_prompt()` renders the rules into the LLM's system prompt.
  2. `deterministic_route()` executes the same rules in pure Python, with no LLM
     call, as the fallback when the model's answer is unusable.
  3. `RULES` / `COMBO_RULES` are served as JSON to the frontend so the UI lists
     the real rules and highlights which ones fired.
"""
import re

PROMPT_CHAINING = "Prompt Chaining"
ROUTING = "Routing"
SECTIONING = "Parallelization - Sectioning"
VOTING = "Parallelization - Voting"
ORCHESTRATOR = "Orchestrator-Workers"
EVALUATOR = "Evaluator-Optimizer"
GROUNDED_QA = "Grounded Q&A"

# Must stay in sync with KEY_BY_RULEBOOK_NAME in graphs/dispatch.py - these are
# the names the dispatcher resolves to compiled graphs, so a pattern name that
# isn't here cannot be executed.
VALID_PATTERNS = [
    GROUNDED_QA,
    PROMPT_CHAINING,
    ROUTING,
    SECTIONING,
    VOTING,
    ORCHESTRATOR,
    EVALUATOR,
]

# Primary rules, evaluated in order - the first one whose condition holds wins.
RULES = [
    {
        "id": "R0",
        "condition": (
            "The prompt is a direct question seeking an answer or explanation "
            "(What/Why/How/Explain/Define/Distinguish/Compare/State/Name…, or it "
            "ends with ?), and it does NOT ask you to produce a multi-step artifact "
            "(flashcards, a summary plus key points plus questions, a study plan, "
            "a rewritten document, etc.). Use this for exam-style and library Q&A."
        ),
        "pattern": GROUNDED_QA,
    },
    {
        "id": "R1",
        "condition": (
            "The task's structure is NOT predictable in advance (you cannot name the "
            "steps before seeing the work), AND its quality criteria are explicit "
            "enough to score automatically (a rubric, a word count, a required "
            "format, an explicit 'keep improving until' instruction)."
        ),
        "pattern": EVALUATOR,
    },
    {
        "id": "R2",
        "condition": (
            "The task's structure is NOT predictable in advance, AND its quality "
            "criteria are too open-ended to automate feedback against, so the "
            "subtasks themselves have to be planned at runtime."
        ),
        "pattern": ORCHESTRATOR,
    },
    {
        "id": "R3",
        "condition": (
            "The structure IS predictable, but the inputs are categorically distinct "
            "- the prompt could be any one of several different kinds of request, and "
            "a single general prompt would compromise on all of them."
        ),
        "pattern": ROUTING,
    },
    {
        "id": "R4",
        "condition": (
            "The structure IS predictable and one LLM pass is NOT enough, and what "
            "the task needs is diverse perspectives on the SAME input - to reduce "
            "variance, catch mistakes, or cross-check a risky claim."
        ),
        "pattern": VOTING,
    },
    {
        "id": "R5",
        "condition": (
            "The structure IS predictable and one LLM pass is NOT enough, and the "
            "task is really about splitting a large input into independent chunks "
            "that can be worked on separately and then merged."
        ),
        "pattern": SECTIONING,
    },
    {
        "id": "R6",
        "condition": (
            "The structure IS predictable and the task explicitly asks for a "
            "multi-step transformation of supplied content — e.g. summarize then "
            "extract key points then generate practice questions, turn notes into "
            "flashcards, or build revision material through an ordered pipeline."
        ),
        "pattern": PROMPT_CHAINING,
    },
    {
        "id": "R7",
        "condition": (
            "Nothing above clearly fires. Prefer Grounded Q&A for short prompts "
            "that look like questions; use Prompt Chaining only when the prompt "
            "clearly requests a content transformation pipeline."
        ),
        "pattern": GROUNDED_QA,
    },
]

# Combo rules. C0 is the guard: a combo is the exception, not the default.
COMBO_RULES = [
    {
        "id": "C0",
        "condition": (
            "Do NOT add a second pattern unless one of the rules below clearly "
            "fires. Most tasks need exactly one pattern."
        ),
        "pattern": None,
    },
    {
        "id": "C1",
        "condition": (
            "Routing was chosen, AND the specialist path it routes to itself needs "
            "several ordered steps rather than one answer."
        ),
        "pattern": f"{ROUTING} -> {PROMPT_CHAINING}",
    },
    {
        "id": "C2",
        "condition": (
            "A first pass produces a draft, AND the prompt states explicit quality "
            "criteria the draft must then be refined against."
        ),
        "pattern": f"{PROMPT_CHAINING} -> {EVALUATOR}",
    },
    {
        "id": "C3",
        "condition": (
            "Sectioning was chosen, AND the merged result still needs ordered "
            "post-processing (condense, then restructure, then format)."
        ),
        "pattern": f"{SECTIONING} -> {PROMPT_CHAINING}",
    },
]

JSON_CONTRACT = """Respond ONLY with valid JSON, no markdown fences, no preamble, in exactly this shape:
{
  "q1_predictable_structure": true or false,
  "q1b_explicit_criteria": true, false, or null,
  "q2_categorically_distinct": true, false, or null,
  "q3_single_pass_sufficient": true, false, or null,
  "q3b_diverse_or_chunks": "diverse", "chunks", or null,
  "primary_pattern": one of the pattern names listed above,
  "combo_pattern": null or one of the pattern names listed above,
  "combo_reasoning": null or a one-sentence reason for the combo,
  "rules_fired": ["R6"] or ["R6", "C2"] - the ids of the rules you actually applied,
  "reasoning": "2-3 sentence explanation of why this pattern fits, referencing the task's properties"
}"""


def build_system_prompt() -> str:
    """Renders the rulebook into the system prompt the decision agent uses."""
    primary = "\n".join(
        f"{rule['id']}. IF {rule['condition']}\n    THEN -> {rule['pattern']}" for rule in RULES
    )
    combos = "\n".join(
        f"{rule['id']}. {rule['condition']}"
        + (f"\n    THEN -> {rule['pattern']}" if rule["pattern"] else "")
        for rule in COMBO_RULES
    )
    patterns = "\n".join(f"  - {name}" for name in VALID_PATTERNS)
    return f"""You are a systems-design assistant. Your job is to read a student's task and \
decide which agentic workflow pattern should run it, by applying the rulebook below \
exactly as written. The rulebook encodes the Decision Framework from "Building \
Effective Agents".

THE PATTERNS YOU MAY CHOOSE FROM (use these exact strings):
{patterns}

IMPORTANT DISTINCTIONS:
- Grounded Q&A (R0): the student asked a question and wants an answer. Do NOT use
  Prompt Chaining for this — Chaining transforms content into summaries and new
  questions; it does not answer the question that was asked.
- Prompt Chaining (R6): the student supplied content and wants it processed through
  a fixed pipeline (summary → key points → practice questions, flashcards, etc.).
- Parallelization - Voting (R4): the student wants comparison, verification, or
  multiple perspectives on the same claim (distinguish, compare, cross-check).

PRIMARY RULES - evaluate in order, and take the FIRST rule whose condition holds:
{primary}

COMBO RULES - after choosing a primary pattern, check whether a second pattern \
should run on the first one's output:
{combos}

Report every rule id you applied in "rules_fired". Do not invent rule ids and do \
not invent pattern names.

{JSON_CONTRACT}
"""


# --- Deterministic fallback --------------------------------------------------
# Keyword families used to detect the same conditions the rules describe, so the
# system can still route a prompt when the model's JSON is unusable.

_CRITERIA_WORDS = (
    "rubric", "score", "grade", "marks", "until",
    "refine", "polish", "improve", "revise", "at least", "word limit",
    "no more than", "must include", "meets", "publication-ready",
)
_TRANSFORM_WORDS = (
    "flashcard", "flash card", "turn into", "turn it into", "convert to",
    "summarize then", "summary then", "key points then", "practice question",
    "generate question", "revision material", "study material from",
    "extract key points", "ordered pipeline", "step by step process",
    "make notes from", "build notes from",
)
_QUESTION_STARTERS = (
    "what ", "why ", "how ", "when ", "where ", "which ", "who ",
    "explain ", "define ", "describe ", "distinguish ", "compare ",
    "state ", "name ", "list the ", "give ", "is there ", "are there ",
)
_OPEN_ENDED_WORDS = (
    "research", "investigate", "explore", "figure out", "work out", "plan",
    "roadmap", "strategy", "as needed", "whatever it takes", "break down",
    "break it down", "study plan", "from scratch", "end to end", "however many",
)
_DISTINCT_WORDS = (
    "any question", "any query", "any kind", "any type", "could be about",
    "depends on", "different kinds", "different types", "either", "or a",
    "triage", "categor", "classify", "route",
)
_CHUNK_WORDS = (
    "section", "sections", "chapter", "chapters", "each part", "each unit",
    "unit-wise", "split", "chunk", "per topic", "module", "modules", "long document",
)
_DIVERSE_WORDS = (
    "compare", "distinguish", "differentiate", "double-check", "double check",
    "cross-check", "verify", "second opinion", "perspectives", "viewpoints",
    "make sure it's right", "accurate", "consensus", "risky", "high-stakes",
    "conflicting", "vs ", " versus ",
)
_LARGE_INPUT_WORDS = ("page", "pages", "word", "words", "transcript", "textbook", "notes")

_CHUNK_WORD_COUNT = 400


def _hits(text: str, words) -> bool:
    return any(word in text for word in words)


def _is_transform_task(text: str) -> bool:
    """True when the prompt asks for a multi-step content pipeline, not an answer."""
    return _hits(text, _TRANSFORM_WORDS) or (
        "summarize" in text and ("key point" in text or "question" in text or "flashcard" in text)
    )


def _is_direct_question(text: str) -> bool:
    """
    True for exam-style questions. Compare/distinguish prompts that ask for
    verification go to Voting (R4) instead — those are handled before R0 runs.
    """
    stripped = (text or "").strip()
    lower = stripped.lower()
    if _is_transform_task(lower):
        return False
    if stripped.endswith("?"):
        return True
    return lower.startswith(_QUESTION_STARTERS)


def _has_scoring_criteria(text: str) -> bool:
    """
    Criteria explicit enough to automate feedback — not merely the word
    'criteria' appearing inside a question about criteria.
    """
    if _hits(text, _CRITERIA_WORDS):
        return True
    if "criteria" in text or "criterion" in text:
        return any(w in text for w in ("meet", "score", "against", "draft", "rubric", "refine"))
    return False


def deterministic_route(task: str) -> dict:
    """
    Applies the rulebook in pure Python - no LLM call. Returns exactly the same
    dict shape as the model path, so callers can use it interchangeably.
    """
    text = (task or "").lower()
    word_count = len(re.findall(r"\w+", text))

    has_criteria = _has_scoring_criteria(text)
    open_ended = _hits(text, _OPEN_ENDED_WORDS)
    distinct = _hits(text, _DISTINCT_WORDS)
    chunky = _hits(text, _CHUNK_WORDS) or (
        word_count > _CHUNK_WORD_COUNT and _hits(text, _LARGE_INPUT_WORDS)
    )
    diverse = _hits(text, _DIVERSE_WORDS)
    transform = _is_transform_task(text)

    # R6 early: explicit content-transformation pipelines beat open-ended keywords
    # like "research" that appear inside the source material description.
    if transform:
        return _result(
            "R6", PROMPT_CHAINING,
            predictable=True, distinct=False, single_pass=False,
            combo=EVALUATOR if has_criteria else None,
            combo_rule="C2" if has_criteria else None,
            reason=(
                "The fallback rulebook detected an explicit multi-step content "
                "transformation (summary → key points → questions, flashcards, etc.), "
                "so rule R6 selects Prompt Chaining."
            ),
            combo_reason=(
                "The prompt states explicit quality criteria for the draft, so combo "
                "rule C2 layers Evaluator-Optimizer on top."
            ) if has_criteria else None,
        )

    # R0: direct Q&A — before open-ended/planning rules.
    if _is_direct_question(task) and not diverse:
        return _result(
            "R0", GROUNDED_QA,
            predictable=True, single_pass=True,
            reason=(
                "The fallback rulebook read this as a direct question seeking an "
                "answer, not a multi-step content transformation, so rule R0 selects "
                "Grounded Q&A."
            ),
        )

    # R1 / R2: structure not predictable in advance.
    if open_ended:
        if has_criteria:
            return _result(
                "R1", EVALUATOR,
                predictable=False, criteria=True,
                reason=(
                    "The fallback rulebook read this as open-ended work whose structure "
                    "cannot be named up front, but with stated quality criteria to score "
                    "against, so rule R1 selects Evaluator-Optimizer."
                ),
            )
        return _result(
            "R2", ORCHESTRATOR,
            predictable=False, criteria=False,
            reason=(
                "The fallback rulebook read this as open-ended work with no automatable "
                "success criteria, so rule R2 selects Orchestrator-Workers to plan the "
                "subtasks at runtime."
            ),
        )

    # R3: predictable, but categorically distinct inputs.
    if distinct:
        return _result(
            "R3", ROUTING,
            predictable=True, distinct=True,
            reason=(
                "The fallback rulebook found signals that the prompt covers several "
                "categorically distinct kinds of request, so rule R3 selects Routing."
            ),
        )

    # R4 / R5: predictable, but one pass is not enough.
    if diverse:
        return _result(
            "R4", VOTING,
            predictable=True, distinct=False, single_pass=False, split="diverse",
            reason=(
                "The fallback rulebook found signals that the task needs diverse "
                "perspectives on the same input to reduce error, so rule R4 selects "
                "Parallelization - Voting."
            ),
        )
    if chunky:
        return _result(
            "R5", SECTIONING,
            predictable=True, distinct=False, single_pass=False, split="chunks",
            reason=(
                "The fallback rulebook found signals of a large input that splits into "
                "independent chunks, so rule R5 selects Parallelization - Sectioning."
            ),
        )

    # R6 / R7: criteria-driven pipeline, or safe default.
    if has_criteria and not _is_direct_question(task):
        return _result(
            "R6", PROMPT_CHAINING,
            predictable=True, distinct=False, single_pass=False,
            combo=EVALUATOR, combo_rule="C2",
            reason=(
                "The fallback rulebook read this as a predictable content-transformation "
                "task with scoring criteria, so rule R6 selects Prompt Chaining."
            ),
            combo_reason=(
                "The prompt states explicit quality criteria for the draft, so combo "
                "rule C2 layers Evaluator-Optimizer on top."
            ),
        )
    return _result(
        "R7", GROUNDED_QA,
        predictable=True, distinct=False, single_pass=True,
        reason=(
            "No rule fired decisively in the fallback rulebook, so rule R7 selects "
            "Grounded Q&A for a direct response rather than forcing Prompt Chaining."
        ),
    )


def _result(
    rule_id: str,
    pattern: str,
    *,
    predictable=None,
    criteria=None,
    distinct=None,
    single_pass=None,
    split=None,
    combo=None,
    combo_rule=None,
    reason: str = "",
    combo_reason=None,
) -> dict:
    return {
        "q1_predictable_structure": predictable,
        "q1b_explicit_criteria": criteria,
        "q2_categorically_distinct": distinct,
        "q3_single_pass_sufficient": single_pass,
        "q3b_diverse_or_chunks": split,
        "primary_pattern": pattern,
        "combo_pattern": combo,
        "combo_reasoning": combo_reason,
        "rules_fired": [rule_id] + ([combo_rule] if combo_rule else []),
        "reasoning": reason,
    }
