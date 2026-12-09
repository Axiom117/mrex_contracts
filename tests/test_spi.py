"""Structural checks for the SPI protocols (contracts 6.2 §2.3).

The protocols are ``runtime_checkable``, so the kernel can reject a plugin whose
class does not implement the whole surface before it ever calls into it.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any, Mapping

import pytest

from mrex_contracts import (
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


class FakeDriver:
    def __init__(self) -> None:
        self.points: list[TrajectoryPoint] = []

    def connect(self) -> bool:
        return True

    def disconnect(self) -> None:
        return None

    def set_servo_enabled(self, enabled: bool) -> bool:
        return enabled

    def stream_trajectory_point(self, point: TrajectoryPoint) -> bool:
        self.points.append(point)
        return True

    def get_state(self) -> ManipulatorState:
        return ManipulatorState()

    def emergency_stop(self) -> None:
        return None


class FakeEndEffector:
    def set_mode(self, mode: str, params: dict[str, Any] | None = None) -> bool:
        return True

    def get_status(self) -> dict[str, Any]:
        return {"locked": False}

    def reset(self) -> None:
        return None


class FakeModel:
    def get_model_info(self) -> dict[str, Any]:
        return {"assembly_id": "demo", "dof": "3T2R"}

    def forward_kinematics(self, joint_positions: list[float]) -> Pose6D | ToolState:
        return Pose6D()

    def inverse_kinematics(
        self, target: Pose6D | ToolState, q_seed: list[float] | None = None
    ) -> tuple[list[float], bool]:
        return [0.0] * 6, True

    def compute_jacobian(self, joint_positions: list[float]) -> list[list[float]]:
        return [[0.0] * 6 for _ in range(6)]


def test_manipulator_driver_is_structural():
    driver = FakeDriver()
    assert isinstance(driver, IManipulatorDriver)
    assert driver.stream_trajectory_point(TrajectoryPoint(point_id=1))
    assert driver.points[0].point_id == 1


def test_end_effector_is_structural():
    assert isinstance(FakeEndEffector(), IEndEffectorDriver)


def test_kinematic_model_is_structural():
    assert isinstance(FakeModel(), IKinematicModel)


@pytest.mark.parametrize(
    "interface, incomplete",
    [
        (IManipulatorDriver, object()),
        (IEndEffectorDriver, object()),
        (IKinematicModel, object()),
    ],
)
def test_empty_implementation_is_rejected(interface, incomplete):
    assert not isinstance(incomplete, interface)


def test_partial_driver_is_rejected():
    class OnlyConnect:
        def connect(self) -> bool:
            return True

    assert not isinstance(OnlyConnect(), IManipulatorDriver)


class FakePlugin:
    def __init__(self) -> None:
        self.initialized: KernelContext | None = None

    def initialize(self, context: KernelContext) -> None:
        self.initialized = context

    def start(self) -> None:
        return None

    def stop(self) -> None:
        return None

    def health_check(self) -> HealthStatus:
        return HealthStatus.ok()


class FakeContext:
    plugin_id = "demo"
    config: Mapping[str, Any] = {}
    contracts_dir = Path(".")


def test_plugin_is_structural():
    plugin = FakePlugin()
    assert isinstance(plugin, IPlugin)
    assert plugin.health_check().is_healthy


def test_plugin_without_lifecycle_hooks_is_rejected():
    class OnlyStart:
        def start(self) -> None:
            return None

    assert not isinstance(OnlyStart(), IPlugin)


def test_kernel_context_is_structural():
    assert isinstance(FakeContext(), KernelContext)


def test_context_missing_a_member_is_rejected():
    class Partial:
        plugin_id = "demo"

    assert not isinstance(Partial(), KernelContext)


def test_initialize_receives_the_context():
    plugin = FakePlugin()
    context = FakeContext()
    plugin.initialize(context)
    assert plugin.initialized is context
