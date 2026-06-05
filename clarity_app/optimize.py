"""Optimize mode for Clarity."""

from __future__ import annotations

from datetime import UTC
from datetime import datetime
import json
from typing import Any

from .actions import open_github_pr
from .actions import post_slack_message
from .actions import write_local_report
from .config import AppConfig
from .dynatrace_mcp import DynatraceMcpClient
from .dynatrace_mcp import DynatraceToolResult
from .dynatrace_mcp import extract_rows
from .models import ActionResult
from .models import Finding
from .models import OptimizeRequest
from .models import OptimizeResponse
from .models import QueryRun


QUERY_CANDIDATES: list[tuple[str, str]] = [
    (
        "query_cost_drivers",
        """
fetch dt.system.events
| filter event.kind == "QUERY_EXECUTION_EVENT"
| summarize scanned = sum(scanned_bytes), runs = count(), by:{query_string, user}
| sort scanned desc
| limit 5
""".strip(),
    ),
    (
        "billing_usage",
        """
timeseries bytes = sum(builtin:billing.log.query.usage), interval:1h
""".strip(),
    ),
]


def _safe_number(value: Any, default: float = 0.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _driver_name(row: dict[str, Any]) -> str:
    for key in ("query_string", "query", "metric", "name", "user"):
        value = row.get(key)
        if value:
            return str(value)
    return "Unnamed cost driver"


def _render_markdown_report(
    app_name: str, summary: str, findings: list[Finding], notes: list[str]
) -> str:
    lines = [
        f"# Clarity Recommendation - {app_name}",
        "",
        f"Generated: {datetime.now(UTC).isoformat()}",
        "",
        "## Summary",
        "",
        summary,
        "",
        "## Findings",
        "",
    ]
    for finding in findings:
        lines.extend(
            [
                f"### {finding.title}",
                f"- Severity: {finding.severity}",
                f"- Annualized savings: ${finding.annualized_savings_usd:,.2f}",
                f"- Impact: {finding.impact}",
                f"- Recommendation: {finding.recommendation}",
                "",
            ]
        )
        if finding.evidence:
            lines.append("Evidence:")
            for item in finding.evidence:
                lines.append(f"- {item}")
            lines.append("")

    if notes:
        lines.append("## Notes")
        lines.append("")
        for note in notes:
            lines.append(f"- {note}")
    return "\n".join(lines)


def _fallback_findings(app_name: str, config: AppConfig) -> OptimizeResponse:
    findings = [
        Finding(
            title="Auto-refresh dashboard is overscanning telemetry",
            severity="high",
            impact=(
                "A single always-on dashboard pattern can dominate read-side consumption "
                "and make monthly observability cost feel unpredictable."
            ),
            recommendation=(
                "Reduce refresh frequency, pre-aggregate hot metrics, and move long lookback "
                "queries out of high-frequency operational dashboards."
            ),
            annualized_savings_usd=round(520 * 12, 2),
            evidence=[
                "No validated tenant query was available, so Clarity returned a demo-safe recommendation.",
                "This fallback still mirrors the intended workflow and action outputs.",
            ],
        ),
        Finding(
            title="Zombie telemetry stream with low reference value",
            severity="medium",
            impact=(
                "A telemetry stream can keep costing money even after teams stop using it in "
                "dashboards, SLOs, or ad hoc investigations."
            ),
            recommendation=(
                "Tag ownership, confirm dashboard and alert references, then lower retention "
                "or disable collection for streams with no active consumer."
            ),
            annualized_savings_usd=round(310 * 12, 2),
            evidence=[
                "This is a generated placeholder finding because live Dynatrace evidence was unavailable.",
            ],
        ),
    ]
    recommendations = [
        "Run the optimize flow against a live Dynatrace tenant to replace the simulated findings.",
        "Start with one high-cost dashboard and one candidate zombie stream for the demo.",
    ]
    notes = [
        "Fallback mode keeps the product demonstrable when tenant-specific DQL fields differ from the defaults.",
        f"Configured directional cost rate: ${config.cost_per_gb_usd:.2f}/GB.",
    ]
    report = _render_markdown_report(
        app_name,
        "Clarity returned demo-safe findings because live Dynatrace evidence was unavailable.",
        findings,
        notes,
    )
    local_report = write_local_report(config, f"{app_name} fallback report", report)
    return OptimizeResponse(
        app_name=app_name,
        summary="Clarity prepared a demo-safe optimization narrative because live tenant evidence was unavailable.",
        simulated=True,
        findings=findings,
        recommendations=recommendations,
        executed_queries=[],
        actions=[],
        artifacts=[str(local_report)],
        notes=notes,
        raw_preview={},
    )


def _build_findings_from_rows(
    rows: list[dict[str, Any]], config: AppConfig
) -> list[Finding]:
    findings: list[Finding] = []
    for row in rows[:3]:
        scanned_value = (
            _safe_number(row.get("scanned"))
            or _safe_number(row.get("bytes"))
            or _safe_number(row.get("value"))
        )
        scanned_gb = scanned_value / (1024**3) if scanned_value > 10_000 else scanned_value
        annualized = max(scanned_gb * config.cost_per_gb_usd * 12, 120.0)
        findings.append(
            Finding(
                title=f"High-cost driver: {_driver_name(row)[:72]}",
                severity="high" if annualized > 1200 else "medium",
                impact=(
                    "This cost driver appears repeatedly enough to shape monthly read-side consumption."
                ),
                recommendation=(
                    "Rewrite the query to narrow the time window, switch to pre-aggregated metrics, "
                    "or reduce dashboard refresh frequency."
                ),
                annualized_savings_usd=round(annualized, 2),
                evidence=[
                    f"Observed row: {json.dumps(row, default=str)[:220]}",
                    "Recommendation generated from the top cost driver detected in Dynatrace query usage data.",
                ],
            )
        )
    return findings


async def _try_query(
    client: DynatraceMcpClient, name: str, query: str
) -> tuple[QueryRun, DynatraceToolResult | None]:
    verify = await client.verify_dql(query)
    if verify.is_error:
        return (
            QueryRun(
                name=name,
                status="verify_failed",
                query=query,
                note=verify.text or "Dynatrace rejected the candidate DQL.",
            ),
            None,
        )
    execute = await client.execute_dql(query)
    if execute.is_error:
        return (
            QueryRun(
                name=name,
                status="execute_failed",
                query=query,
                note=execute.text or "Execution failed after verification.",
            ),
            execute,
        )
    return (
        QueryRun(name=name, status="ok", query=query, note="Validated and executed."),
        execute,
    )


async def run_optimize_mode(
    request: OptimizeRequest, config: AppConfig
) -> OptimizeResponse:
    if request.use_demo_data or not config.has_dynatrace:
        return _fallback_findings(request.app_name, config)

    try:
        async with DynatraceMcpClient(config) as client:
            tool_catalog = await client.list_tools()
            executed_queries: list[QueryRun] = []
            tool_names = {tool["name"] for tool in tool_catalog}
            raw_preview: dict[str, Any] = {"tools": sorted(tool_names)}

            rows: list[dict[str, Any]] = []
            selected_text = ""
            queries = (
                [("custom_query", request.dql_override)]
                if request.dql_override
                else QUERY_CANDIDATES
            )

            for name, query in queries:
                run, result = await _try_query(client, name, query)
                executed_queries.append(run)
                if result and not result.is_error:
                    rows = extract_rows(result.structured_content or result.raw)
                    selected_text = result.text
                    raw_preview[name] = result.raw
                    if rows or result.text:
                        break

            findings = _build_findings_from_rows(rows, config)
            notes: list[str] = []

            if "list_documents" in tool_names:
                docs = await client.list_documents()
                raw_preview["documents"] = docs.raw
                if docs.text:
                    notes.append(
                        "Dynatrace documents were discoverable, which can support dashboard-reference correlation."
                    )

            if not findings:
                fallback = _fallback_findings(request.app_name, config)
                fallback.executed_queries = executed_queries
                fallback.raw_preview = raw_preview
                fallback.notes.append(
                    "Live Dynatrace queries ran but did not return a parseable result set for the default finding builder."
                )
                return fallback

            summary = (
                f"Clarity found {len(findings)} optimization opportunity(ies) for {request.app_name} "
                "and translated them into concrete cost/value actions."
            )
            recommendations = [finding.recommendation for finding in findings]
            if selected_text:
                notes.append(
                    "At least one Dynatrace tool returned plain-text evidence, which was preserved in the raw preview."
                )
            if request.dql_override:
                notes.append("A user-supplied DQL override was used for this analysis.")

            report = _render_markdown_report(
                request.app_name, summary, findings, notes
            )
            local_report = write_local_report(
                config, f"{request.app_name} optimize report", report
            )

            actions: list[ActionResult] = []
            if request.post_to_slack:
                slack_body = "\n".join(
                    f"- {finding.title}: save about ${finding.annualized_savings_usd:,.0f}/year"
                    for finding in findings
                )
                actions.append(
                    await post_slack_message(
                        config,
                        f"Clarity finding for {request.app_name}",
                        f"{summary}\n\n{slack_body}",
                    )
                )

            if request.create_github_pr:
                actions.append(
                    await open_github_pr(
                        config,
                        f"{request.app_name} observability recommendation",
                        report,
                    )
                )

            return OptimizeResponse(
                app_name=request.app_name,
                summary=summary,
                simulated=False,
                findings=findings,
                recommendations=recommendations,
                executed_queries=executed_queries,
                actions=actions,
                artifacts=[str(local_report)],
                notes=notes,
                raw_preview=raw_preview,
            )
    except Exception as exc:
        fallback = _fallback_findings(request.app_name, config)
        fallback.notes.append(f"Live optimize mode failed and fell back to demo data: {exc}")
        return fallback
