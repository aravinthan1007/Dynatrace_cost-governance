"""Configuration helpers for Clarity."""

from __future__ import annotations

from dataclasses import dataclass
import os
from pathlib import Path

from dotenv import load_dotenv


def _as_bool(value: str | None, default: bool = False) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


@dataclass(slots=True)
class AppConfig:
    app_name: str
    gemini_model: str
    dt_environment: str
    dt_platform_token: str
    dt_api_token: str
    slack_webhook_url: str
    github_token: str
    github_repo: str
    github_base_branch: str
    disable_dynatrace_telemetry: bool
    reports_dir: Path
    cost_per_gb_usd: float
    mcp_timeout_seconds: float

    @property
    def has_dynatrace(self) -> bool:
        return bool(self.dt_environment)

    @property
    def has_github(self) -> bool:
        return bool(self.github_token and self.github_repo)

    @property
    def has_slack(self) -> bool:
        return bool(self.slack_webhook_url)


def get_config() -> AppConfig:
    load_dotenv()
    reports_dir = Path(os.getenv("CLARITY_REPORTS_DIR", "runtime_artifacts"))
    return AppConfig(
        app_name=os.getenv("CLARITY_APP_NAME", "clarity"),
        gemini_model=os.getenv("GEMINI_MODEL", "gemini-2.5-flash"),
        dt_environment=os.getenv("DT_ENVIRONMENT", "").strip(),
        dt_platform_token=os.getenv("DT_PLATFORM_TOKEN", "").strip(),
        dt_api_token=os.getenv("DT_API_TOKEN", "").strip(),
        slack_webhook_url=os.getenv("SLACK_WEBHOOK_URL", "").strip(),
        github_token=os.getenv("GITHUB_TOKEN", "").strip(),
        github_repo=os.getenv("GITHUB_REPO", "").strip(),
        github_base_branch=os.getenv("GITHUB_BASE_BRANCH", "main").strip(),
        disable_dynatrace_telemetry=_as_bool(
            os.getenv("CLARITY_DISABLE_TELEMETRY"), default=True
        ),
        reports_dir=reports_dir,
        cost_per_gb_usd=float(os.getenv("CLARITY_COST_PER_GB_USD", "0.24")),
        mcp_timeout_seconds=float(os.getenv("CLARITY_MCP_TIMEOUT_SECONDS", "90")),
    )
