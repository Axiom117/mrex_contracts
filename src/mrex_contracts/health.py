"""Liveness contract returned by ``IPlugin.health_check()``.

The kernel polls this to decide whether a plugin is still usable or must be
quarantined as ``Faulted`` (Fault Guard). Keeping it a plain value object means
it can cross a process boundary unchanged and be logged verbatim.

Only the parts the spec pins down are here: "current internal state plus the most
recent error code". Anything richer (latency histograms, retry counters) belongs
to the plugin's own telemetry, not to the lifecycle contract.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class HealthState(str, Enum):
    """Coarse liveness of a plugin instance.

    ``str``-derived so it serializes as ``"ok"`` rather than an enum repr in
    logs, JSON and MessagePack envelopes.
    """

    OK = "ok"
    DEGRADED = "degraded"
    FAULTED = "faulted"


@dataclass(frozen=True, slots=True)
class HealthStatus:
    """Point-in-time health of one plugin.

    ``code`` is the most recent error identifier (stable, machine-readable);
    ``message`` is free-form detail for humans and never parsed.
    """

    state: HealthState
    code: str | None = None
    message: str | None = None

    @classmethod
    def ok(cls) -> "HealthStatus":
        return cls(HealthState.OK)

    @classmethod
    def faulted(cls, code: str, message: str | None = None) -> "HealthStatus":
        return cls(HealthState.FAULTED, code, message)

    @property
    def is_healthy(self) -> bool:
        """``True`` only for ``OK``; ``DEGRADED`` still needs attention."""
        return self.state is HealthState.OK
