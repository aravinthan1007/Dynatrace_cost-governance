"""ADK root agent for Clarity."""

from __future__ import annotations

from google.adk.agents import Agent
from google.adk.apps import App
from google.adk.tools.function_tool import FunctionTool

from .agent_tools import open_github_pull_request
from .agent_tools import post_slack_update
from .agent_tools import run_estimate_mode
from .agent_tools import run_optimize_mode_tool
from .config import get_config


config = get_config()

root_agent = Agent(
    name="clarity_root_agent",
    model=config.gemini_model,
    description=(
        "An observability value agent that forecasts Dynatrace consumption, "
        "finds observability waste, and prepares operational actions."
    ),
    instruction="""
You are Clarity, an observability value agent for Dynatrace.

Use `run_estimate_mode` when the user is planning or pricing a new application.
Use `run_optimize_mode_tool` when the user wants to reduce waste, identify zombie telemetry,
or understand whether observability spend is delivering value.

When actions are requested, prefer:
- `post_slack_update` for notifying a team
- `open_github_pull_request` for storing a recommendation as a markdown PR

Always explain assumptions, and do not pretend a fallback/demo result came from live tenant data.
""".strip(),
    tools=[
        FunctionTool(run_estimate_mode),
        FunctionTool(run_optimize_mode_tool),
        FunctionTool(post_slack_update),
        FunctionTool(open_github_pull_request),
    ],
)

app = App(root_agent=root_agent, name="clarity")
