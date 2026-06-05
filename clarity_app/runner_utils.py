"""Utilities for invoking the ADK agent from the web app."""

from __future__ import annotations

from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

from .agent import app
from .config import get_config


_session_service = InMemorySessionService()
_config = get_config()
_runner = Runner(
    app=app,
    app_name=_config.app_name,
    session_service=_session_service,
)


async def run_agent_message(
    message: str, *, session_id: str, user_id: str
) -> tuple[str, int]:
    session = await _session_service.get_session(
        app_name=_config.app_name, user_id=user_id, session_id=session_id
    )
    if session is None:
        await _session_service.create_session(
            app_name=_config.app_name, user_id=user_id, session_id=session_id
        )

    content = types.Content(
        role="user", parts=[types.Part.from_text(text=message)]
    )
    final_text = ""
    count = 0
    async for event in _runner.run_async(
        user_id=user_id, session_id=session_id, new_message=content
    ):
        count += 1
        if event.content and event.content.parts:
            for part in event.content.parts:
                if part.text:
                    final_text = part.text

    return final_text or "No textual response returned.", count
