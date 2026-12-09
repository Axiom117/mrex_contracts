"""L0 contracts for the M-REx microkernel.

Two kinds of asset live here, and nothing else:

* :mod:`mrex_contracts.frames` - fixed-size little-endian binary frames for the
  real-time data plane. ``Pose6D``, ``ToolState``, ``ManipulatorState`` and
  ``TrajectoryPoint`` are each exactly 64 bytes, so producers and consumers can
  share one shared-memory slot without text serialization.
* :mod:`mrex_contracts.spi` - the behaviour contracts (``IManipulatorDriver``,
  ``IEndEffectorDriver``, ``IKinematicModel``) that callers program against, so
  real hardware and mock simulators are interchangeable.

The MATLAB mirror of every frame lives in ``matlab/+mrex/+contracts/``; both
sides are pinned to the same bytes by ``tests/fixtures/*.golden.hex``.
"""

from .frames import (
    ManipulatorState,
    ManipulatorStateFlags,
    MotionMode,
    Pose6D,
    Pose6DFlags,
    ToolState,
    ToolStateFlags,
    TrajectoryPoint,
)
from .spi import IEndEffectorDriver, IKinematicModel, IManipulatorDriver

__version__ = "0.1.0"

__all__ = [
    "__version__",
    "ManipulatorState",
    "ManipulatorStateFlags",
    "MotionMode",
    "Pose6D",
    "Pose6DFlags",
    "ToolState",
    "ToolStateFlags",
    "TrajectoryPoint",
    "IEndEffectorDriver",
    "IKinematicModel",
    "IManipulatorDriver",
]
