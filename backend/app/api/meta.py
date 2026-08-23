from fastapi import APIRouter
from ..providers.factory import provider_status
from ..agents import rulebook

router = APIRouter(prefix="/api/meta", tags=["meta"])


@router.get("/providers")
async def get_providers():
    """
    Tells the frontend which providers are configured (have an API key set)
    and which models are on offer for each - computed live from settings,
    never hardcoded into the frontend.
    """
    return provider_status()


@router.get("/rulebook")
async def get_rulebook():
    """
    Serves the routing rulebook Auto-Route applies, so the UI's "How it
    chooses" modal lists the exact rules the backend used rather than a
    hardcoded copy that could drift out of sync.
    """
    return {
        "patterns": rulebook.VALID_PATTERNS,
        "rules": rulebook.RULES,
        "combo_rules": rulebook.COMBO_RULES,
    }
