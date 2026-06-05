import asyncio
from pathlib import Path

from clarity_app.config import AppConfig
from clarity_app.models import OptimizeRequest
from clarity_app.optimize import run_optimize_mode


def test_optimize_falls_back_without_dynatrace():
    config = AppConfig(
        app_name="clarity",
        gemini_model="gemini-2.5-flash",
        dt_environment="",
        dt_platform_token="",
        dt_api_token="",
        slack_webhook_url="",
        github_token="",
        github_repo="",
        github_base_branch="main",
        disable_dynatrace_telemetry=True,
        reports_dir=Path("runtime_artifacts"),
        cost_per_gb_usd=0.24,
        mcp_timeout_seconds=90,
    )

    response = asyncio.run(
        run_optimize_mode(OptimizeRequest(app_name="Retail API"), config)
    )

    assert response.simulated is True
    assert len(response.findings) >= 1
