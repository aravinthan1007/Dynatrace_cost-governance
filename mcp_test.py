"""Micro test helper for Dynatrace MCP.

Checks that `npx` is available, required Dynatrace env vars exist,
and that `google.adk` / `mcp` imports can be resolved. If imports exist
it will attempt to construct the `McpToolset` object (does not start it).
"""
import logging
import os
import shutil
import subprocess
import sys

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def load_env_file(path=".env"):
    if not os.path.exists(path):
        return
    with open(path, "r", encoding="utf-8") as handle:
        for raw in handle:
            line = raw.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip().strip('"'))


def check_env_vars():
    required = ["DT_ENVIRONMENT"]
    missing = [k for k in required if k not in os.environ]
    if missing:
        logger.error("Missing required environment variables: %s", ", ".join(missing))
        return False
    if "DT_PLATFORM_TOKEN" in os.environ or "DT_API_TOKEN" in os.environ:
        logger.info("Environment variables present")
    else:
        logger.info("DT_ENVIRONMENT present; Dynatrace MCP can use OAuth fallback")
    return True


def check_npx():
    npx_path = shutil.which("npx") or shutil.which("npx.cmd") or shutil.which("npx.ps1")
    if not npx_path:
        logger.error("npx not found in PATH")
        return False
    try:
        p = subprocess.run([npx_path, "--version"], capture_output=True, text=True, timeout=10)
        if p.returncode == 0:
            logger.info("npx available: %s", p.stdout.strip())
            return True
        logger.error("npx returned non-zero exit: %s", p.returncode)
        return False
    except Exception as e:
        logger.error("npx check failed: %s", e)
        return False


def try_import_adk():
    try:
        from google.adk.agents import LlmAgent  # noqa: F401
        from google.adk.tools.mcp_tool import McpToolset, StdioConnectionParams  # noqa: F401
        from mcp import StdioServerParameters  # noqa: F401
        logger.info("Imported google.adk and mcp modules successfully")
        return True
    except Exception as e:
        logger.warning("Import google.adk/mcp failed: %s", e)
        return False


def instantiate_mcp_toolset():
    from google.adk.tools.mcp_tool import McpToolset, StdioConnectionParams
    from mcp import StdioServerParameters

    env = {
        "DT_ENVIRONMENT": os.environ["DT_ENVIRONMENT"],
        "DT_GRAIL_QUERY_BUDGET_GB": "5",
    }
    for key in ("DT_PLATFORM_TOKEN", "DT_API_TOKEN"):
        value = os.environ.get(key, "").strip()
        if value:
            env[key] = value

    dynatrace_tools = McpToolset(
        connection_params=StdioConnectionParams(
            server_params=StdioServerParameters(
                command="npx",
                args=["-y", "@dynatrace-oss/dynatrace-mcp-server"],
                env=env,
            )
        )
    )
    logger.info("Constructed McpToolset: %s", type(dynatrace_tools))
    return dynatrace_tools


def main():
    load_env_file()
    ok = check_npx()
    if not ok:
        logger.error("npx not available; cannot run MCP server via npx")
    if not check_env_vars():
        logger.error("Missing env vars; tests that require DT_ENVIRONMENT will be skipped")
    imported = try_import_adk()
    if imported:
        try:
            instantiate_mcp_toolset()
            logger.info("McpToolset instantiated successfully (no start attempted)")
            sys.exit(0)
        except Exception as e:
            logger.exception("Failed to instantiate McpToolset: %s", e)
            sys.exit(2)
    else:
        logger.warning("google.adk not installed; created fallback checks only")
        sys.exit(0)


if __name__ == "__main__":
    main()
