"""
General starter prompts for each workflow pattern.

These are document-agnostic: they refer to "my uploaded notes" / "my library"
so they work with whatever the student has selected. The suggestions API pairs
each prompt with the passage retrieval actually returns from the scoped files.
"""
from __future__ import annotations

# Keys match frontend tab ids (auto, chaining, routing, …).
PATTERN_PROMPTS: dict[str, list[str]] = {
    "auto": [
        "What are the main ideas covered in my uploaded notes?",
        "Explain the most important concept from my selected document.",
        "What is the core distinction described in my library material?",
        "What are the failure modes or limitations mentioned in my notes?",
        "Summarize what my documents say about this topic for exam revision.",
    ],
    "chaining": [
        "Summarize my uploaded notes, extract key points, then generate practice questions.",
        "Turn the selected document into revision material: summary → bullet points → self-test questions.",
        "Process my library file through summary, key-point extraction, and question generation.",
        "From my notes, produce a short summary, main takeaways, and three exam-style questions.",
        "Help me transform my upload into structured study material with summary, key points, and questions.",
    ],
    "routing": [
        "Route my request to the right specialist workflow based on what kind of task it is.",
        "Classify this academic question and send it down the best path for my uploaded material.",
        "My prompt could be a definition, comparison, or procedure — pick the right handling for each.",
        "Triage this query against my document library and route it appropriately.",
        "Decide which workflow pattern fits this task and run the matching specialist path.",
    ],
    "sectioning": [
        "Split my long uploaded document into sections, summarize each, and merge the results.",
        "Break the selected file into independent chunks by topic and process each separately.",
        "Section my notes into manageable parts, work on each in parallel, then combine the output.",
        "My document is lengthy — divide it by section, summarize each chunk, and stitch together an overview.",
        "Process my upload chunk-by-chunk by heading or chapter and produce one merged summary.",
    ],
    "voting": [
        "Distinguish the two approaches described in my documents — how do they differ?",
        "Compare the methods explained in my selected notes and say when to use each.",
        "Cross-check the main claim in my upload from multiple perspectives.",
        "Give me several viewpoints on the same topic from my library material.",
        "Verify whether the explanation in my documents holds up by reasoning from different angles.",
    ],
    "orchestrator": [
        "Plan and execute subtasks to help me understand my uploaded material end to end.",
        "Break down my open-ended study goal into workers that each handle part of my library content.",
        "Orchestrate a multi-step breakdown of my selected document without a fixed template upfront.",
        "Figure out what subtasks are needed to fully cover my notes and run them dynamically.",
        "Build a custom workflow over my uploaded files — plan steps at runtime, then execute each.",
    ],
    "evaluator": [
        "Draft an answer from my documents, score it against criteria, and refine until it passes.",
        "Generate an explanation grounded in my upload, evaluate it with a rubric, and improve weak parts.",
        "Write a first draft from my selected notes, check quality automatically, and iterate.",
        "Produce an answer from my library, evaluate against explicit standards, and revise.",
        "Help me polish material from my upload using generate → score → refine loops.",
    ],
}

# Fallback retrieval queries when the prompt itself matches weakly in embedding space.
RETRIEVAL_SEEDS: dict[str, str] = {
    "auto": "main ideas overview definition key concepts",
    "chaining": "summary key points concepts practice questions",
    "routing": "classify route specialist workflow pattern type",
    "sectioning": "sections chapters structure split document parts",
    "voting": "compare distinguish perspectives verify cross-check",
    "orchestrator": "subtasks plan workers orchestrate breakdown steps",
    "evaluator": "criteria rubric evaluate refine score quality",
}

PATTERN_LABELS: dict[str, str] = {
    "auto": "Auto-Route",
    "chaining": "Prompt Chaining",
    "routing": "Routing",
    "sectioning": "Parallelization — Sectioning",
    "voting": "Parallelization — Voting",
    "orchestrator": "Orchestrator–Workers",
    "evaluator": "Evaluator–Optimizer",
}


def normalize_pattern(pattern: str | None) -> str:
    key = (pattern or "auto").strip().lower()
    return key if key in PATTERN_PROMPTS else "auto"
