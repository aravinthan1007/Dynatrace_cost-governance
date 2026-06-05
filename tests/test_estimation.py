from pathlib import Path

from clarity_app.config import AppConfig
from clarity_app.estimation import estimate_observability_contract
from clarity_app.models import EstimateRequest


def test_estimate_contract_returns_positive_costs():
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
    request = EstimateRequest(app_name="Retail API")
    response = estimate_observability_contract(request, config)

    assert response.monthly_total_cost_usd > 0
    assert len(response.line_items) == 3
