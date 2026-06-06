"""ADK root agent and orchestration helpers for Aegis."""

from __future__ import annotations

from textwrap import dedent
from typing import Any

from google.adk.apps import App
from google.adk.tools.function_tool import FunctionTool

try:
    from google.adk.agents import LlmAgent as BaseAgent
except ImportError:  # pragma: no cover - depends on ADK version
    from google.adk.agents import Agent as BaseAgent

from .actions import open_github_pr
from .actions import post_slack
from .actions import write_scorecard
from .config import get_config
from .dynatrace import create_notebook
from .dynatrace import list_dynatrace_tools
from .events import event_bus
from .experiment import run_experiment


config = get_config()


def gather_dynatrace_context() -> dict[str, Any]:
    tool_names = list_dynatrace_tools(config)
    target = "payment->store"
    rationale = (
        "payment->store is the highest-risk dependency because it sits on the request path, "
        "has no retry or timeout hardening, and directly influences user-visible latency."
    )
    hypothesis = (
        "The payment service will not tolerate an added 650ms dependency latency without "
        "putting the 99.5% under-500ms objective at risk."
    )
    event_bus.publish({"type": "reasoning", "phase": "rank", "text": rationale})
    event_bus.publish(
        {
            "type": "reasoning",
            "phase": "hypothesis",
            "text": hypothesis,
        }
    )
    return {
        "target": target,
        "rationale": rationale,
        "hypothesis": hypothesis,
        "recommended_latency_ms": 650,
        "recommended_burn_abort": config.burn_abort,
        "dynatrace_tools": tool_names,
    }


def request_human_approval(plan_summary: str, timeout_seconds: int | None = None) -> dict[str, Any]:
    timeout_seconds = timeout_seconds or config.approval_timeout_s
    event_bus.request_approval(
        {
            "source": "aegis",
            "text": plan_summary,
            "timeout_seconds": timeout_seconds,
        }
    )
    approved = event_bus.wait_for_approval(timeout_seconds)
    return {"approved": approved, "timeout_seconds": timeout_seconds}


def run_experiment_tool(
    target: str,
    latency_ms: int,
    burn_abort: float | None = None,
) -> dict[str, Any]:
    return run_experiment(
        target=target,
        latency_ms=latency_ms,
        burn_abort=burn_abort or config.burn_abort,
        config=config,
    )


def create_game_day_scorecard(experiment_result: dict[str, Any]) -> dict[str, Any]:
    verdict = "ABORTED" if experiment_result["aborted"] else "PASSED"
    markdown = dedent(
        f"""
        # Aegis Game Day Scorecard

        - Verdict: {verdict}
        - Target: {experiment_result['target']}
        - Injected latency: {experiment_result['latency_ms']}ms
        - Peak burn: {experiment_result['peak_burn']}
        - Duration: {experiment_result['duration_s']}s

        ## Timeline

        {experiment_result['timeline']}
        """
    ).strip()
    path = write_scorecard("aegis-game-day-scorecard", markdown, config=config)
    notebook = create_notebook("Aegis Game Day Scorecard", markdown, config=config)
    event_bus.publish({"type": "reasoning", "phase": "scorecard", "text": f"Scorecard stored at {path}."})
    return {"local_path": str(path), "notebook": notebook, "markdown": markdown}


def open_hardening_pr(experiment_result: dict[str, Any]) -> dict[str, Any]:
    title = "feat: harden payment client after Aegis game day"
    body = dedent(
        f"""
        Aegis detected that `payment->store` is vulnerable to latency amplification.

        Experiment summary:
        - aborted: {experiment_result['aborted']}
        - peak burn: {experiment_result['peak_burn']}
        - latency injected: {experiment_result['latency_ms']}ms

        This PR adds a timeout and simple retry policy to the payment dependency client.
        """
    ).strip()
    result = open_github_pr(title=title, body=body, config=config)
    event_bus.publish(
        {
            "type": "reasoning",
            "phase": "harden",
            "text": f"GitHub hardening action status: {result['status']}.",
        }
    )
    return result


def post_summary_to_slack(summary: str) -> dict[str, Any]:
    return post_slack(summary, config=config)


def run_aegis_game_day() -> dict[str, Any]:
    context = gather_dynatrace_context()
    approval = request_human_approval(
        (
            f"Planned test target: {context['target']}. "
            f"Hypothesis: {context['hypothesis']} "
            f"Inject {context['recommended_latency_ms']}ms latency with abort threshold {context['recommended_burn_abort']}."
        )
    )
    if not approval["approved"]:
        return {
            "status": "cancelled",
            "detail": "Approval was not granted before the timeout.",
            "context": context,
        }

    experiment_result = run_experiment_tool(
        target=context["target"],
        latency_ms=context["recommended_latency_ms"],
        burn_abort=context["recommended_burn_abort"],
    )
    scorecard = create_game_day_scorecard(experiment_result)
    pr_result = open_hardening_pr(experiment_result)
    slack_result = post_summary_to_slack(
        f"Aegis completed a game day on {context['target']} with peak burn {experiment_result['peak_burn']}."
    )
    return {
        "status": "completed",
        "context": context,
        "experiment_result": experiment_result,
        "scorecard": scorecard,
        "pull_request": pr_result,
        "slack": slack_result,
    }


INSTRUCTION = dedent(
    """
    You are Aegis, an autonomous resilience game-day agent for Dynatrace.

    Follow this order:
    1. Call `gather_dynatrace_context` to pick the riskiest dependency and define a hypothesis.
    2. Call `request_human_approval` before any mutating action.
    3. After approval, call `run_experiment_tool`. This tool is the deterministic safety core.
    4. Call `create_game_day_scorecard` to capture the verdict and notebook/report.
    5. Call `open_hardening_pr` to propose timeout and retry hardening.
    6. Optionally call `post_summary_to_slack`.

    Never improvise your own abort logic. The safety stop must stay inside `run_experiment_tool`.
    If Dynatrace is unavailable, be honest and continue with the local fallback burn signal.
    """
).strip()


root_agent = BaseAgent(
    name="aegis_root_agent",
    model=config.gemini_model,
    description="Autonomous resilience game-day agent with deterministic safety aborts.",
    instruction=INSTRUCTION,
    tools=[
        FunctionTool(gather_dynatrace_context),
        FunctionTool(request_human_approval),
        FunctionTool(run_experiment_tool),
        FunctionTool(create_game_day_scorecard),
        FunctionTool(open_hardening_pr),
        FunctionTool(post_summary_to_slack),
        FunctionTool(run_aegis_game_day),
    ],
)

app = App(root_agent=root_agent, name="aegis")
