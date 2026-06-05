"""ADK-facing tool wrappers."""

from __future__ import annotations

from .actions import open_github_pr
from .actions import post_slack_message
from .config import get_config
from .estimation import estimate_observability_contract
from .models import EstimateRequest
from .models import OptimizeRequest
from .optimize import run_optimize_mode


async def run_estimate_mode(request: EstimateRequest) -> dict:
    """Create a cost contract for a new application's observability footprint."""
    response = estimate_observability_contract(request, get_config())
    return response.model_dump(mode="json")


async def run_optimize_mode_tool(request: OptimizeRequest) -> dict:
    """Analyze Dynatrace usage, find waste, and prepare follow-up actions."""
    response = await run_optimize_mode(request, get_config())
    return response.model_dump(mode="json")


async def post_slack_update(title: str, body: str) -> dict:
    """Send a Clarity update to Slack, or return a dry-run preview if Slack is not configured."""
    result = await post_slack_message(get_config(), title, body)
    return result.model_dump(mode="json")


async def open_github_pull_request(title: str, markdown_body: str) -> dict:
    """Open a GitHub pull request that stores a Clarity recommendation as markdown."""
    result = await open_github_pr(get_config(), title, markdown_body)
    return result.model_dump(mode="json")
