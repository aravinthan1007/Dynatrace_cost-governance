"""FastAPI entrypoint for the Clarity web application."""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI
from fastapi import HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .config import get_config
from .estimation import estimate_observability_contract
from .models import AgentChatRequest
from .models import AgentChatResponse
from .models import EstimateRequest
from .models import OptimizeRequest
from .optimize import run_optimize_mode
from .runner_utils import run_agent_message


BASE_DIR = Path(__file__).resolve().parent.parent
STATIC_DIR = BASE_DIR / "static"
config = get_config()

app = FastAPI(title="Clarity", version="0.1.0")
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.get("/")
async def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/api/health")
async def health() -> dict:
    return {
        "status": "ok",
        "app": config.app_name,
        "dynatrace_configured": config.has_dynatrace,
        "slack_configured": config.has_slack,
        "github_configured": config.has_github,
    }


@app.post("/api/estimate")
async def estimate(request: EstimateRequest) -> dict:
    response = estimate_observability_contract(request, config)
    return response.model_dump(mode="json")


@app.post("/api/optimize")
async def optimize(request: OptimizeRequest) -> dict:
    response = await run_optimize_mode(request, config)
    return response.model_dump(mode="json")


@app.post("/api/agent/ask", response_model=AgentChatResponse)
async def agent_chat(request: AgentChatRequest) -> AgentChatResponse:
    try:
        text, event_count = await run_agent_message(
            request.message,
            session_id=request.session_id,
            user_id=request.user_id,
        )
        return AgentChatResponse(response=text, events_seen=event_count)
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=(
                "Agent execution failed. Check Gemini credentials and runtime "
                f"configuration. Underlying error: {exc}"
            ),
        ) from exc
