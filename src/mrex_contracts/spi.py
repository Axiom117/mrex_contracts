"""Behaviour contracts (SPI) for the M-REx microkernel.

Callers program against these protocols only - never against a concrete driver -
so real hardware, a headless MATLAB solver and an offline mock are
interchangeable (6.2 §2.3).

``IPlugin`` is deliberately absent from this first batch: it is the kernel's own
lifecycle handle and lands together with the L1 lifecycle state machine, so that
``initialize``/``start``/``stop``/``health_check`` match what the kernel actually
calls.
"""

from __future__ import annotations

from typing import Any, Protocol, runtime_checkable

from .frames import ManipulatorState, Pose6D, ToolState, TrajectoryPoint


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
