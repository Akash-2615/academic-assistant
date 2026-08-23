from typing import List, Optional

from pydantic import BaseModel


class RagMixin(BaseModel):
    """
    Agentic-RAG controls carried by every run request, so retrieval is fused
    into all six patterns and Auto-Route rather than living in one tab.
    """
    use_rag: bool = True
    top_k: int = 5
    doc_ids: Optional[List[str]] = None
    folder: Optional[str] = None


class BaseRunRequest(RagMixin):
    provider: str          # "openai" | "anthropic" | "groq"
    model: Optional[str] = None


class ChainingRequest(BaseRunRequest):
    content: str


class RoutingRequest(BaseRunRequest):
    query: str


class SectioningRequest(BaseRunRequest):
    document: str


class VotingRequest(BaseRunRequest):
    question: str


class OrchestratorRequest(BaseRunRequest):
    task: str


class EvaluatorRequest(BaseRunRequest):
    task: str


class AutoRunRequest(BaseRunRequest):
    """
    One-shot Auto-Route: the graph decides the pattern itself. The optional
    pattern overrides let the UI re-run a specific choice for teaching.
    """
    prompt: str
    primary_pattern: Optional[str] = None
    combo_pattern: Optional[str] = None
