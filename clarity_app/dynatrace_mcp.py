"""Dynatrace MCP session helpers."""

from __future__ import annotations

from dataclasses import dataclass
import shutil
from typing import Any

from google.adk.tools.mcp_tool import McpToolset
from google.adk.tools.mcp_tool import StdioConnectionParams
from mcp import StdioServerParameters

from .config import AppConfig


@dataclass(slots=True)
class DynatraceToolResult:
    tool_name: str
    is_error: bool
    text: str
    structured_content: dict[str, Any] | None
    raw: dict[str, Any]


class DynatraceMcpClient:
    def __init__(self, config: AppConfig):
        self._config = config
        self._toolset: McpToolset | None = None
        self._session = None
        self._tool_schemas: dict[str, dict[str, Any]] = {}

    async def __aenter__(self) -> "DynatraceMcpClient":
        await self.connect()
        return self

    async def __aexit__(self, exc_type, exc, tb) -> None:
        await self.close()

    async def connect(self) -> None:
        if self._session is not None:
            return
        if not self._config.has_dynatrace:
            raise RuntimeError("DT_ENVIRONMENT is not configured.")

        env = {"DT_ENVIRONMENT": self._config.dt_environment}
        if self._config.dt_platform_token:
            env["DT_PLATFORM_TOKEN"] = self._config.dt_platform_token
        if self._config.dt_api_token:
            env["DT_API_TOKEN"] = self._config.dt_api_token
        if self._config.disable_dynatrace_telemetry:
            env["DT_MCP_DISABLE_TELEMETRY"] = "true"

        npx_path = (
            shutil.which("npx.cmd")
            or shutil.which("npx")
            or shutil.which("npx.ps1")
            or "npx"
        )
        params = StdioServerParameters(
            command=npx_path,
            args=["-y", "@dynatrace-oss/dynatrace-mcp-server"],
            env=env,
        )
        self._toolset = McpToolset(
            connection_params=StdioConnectionParams(
                server_params=params, timeout=self._config.mcp_timeout_seconds
            )
        )
        self._session = await self._toolset._mcp_session_manager.create_session()

    async def close(self) -> None:
        if self._toolset is not None:
            await self._toolset.close()
        self._toolset = None
        self._session = None
        self._tool_schemas = {}

    async def list_tools(self) -> list[dict[str, Any]]:
        await self.connect()
        tool_result = await self._session.list_tools()
        tools = []
        for tool in tool_result.tools:
            dumped = tool.model_dump(mode="json")
            self._tool_schemas[tool.name] = dumped.get("inputSchema") or {}
            tools.append(dumped)
        return tools

    async def call_tool(
        self, name: str, arguments: dict[str, Any] | None = None
    ) -> DynatraceToolResult:
        await self.connect()
        result = await self._session.call_tool(name, arguments or {})
        text = []
        for item in result.content:
            if hasattr(item, "text") and item.text:
                text.append(item.text)
            else:
                text.append(str(item))
        return DynatraceToolResult(
            tool_name=name,
            is_error=result.isError,
            text="\n".join(text).strip(),
            structured_content=result.structuredContent,
            raw=result.model_dump(mode="json"),
        )

    async def verify_dql(self, query: str) -> DynatraceToolResult:
        tool_name, args = await self._build_query_call("verify_dql", query)
        return await self.call_tool(tool_name, args)

    async def execute_dql(self, query: str) -> DynatraceToolResult:
        tool_name, args = await self._build_query_call("execute_dql", query)
        return await self.call_tool(tool_name, args)

    async def list_documents(self) -> DynatraceToolResult:
        return await self.call_tool("list_documents", {})

    async def read_document(self, identifier: str) -> DynatraceToolResult:
        await self.list_tools()
        schema = self._tool_schemas.get("read_document", {})
        properties = schema.get("properties", {})
        args = {}
        for candidate in ("id", "document_id", "uri", "name"):
            if candidate in properties:
                args[candidate] = identifier
                break
        return await self.call_tool("read_document", args)

    async def _build_query_call(
        self, tool_name: str, query: str
    ) -> tuple[str, dict[str, Any]]:
        await self.list_tools()
        schema = self._tool_schemas.get(tool_name, {})
        properties = schema.get("properties", {})
        args: dict[str, Any] = {}

        for candidate in ("query", "dql", "statement", "text"):
            if candidate in properties:
                args[candidate] = query
                break
        if not args:
            args["query"] = query

        if "from" in properties and "from" not in args:
            args["from"] = "-30d"
        if "to" in properties and "to" not in args:
            args["to"] = "now"
        if "timezone" in properties and "timezone" not in args:
            args["timezone"] = "UTC"
        return tool_name, args


def extract_rows(payload: Any) -> list[dict[str, Any]]:
    if payload is None:
        return []
    if isinstance(payload, list):
        if payload and all(isinstance(item, dict) for item in payload):
            return payload
        for item in payload:
            rows = extract_rows(item)
            if rows:
                return rows
        return []
    if isinstance(payload, dict):
        for key in (
            "records",
            "rows",
            "items",
            "data",
            "result",
            "values",
            "tables",
        ):
            if key in payload:
                rows = extract_rows(payload[key])
                if rows:
                    return rows
        if payload and all(isinstance(v, (str, int, float, bool, type(None))) for v in payload.values()):
            return [payload]
    return []
