"""
Decision Framework (lecture Section 3.2) turned into an executable classifier.

Given ANY task/prompt, this asks the model to apply the numbered rulebook in
`rulebook.py` and name which of the six patterns fits - plus, when a combo rule
fires, a second pattern to compose it with (e.g. Routing -> Prompt Chaining, or
Prompt Chaining -> Evaluator-Optimizer).

The model is not trusted blindly: its answer is validated against the rulebook's
own list of executable pattern names, and anything unusable falls back to
`rulebook.deterministic_route`, which applies the same rules in plain Python.
Every result reports which rules fired and whether the model or the fallback
decided, so the routing is never a black box.
"""
from . import rulebook
from ..graphs.llm import call_llm, parse_json
from ..providers.base import ProviderError

DECISION_SYSTEM = rulebook.build_system_prompt()

_EXPECTED_KEYS = (
    "q1_predictable_structure",
    "q1b_explicit_criteria",
    "q2_categorically_distinct",
    "q3_single_pass_sufficient",
    "q3b_diverse_or_chunks",
    "primary_pattern",
    "combo_pattern",
    "combo_reasoning",
    "rules_fired",
    "reasoning",
)


def _normalize(result: dict) -> dict:
    """
    Validates the model's answer against the rulebook. Returns the cleaned dict,
    or raises ValueError if the primary pattern isn't one we can actually run.
    """
    if not isinstance(result, dict):
        raise ValueError("decision response was not a JSON object")

    primary = result.get("primary_pattern")
    if primary not in rulebook.VALID_PATTERNS:
        raise ValueError(f"unknown primary_pattern {primary!r}")

    # An unrecognized combo is recoverable - drop it rather than lose the
    # primary pattern, since a combo is optional by rule C0 anyway.
    combo = result.get("combo_pattern")
    if combo not in rulebook.VALID_PATTERNS:
        result["combo_pattern"] = None
        result["combo_reasoning"] = None

    rules_fired = result.get("rules_fired")
    if not isinstance(rules_fired, list):
        rules_fired = []
    result["rules_fired"] = [str(r) for r in rules_fired]

    return {key: result.get(key) for key in _EXPECTED_KEYS}


def _reconcile(task: str, model_result: dict) -> dict:
    """
    When the model mis-classifies high-signal cases (exam Q&A sent to Chaining,
    transform tasks sent to Q&A, compare/distinguish sent to Chaining), prefer the
    deterministic rulebook — it encodes the same rules without LLM drift.
    """
    fallback = rulebook.deterministic_route(task)
    rule = (fallback.get("rules_fired") or [None])[0]
    if rule in {"R0", "R4", "R6"} and model_result.get("primary_pattern") != fallback.get(
        "primary_pattern"
    ):
        out = dict(fallback)
        out["decided_by"] = "rules"
        out["usage"] = model_result.get("usage")
        out["reasoning"] = (
            f"Rule {rule} ({fallback['primary_pattern']}) took precedence over "
            f"the model's choice of {model_result['primary_pattern']!r}. "
            + (fallback.get("reasoning") or "")
        )
        return out
    model_result["decided_by"] = "model"
    return model_result


async def classify(task: str, config) -> dict:
    """
    Routes `task` to a pattern. Always returns a usable decision: if the model
    call or its JSON is unusable, the deterministic rulebook decides instead.

    `config` is the RunnableConfig carrying the run's chat model, so the
    classifier runs on whichever provider the student selected.
    """
    usage = None
    try:
        raw, usage = await call_llm(config, DECISION_SYSTEM, task)
        result = _normalize(parse_json(raw))
        result["usage"] = usage
        return _reconcile(task, result)
    except ProviderError as exc:
        # Groq Compound / gpt-oss models occasionally emit built-in tool calls
        # (repo_browser.search, etc.) even with tool_choice=none. Fall back to the
        # deterministic rulebook rather than failing the whole run.
        if "tool_use_failed" in str(exc) or "tool choice" in str(exc).lower():
            result = rulebook.deterministic_route(task)
            result["decided_by"] = "rules"
            result["usage"] = None
            return result
        raise
    except Exception:
        result = rulebook.deterministic_route(task)
        result["decided_by"] = "rules"
        result["usage"] = usage
        return result