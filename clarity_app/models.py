"""Request and response models for Clarity."""

from __future__ import annotations

from pydantic import BaseModel
from pydantic import Field


class EstimateRequest(BaseModel):
    app_name: str = Field(..., min_length=2, max_length=120)
    host_count: int = Field(8, ge=1, le=100000)
    avg_requests_per_second: float = Field(120, ge=0)
    monthly_active_users: int = Field(50000, ge=0)
    environments: list[str] = Field(
        default_factory=lambda: ["prod", "staging"]
    )
    logs_per_request: float = Field(2.5, ge=0)
    trace_spans_per_request: float = Field(10, ge=0)
    metrics_per_host_per_minute: int = Field(180, ge=0)
    retention_days: int = Field(30, ge=1, le=365)
    monthly_analyst_queries: int = Field(2000, ge=0)
    dashboard_auto_refreshes_per_hour: int = Field(12, ge=0, le=60)
    notes: str | None = Field(default=None, max_length=1000)


class EstimateLineItem(BaseModel):
    label: str
    monthly_gb: float
    monthly_cost_usd: float
    rationale: str


class EstimateResponse(BaseModel):
    mode: str = "estimate"
    app_name: str
    summary: str
    monthly_total_gb: float
    monthly_total_cost_usd: float
    low_estimate_usd: float
    high_estimate_usd: float
    line_items: list[EstimateLineItem]
    assumptions: list[str]
    cost_contract: str


class OptimizeRequest(BaseModel):
    app_name: str = Field("Target application", min_length=2, max_length=120)
    dql_override: str | None = Field(default=None, max_length=8000)
    notes: str | None = Field(default=None, max_length=1000)
    evidence_document_limit: int = Field(8, ge=1, le=30)
    post_to_slack: bool = False
    create_github_pr: bool = False
    use_demo_data: bool = False


class QueryRun(BaseModel):
    name: str
    status: str
    query: str
    note: str | None = None


class Finding(BaseModel):
    title: str
    severity: str
    impact: str
    recommendation: str
    annualized_savings_usd: float
    evidence: list[str] = Field(default_factory=list)


class ActionResult(BaseModel):
    name: str
    status: str
    detail: str
    url: str | None = None


class OptimizeResponse(BaseModel):
    mode: str = "optimize"
    app_name: str
    summary: str
    simulated: bool
    findings: list[Finding]
    recommendations: list[str]
    executed_queries: list[QueryRun]
    actions: list[ActionResult]
    artifacts: list[str]
    notes: list[str]
    raw_preview: dict = Field(default_factory=dict)


class AgentChatRequest(BaseModel):
    message: str = Field(..., min_length=2, max_length=6000)
    session_id: str = Field(default="clarity-web")
    user_id: str = Field(default="clarity-user")


class AgentChatResponse(BaseModel):
    response: str
    events_seen: int
