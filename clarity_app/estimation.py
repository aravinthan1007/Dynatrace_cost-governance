"""Estimate mode for Clarity."""

from __future__ import annotations

from .config import AppConfig
from .models import EstimateLineItem
from .models import EstimateRequest
from .models import EstimateResponse


def estimate_observability_contract(
    request: EstimateRequest, config: AppConfig
) -> EstimateResponse:
    env_factor = max(len(request.environments), 1)
    daily_requests = request.avg_requests_per_second * 86400 * env_factor

    log_bytes_per_event = 700
    trace_bytes_per_span = 400
    metric_bytes_per_datapoint = 180

    daily_log_gb = (
        daily_requests * request.logs_per_request * log_bytes_per_event
    ) / (1024**3)
    daily_trace_gb = (
        daily_requests * request.trace_spans_per_request * trace_bytes_per_span
    ) / (1024**3)
    daily_metric_gb = (
        request.host_count
        * request.metrics_per_host_per_minute
        * 60
        * 24
        * metric_bytes_per_datapoint
        * env_factor
    ) / (1024**3)

    monthly_ingest_gb = (daily_log_gb + daily_trace_gb + daily_metric_gb) * 30.4
    retention_multiplier = max(request.retention_days / 30, 0.25)
    retention_gb = monthly_ingest_gb * retention_multiplier * 0.35

    query_scan_gb = monthly_ingest_gb * (
        (request.monthly_analyst_queries / 1000) * 0.07
        + (request.dashboard_auto_refreshes_per_hour / 24) * 0.15
        + 0.12
    )

    line_items = [
        EstimateLineItem(
            label="Ingest",
            monthly_gb=round(monthly_ingest_gb, 2),
            monthly_cost_usd=round(monthly_ingest_gb * config.cost_per_gb_usd, 2),
            rationale="Traffic, logs, spans, and host metrics define the baseline telemetry load.",
        ),
        EstimateLineItem(
            label="Retention",
            monthly_gb=round(retention_gb, 2),
            monthly_cost_usd=round(retention_gb * config.cost_per_gb_usd, 2),
            rationale="Longer retention increases the footprint carried forward for investigation and audit needs.",
        ),
        EstimateLineItem(
            label="Query Scan",
            monthly_gb=round(query_scan_gb, 2),
            monthly_cost_usd=round(query_scan_gb * config.cost_per_gb_usd, 2),
            rationale="Dashboards, ad hoc queries, and auto-refresh patterns drive read-side consumption.",
        ),
    ]

    total_cost = round(sum(item.monthly_cost_usd for item in line_items), 2)
    total_gb = round(sum(item.monthly_gb for item in line_items), 2)
    low_estimate = round(total_cost * 0.78, 2)
    high_estimate = round(total_cost * 1.32, 2)

    assumptions = [
        f"Estimate assumes {env_factor} active environment(s): {', '.join(request.environments)}.",
        "Cost model is directional and uses configurable $/GB rather than tenant-specific commercial terms.",
        "Metric density, trace cardinality, and dashboard refresh behavior are the biggest uncertainty drivers.",
        "The contract is intended to reduce bill shock, not replace a final Dynatrace commercial quote.",
    ]

    cost_contract = (
        f"For {request.app_name}, Clarity recommends planning around ${total_cost:,.2f}/month "
        f"with a defensible working range of ${low_estimate:,.2f} to ${high_estimate:,.2f}. "
        "The largest lever is read-side query behavior, so dashboard hygiene should be part of onboarding."
    )

    summary = (
        f"{request.app_name} is forecast to consume about {total_gb:,.0f} GB/month of observability activity, "
        f"which translates to an estimated ${total_cost:,.2f}/month before tenant-specific discounts or pricing rules."
    )

    return EstimateResponse(
        app_name=request.app_name,
        summary=summary,
        monthly_total_gb=total_gb,
        monthly_total_cost_usd=total_cost,
        low_estimate_usd=low_estimate,
        high_estimate_usd=high_estimate,
        line_items=line_items,
        assumptions=assumptions,
        cost_contract=cost_contract,
    )
