"""Deterministic experiment runner for Aegis."""

from __future__ import annotations

import time
from typing import Any

from .actions import set_chaos
from .config import AegisConfig
from .config import get_config
from .dynatrace import get_burn_rate
from .dynatrace import send_event
from .events import event_bus


def run_experiment(
    target: str,
    latency_ms: int,
    burn_abort: float = 10.0,
    poll_seconds: int = 3,
    max_duration_s: int = 120,
    error_rate: float = 0.0,
    *,
    config: AegisConfig | None = None,
) -> dict[str, Any]:
    """Inject a fault, poll burn rate, and abort in deterministic code."""

    config = config or get_config()
    start = time.time()
    peak = 0.0
    aborted = False
    timeline: list[dict[str, float]] = []

    send_event("Aegis experiment START", {"target": target, "latency_ms": latency_ms}, config=config)
    event_bus.publish(
        {
            "type": "reasoning",
            "phase": "run",
            "text": f"Injecting {latency_ms}ms latency on {target} and watching burn every {poll_seconds}s.",
        }
    )
    set_chaos(target=target, latency_ms=latency_ms, error_rate=error_rate, config=config)

    try:
        while time.time() - start < max_duration_s:
            burn = get_burn_rate(config)
            elapsed = round(time.time() - start, 1)
            peak = max(peak, burn)
            sample = {"t": elapsed, "burn": burn}
            timeline.append(sample)
            event_bus.publish({"type": "burn", "burn": burn, "t": elapsed, "threshold": burn_abort})
            if burn >= burn_abort:
                aborted = True
                set_chaos(target=target, latency_ms=0, error_rate=0.0, config=config)
                send_event(
                    "Aegis ABORT",
                    {"target": target, "burn": round(burn, 2), "threshold": burn_abort},
                    config=config,
                )
                event_bus.publish(
                    {
                        "type": "abort",
                        "burn": burn,
                        "threshold": burn_abort,
                        "text": f"Abort triggered because burn {burn:.2f} exceeded threshold {burn_abort:.2f}.",
                    }
                )
                break
            time.sleep(poll_seconds)
    finally:
        set_chaos(target=target, latency_ms=0, error_rate=0.0, config=config)
        if not aborted:
            send_event("Aegis experiment END", {"target": target, "peak_burn": round(peak, 2)}, config=config)
            event_bus.publish(
                {
                    "type": "reasoning",
                    "phase": "scorecard",
                    "text": f"Experiment completed without abort. Peak burn was {peak:.2f}.",
                }
            )

    return {
        "aborted": aborted,
        "peak_burn": round(peak, 3),
        "duration_s": round(time.time() - start, 1),
        "timeline": timeline,
        "target": target,
        "latency_ms": latency_ms,
        "burn_abort": burn_abort,
    }
