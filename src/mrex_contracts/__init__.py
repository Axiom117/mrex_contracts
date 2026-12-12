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

Language-neutral assets (``schemas/``, ``spi/``, ``grammar/``) are files, not
imports. The wheel carries a generated snapshot under ``_assets`` so Python is
self-contained, while non-Python consumers read the checkout through
``MREX_CONTRACTS_DIR`` and never hardcode ``../../contracts``.
"""

from .frames import (
    ManipulatorState,
    ManipulatorStateFlags,
    MotionMode,
    Pose6D,
    Pose6DFlags,
    TargetBatch,
    TargetClass,
    TargetState,
    TargetStateFlags,
    ToolState,
    ToolStateFlags,
    TrajectoryPoint,
)
from .documents import (
    DocumentError,
    DocumentProblem,
    validate_assembly_spec,
    validate_document,
    validate_eval_report,
)
from .health import HealthState, HealthStatus
from .manifest import (
    ManifestError,
    ManifestProblem,
    ManifestValidatorUnavailable,
    is_valid_manifest,
    schema_path,
    validate_manifest,
)
from .paths import (
    ContractAssetsNotFound,
    ContractVersionMismatch,
    asset,
    contracts_dir,
    try_contracts_dir,
)
from .spi import IEndEffectorDriver, IKinematicModel, IManipulatorDriver, IPlugin, KernelContext

__version__ = "0.1.0"

__all__ = [
    "__version__",
    "ManipulatorState",
    "ManipulatorStateFlags",
    "MotionMode",
    "Pose6D",
    "Pose6DFlags",
    "TargetBatch",
    "TargetClass",
    "TargetState",
    "TargetStateFlags",
    "ToolState",
    "ToolStateFlags",
    "TrajectoryPoint",
    "DocumentError",
    "DocumentProblem",
    "HealthState",
    "HealthStatus",
    "ManifestError",
    "ManifestProblem",
    "ManifestValidatorUnavailable",
    "is_valid_manifest",
    "schema_path",
    "validate_assembly_spec",
    "validate_document",
    "validate_eval_report",
    "validate_manifest",
    "IEndEffectorDriver",
    "IKinematicModel",
    "IManipulatorDriver",
    "IPlugin",
    "KernelContext",
    "ContractAssetsNotFound",
    "ContractVersionMismatch",
    "asset",
    "contracts_dir",
    "try_contracts_dir",
]
