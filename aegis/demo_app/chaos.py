"""Chaos controls and recent request metrics for the demo app."""

from __future__ import annotations

from collections import deque
from dataclasses import asdict
from dataclasses import dataclass
from datetime import UTC
from datetime import datetime
import random
import threading
from typing import Any

from fastapi import HTTPException


@dataclass(slots=True)
class ChaosState:
    target: str = "payment->store"
    latency_ms: int = 0
    error_rate: float = 0.0


@dataclass(slots=True)
class RequestSample:
    service: str
    started_at: datetime
    duration_ms: float
    ok: bool


_chaos_lock = threading.Lock()
_chaos_state = ChaosState()
_samples_lock = threading.Lock()
_recent_samples: deque[RequestSample] = deque(maxlen=5000)


def get_chaos_state() -> dict[str, Any]:
    with _chaos_lock:
        return asdict(_chaos_state)


def set_chaos_state(target: str, latency_ms: int, error_rate: float) -> dict[str, Any]:
    with _chaos_lock:
        _chaos_state.target = target
        _chaos_state.latency_ms = max(latency_ms, 0)
        _chaos_state.error_rate = min(max(error_rate, 0.0), 1.0)
        return asdict(_chaos_state)


async def apply_payment_to_store_chaos() -> None:
    with _chaos_lock:
        state = ChaosState(
            target=_chaos_state.target,
            latency_ms=_chaos_state.latency_ms,
            error_rate=_chaos_state.error_rate,
        )

    if state.target != "payment->store":
        return

    if state.latency_ms > 0:
        import asyncio

        await asyncio.sleep(state.latency_ms / 1000.0)

    if state.error_rate > 0.0 and random.random() < state.error_rate:
        raise HTTPException(status_code=503, detail="Injected dependency failure")


def record_request(service: str, duration_ms: float, ok: bool) -> None:
    with _samples_lock:
        _recent_samples.append(
            RequestSample(
                service=service,
                started_at=datetime.now(UTC),
                duration_ms=duration_ms,
                ok=ok,
            )
        )


def summarize_recent(service: str, window_seconds: int, threshold_ms: int) -> dict[str, Any]:
    cutoff = datetime.now(UTC).timestamp() - window_seconds
    with _samples_lock:
        samples = [
            sample
            for sample in list(_recent_samples)
            if sample.service == service and sample.started_at.timestamp() >= cutoff
        ]

    total = len(samples)
    bad = 0
    for sample in samples:
        if (not sample.ok) or sample.duration_ms > threshold_ms:
            bad += 1

    bad_ratio = (bad / total) if total else 0.0
    return {
        "service": service,
        "window_seconds": window_seconds,
        "threshold_ms": threshold_ms,
        "total": total,
        "bad": bad,
        "bad_ratio": bad_ratio,
    }
