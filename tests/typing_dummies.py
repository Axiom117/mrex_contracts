"""Typed reference implementations, checked by mypy in ``tests/test_typing.py``.

The assignments below are the assertion: if any dummy stops conforming to its
Protocol - a renamed parameter, a wrong return type, a missing method - mypy
rejects the file. ``isinstance`` checks in ``tests/test_spi.py`` cover the runtime
half of the same contract.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any, Mapping

from mrex_contracts import (
    HealthState,
    HealthStatus,
    IEndEffectorDriver,
    IKinematicModel,
    IManipulatorDriver,
    IPlugin,
    KernelContext,
    ManipulatorState,
    Pose6D,
    ToolState,
    TrajectoryPoint,
)


class DemoContext:
    def __init__(self, plugin_id: str, config: dict[str, Any], contracts_dir: Path) -> None:
        self.plugin_id: str = plugin_id
        # Protocol attributes are invariant, so implementations must use the
        # declared type (Mapping), not the concrete dict.
        self.config: Mapping[str, Any] = config
        self.contracts_dir: Path = contracts_dir


class DemoPlugin:
    def __init__(self) -> None:
        self._ctx: KernelContext | None = None
        self._started = False

    def initialize(self, context: KernelContext) -> None:
        self._ctx = context

    def start(self) -> None:
        self._started = True

    def stop(self) -> None:
        self._started = False

    def health_check(self) -> HealthStatus:
        if self._ctx is None:
            return HealthStatus.faulted("E_NOT_INITIALIZED", "initialize was not called")
        return HealthStatus(HealthState.OK)


class DemoDriver:
    def __init__(self) -> None:
        self._state = ManipulatorState()

    def connect(self) -> bool:
        return True

    def disconnect(self) -> None:
        return None

    def set_servo_enabled(self, enabled: bool) -> bool:
        return enabled

    def stream_trajectory_point(self, point: TrajectoryPoint) -> bool:
        return point.point_id >= 0

    def get_state(self) -> ManipulatorState:
        return self._state

    def emergency_stop(self) -> None:
        return None


class DemoEndEffector:
    def set_mode(self, mode: str, params: dict[str, Any] | None = None) -> bool:
        return mode in {"lock", "release"}

    def get_status(self) -> dict[str, Any]:
        return {"locked": False}

    def reset(self) -> None:
        return None


class DemoModel:
    def get_model_info(self) -> dict[str, Any]:
        return {"assembly_id": "demo", "dof": "3T2R"}

    def forward_kinematics(self, joint_positions: list[float]) -> Pose6D | ToolState:
        return Pose6D(xyz=(0.0, 0.0, float(len(joint_positions))))

    def inverse_kinematics(
        self, target: Pose6D | ToolState, q_seed: list[float] | None = None
    ) -> tuple[list[float], bool]:
        return [0.0] * 6, True

    def compute_jacobian(self, joint_positions: list[float]) -> list[list[float]]:
        return [[0.0] * 6 for _ in range(6)]


# Structural conformance is what mypy verifies here.
plugin: IPlugin = DemoPlugin()
driver: IManipulatorDriver = DemoDriver()
end_effector: IEndEffectorDriver = DemoEndEffector()
model: IKinematicModel = DemoModel()
context: KernelContext = DemoContext("demo.plugin", {}, Path("."))
