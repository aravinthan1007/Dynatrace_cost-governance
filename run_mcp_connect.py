"""Start the Dynatrace MCP server, create a session, and list tools.

This script will:
- load `.env` into the process env
- instantiate a `McpToolset` using `StdioConnectionParams` (npx)
- fetch and print the list of tools exposed by the MCP server
- print the low-level `ClientSession` methods available

Use it to confirm connectivity and inspect exposed metrics/tools.
"""
import asyncio
import logging
import os
import shutil
import sys

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def load_env_file(path=".env"):
    if not os.path.exists(path):
        return
    with open(path, "r", encoding="utf-8") as f:
        for raw in f:
            line = raw.strip()
            if not line or line.startswith("#"):
                continue
            parts = line.split("=", 1)
            if len(parts) != 2:
                continue
            name = parts[0].strip()
            val = parts[1].strip().strip('"')
            os.environ[name] = val


def build_dynatrace_env():
    env = {
        "DT_ENVIRONMENT": os.environ.get("DT_ENVIRONMENT", ""),
        "DT_GRAIL_QUERY_BUDGET_GB": "5",
    }
    # Only forward configured auth vars so the server can fall back to OAuth.
    for key in ("DT_PLATFORM_TOKEN", "DT_API_TOKEN"):
        value = os.environ.get(key, "").strip()
        if value:
            env[key] = value
    return env


async def main():
    load_env_file()

    # Resolve npx path on Windows reliably
    npx_path = shutil.which("npx") or shutil.which("npx.cmd") or shutil.which("npx.ps1") or "npx"

    # Import MCP-related classes lazily so the script can give a useful
    # error message if packages are missing.
    try:
        from google.adk.tools.mcp_tool import McpToolset, StdioConnectionParams
        from mcp import StdioServerParameters
    except Exception as e:
        logger.exception("Required MCP/ADK packages not available: %s", e)
        sys.exit(2)

    if "DT_ENVIRONMENT" not in os.environ:
        logger.error("DT_ENVIRONMENT not set in environment")
        # continue anyway; MCP server startup will fail without it
    elif "DT_PLATFORM_TOKEN" not in os.environ and "DT_API_TOKEN" not in os.environ:
        logger.info("No Dynatrace token configured; MCP server will use OAuth if supported")

    server_params = StdioServerParameters(
        command=npx_path,
        args=["-y", "@dynatrace-oss/dynatrace-mcp-server"],
        env=build_dynatrace_env(),
    )

    conn = StdioConnectionParams(server_params=server_params, timeout=60.0)
    toolset = McpToolset(connection_params=conn)

    # Get ADK-wrapped tools (this will create a session and query the server)
    try:
        tools = await toolset.get_tools()
        logger.info("Retrieved %d tools from MCP server", len(tools))
        for t in tools:
            try:
                schema = None
                raw = getattr(t, "raw_mcp_tool", None)
                if raw is not None and hasattr(raw, "inputSchema"):
                    schema = raw.inputSchema
                print(f"- {t.name}: {t.description} | inputSchema={schema}")
            except Exception:
                print(f"- {t.name}: (unable to get metadata)")
    except Exception as e:
        logger.exception("Failed to get tools from MCP server: %s", e)

    # Also create a low-level session to introspect methods.
    try:
        sess = await toolset._mcp_session_manager.create_session()
        print("\nClientSession methods:")
        methods = [m for m in dir(sess) if not m.startswith("_")]
        print(", ".join(sorted(methods)))

        try:
            tl = await sess.list_tools()
            print(f"\nLow-level list_tools returned {len(tl.tools)} tools")
            for tool in tl.tools[:20]:
                print(f"  * {tool.name} -- {getattr(tool, 'description', '')}")
        except Exception as e:
            logger.warning("Low-level list_tools failed: %s", e)
    except Exception as e:
        logger.exception("Failed to create low-level MCP session: %s", e)


if __name__ == "__main__":
    asyncio.run(main())
