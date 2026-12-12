"""Behaviour contracts (SPI) for the M-REx microkernel.

These are the interfaces that plugins and other components must implement or use to interact with the microkernel. Callers program against these protocols only - never against a concrete driver - so real hardware, a headless MATLAB solver and an offline mock are interchangeable (6.2 §2.3).

``IPlugin`` and ``KernelContext`` are the lifecycle pair. Only the members the spec fixes are declared here: the L2 service handles (blackboard, event bus, artifact store) become ``KernelContext`` members once T-C1..C3 define them, which is an additive MINOR change because the kernel is the sole implementer and plugins are only consumers. ``IPlugin`` itself is the opposite case - every plugin implements it - so its four methods are fixed now and must not grow casually.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Mapping, Protocol, runtime_checkable

from .frames import ManipulatorState, Pose6D, ToolState, TrajectoryPoint
from .health import HealthStatus


@runtime_checkable
class IManipulatorDriver(Protocol):
    """Multi-axis motion executor, hiding the transport below it.

    Implemented by real drivers (``MicrosupportTcpDriver``, ``Ur3eDriver``) and by
    ``MockManipulatorDriver``; the caller cannot tell them apart.
    """

    def connect(self) -> bool:
        """Open the link to the controller. Returns ``True`` on success."""

    def disconnect(self) -> None:
        """Close the link. Must be safe to call twice."""

    def set_servo_enabled(self, enabled: bool) -> bool:
        """Enable or de-energise the drives."""

    def stream_trajectory_point(self, point: TrajectoryPoint) -> bool:
        """Send one setpoint for this control cycle.

        When ``point.override_flag`` is set the executor must abort the in-flight
        interpolation and cut over to the new target.
        """

    def get_state(self) -> ManipulatorState:
        """Latest encoder feedback (normally read from the conflated mirror)."""

    def emergency_stop(self) -> None:
        """Highest-priority stop, bypassing the normal queue."""


@runtime_checkable
class IEndEffectorDriver(Protocol):
    """Discrete-state end effector: magnetic lock, pneumatic clamp, pump."""

    def set_mode(self, mode: str, params: dict[str, Any] | None = None) -> bool:
        """Perform a named action.

        The driver owns the hardware mapping (``"lock"`` -> 0 deg, ``"release"``
        -> 180 deg), so no hardware-specific numbers leak upward.
        """

    def get_status(self) -> dict[str, Any]:
        """Current state, e.g. ``{"locked": True, "settled": True}``."""

    def reset(self) -> None:
        """Return to the safe default state."""


@runtime_checkable
class IKinematicModel(Protocol):
    """Standard call surface for a generated kinematics package.

    Produced offline by ``mrex_kinematic_engine`` and registered in the artifact
    store; consumed by the planner and the evaluator through this one interface.
    """

    def get_model_info(self) -> dict[str, Any]:
        """Metadata: ``assembly_id``, dof type (e.g. ``"3T2R"``), joint limits."""

    def forward_kinematics(self, joint_positions: list[float]) -> Pose6D | ToolState:
        """Joint displacements -> tip pose."""

    def inverse_kinematics(
        self, target: Pose6D | ToolState, q_seed: list[float] | None = None
    ) -> tuple[list[float], bool]:
        """Target pose -> ``(joint displacements, is_reachable)``."""

    def compute_jacobian(self, joint_positions: list[float]) -> list[list[float]]:
        """Jacobian at the given configuration."""


@runtime_checkable
class KernelContext(Protocol):
    """What the kernel hands a plugin at ``initialize`` time.

    Deliberately narrow. The three L2 handles are absent until their services
    exist; adding them later is a MINOR contract change because only the kernel
    implements this protocol.
    """

    plugin_id: str
    """Stable id from the plugin's manifest, for logs and run snapshots."""

    config: Mapping[str, Any]
    """Plugin-scoped configuration, already validated against its config schema."""

    contracts_dir: Path
    """Absolute contract root: the injected ``MREX_CONTRACTS_DIR``, else the package snapshot."""


@runtime_checkable
class IPlugin(Protocol):
    """Lifecycle every plugin implements, whatever its runtime.

    The kernel drives it ``initialize`` -> ``start`` -> ``stop``; ``stop`` must be
    idempotent and must release every handle (sockets, serial ports, subprocesses)
    so a plugin can be reloaded in place.
    """

    def initialize(self, context: KernelContext) -> None:
        """Inject configuration and handles, pre-check resources.

        Must not start threads or child processes; that is ``start``'s job, so a
        plugin can be resolved without being activated.
        """

    def start(self) -> None:
        """Activate: open links, spawn workers, begin streaming."""

    def stop(self) -> None:
        """Release everything. Safe to call twice, in any state."""

    def health_check(self) -> HealthStatus:
        """Current liveness plus the most recent error code."""
