import os
from pathlib import Path
import subprocess
import shutil
import pytest


def _load_env_file():
    env_file = Path(".env")
    if not env_file.exists():
        return
    for raw in env_file.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"'))


def test_npx_present():
    npx_path = shutil.which("npx") or shutil.which("npx.cmd") or shutil.which("npx.ps1")
    if not npx_path:
        pytest.skip("npx not found in PATH")
    p = subprocess.run([npx_path, "--version"], capture_output=True, text=True)
    assert p.returncode == 0, f"npx not available: {p.stderr or p.stdout}"


def test_env_vars_present():
    _load_env_file()
    if "DT_ENVIRONMENT" not in os.environ:
        pytest.skip("DT_ENVIRONMENT not set")
    assert os.environ.get("DT_ENVIRONMENT")
    if "DT_PLATFORM_TOKEN" in os.environ or "DT_API_TOKEN" in os.environ:
        assert os.environ.get("DT_PLATFORM_TOKEN") or os.environ.get("DT_API_TOKEN")


def test_google_adk_import():
    try:
        import google.adk  # noqa: F401
    except Exception as e:
        pytest.skip(f"google.adk not installed: {e}")


def test_instantiate_mcp_toolset():
    _load_env_file()
    try:
        from google.adk.tools.mcp_tool import McpToolset, StdioConnectionParams
        from mcp import StdioServerParameters
    except Exception as e:
        pytest.skip(f"Required packages not installed: {e}")

    env = {
        "DT_ENVIRONMENT": os.environ.get("DT_ENVIRONMENT", ""),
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
    assert dynatrace_tools is not None
