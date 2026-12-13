"""Fixed-size binary frames for the real-time data plane.

Logical DTO fields, primitive types, units, and defaults are authoritative in
``schemas/<frame>.schema.json``. Binary layouts follow the microkernel spec
(6.2 §2.2): every scalar frame is 64 bytes, little-endian, with no implicit
padding. The ``struct.Struct`` formats and ``matlab/+mrex/+contracts/*.m`` are
language bindings, not independent field definitions.
``tests/test_frame_schemas.py`` binds their logical shape to the schemas, while
``tests/fixtures/*.golden.hex`` pins the exact bytes both sides must produce.

These classes stay stdlib-only on purpose: L0 has zero runtime dependencies, so
any module - with an empty virtualenv - can import them.

Nothing here validates physics. ``struct`` enforces integer ranges and field
counts, which is all a wire format should do; whether a quaternion is unit
length or a pose is reachable is a domain question for the consumer.
"""

from __future__ import annotations

import math
import struct
from dataclasses import dataclass
from enum import IntEnum, IntFlag
from typing import ClassVar


class _Frame:
    """Shared size handling for the 64-byte frames."""

    __slots__ = ()

    SIZE: ClassVar[int]

    @classmethod
    def _require_size(cls, data: bytes | bytearray | memoryview) -> bytes:
        if len(data) != cls.SIZE:
            raise ValueError(
                f"{cls.__name__} is a fixed {cls.SIZE}-byte frame, got {len(data)} bytes"
            )
        return bytes(data)


class Pose6DFlags(IntFlag):
    """Bit meanings for :attr:`Pose6D.flags` (spec bit0, bit1)."""

    NONE = 0
    VALID = 1 << 0
    REPROJECTION_IN_TOLERANCE = 1 << 1


class ToolStateFlags(IntFlag):
    """Bit meanings for :attr:`ToolState.flags` (spec bit0, bit1)."""

    NONE = 0
    DETECTED = 1 << 0
    TIP_ON_FOCUS_BASELINE = 1 << 1


class ManipulatorStateFlags(IntFlag):
    """Bit meanings for :attr:`ManipulatorState.state_flags` (spec bit0..bit2)."""

    NONE = 0
    SERVO_ENABLED = 1 << 0
    MOVING = 1 << 1
    LIMIT_OR_ESTOP = 1 << 2


class DeviceId(IntEnum):
    """``ManipulatorState.device_id`` enumeration (open: unknown ids pass through)."""

    MICROSUPPORT = 1
    UR3E = 2
    MOCK_SIMULATOR = 3


class TargetStateFlags(IntFlag):
    """Bit meanings for :attr:`TargetState.flags` (spec bit0..bit2)."""

    NONE = 0
    VALID = 1 << 0
    IN_FOCAL_PLANE = 1 << 1
    SELECTED = 1 << 2


class TargetClass(IntEnum):
    """``TargetState.class_id``. Open by design: new classes add ids, and an
    unknown id from a newer producer must still decode."""

    DROSOPHILA_OOCYTE = 1


class MotionMode(IntEnum):
    """``TrajectoryPoint.mode`` - how the executor must interpret ``target_values``."""

    JOINT_PTP = 0
    CARTESIAN_STREAM = 1
    MACRO_MICRO_FOCUS = 2


@dataclass(frozen=True, slots=True)
class Pose6D(_Frame):
    """6-DOF rigid-body pose, e.g. an ArUco-tagged mechanism end effector.

    ``xyz`` is in mm; ``quat_xyzw`` keeps the spec's xyzw ordering (not wxyz).
    ``reserved`` is padding: it must stay zero, and it is kept as a field so a
    pack/unpack round trip is byte-exact.
    """

    SIZE: ClassVar[int] = 64
    _STRUCT: ClassVar[struct.Struct] = struct.Struct("<Q3d4fIfHH4s")

    timestamp_ns: int = 0
    xyz: tuple[float, float, float] = (0.0, 0.0, 0.0)
    quat_xyzw: tuple[float, float, float, float] = (0.0, 0.0, 0.0, 1.0)
    seq: int = 0
    reproj_error_px: float = 0.0
    body_id: int = 0
    flags: int = 0
    reserved: bytes = b"\x00\x00\x00\x00"

    def to_bytes(self) -> bytes:
        if len(self.reserved) != 4:
            raise ValueError("Pose6D.reserved must be exactly 4 bytes")
        return self._STRUCT.pack(
            self.timestamp_ns,
            *self.xyz,
            *self.quat_xyzw,
            self.seq,
            self.reproj_error_px,
            self.body_id,
            self.flags,
            self.reserved,
        )

    @classmethod
    def from_bytes(cls, data: bytes | bytearray | memoryview) -> "Pose6D":
        (ts, x, y, z, qx, qy, qz, qw, seq, err, body, flags, reserved) = cls._STRUCT.unpack(
            cls._require_size(data)
        )
        return cls(
            timestamp_ns=ts,
            xyz=(x, y, z),
            quat_xyzw=(qx, qy, qz, qw),
            seq=seq,
            reproj_error_px=err,
            body_id=body,
            flags=flags,
            reserved=reserved,
        )

    def quaternion_norm(self) -> float:
        return math.sqrt(sum(c * c for c in self.quat_xyzw))

    def normalized(self) -> "Pose6D":
        """Return a copy with a unit quaternion (``ValueError`` if it is zero)."""
        norm = self.quaternion_norm()
        if norm == 0.0:
            raise ValueError("cannot normalize a zero quaternion")
        return Pose6D(
            timestamp_ns=self.timestamp_ns,
            xyz=self.xyz,
            quat_xyzw=tuple(c / norm for c in self.quat_xyzw),  # type: ignore[arg-type]
            seq=self.seq,
            reproj_error_px=self.reproj_error_px,
            body_id=self.body_id,
            flags=self.flags,
            reserved=self.reserved,
        )


@dataclass(frozen=True, slots=True)
class ToolState(_Frame):
    """Axisymmetric tool geometry: a tip point plus a unit axis (5-DOF ray).

    Storing the axis instead of a full rotation drops the redundant roll angle.
    """

    SIZE: ClassVar[int] = 64
    _STRUCT: ClassVar[struct.Struct] = struct.Struct("<Q3d3dIBBH")

    timestamp_ns: int = 0
    tip_xyz: tuple[float, float, float] = (0.0, 0.0, 0.0)
    axis_vec: tuple[float, float, float] = (0.0, 0.0, 1.0)
    seq: int = 0
    tool_id: int = 0
    flags: int = 0
    confidence_q16: int = 0

    def to_bytes(self) -> bytes:
        return self._STRUCT.pack(
            self.timestamp_ns,
            *self.tip_xyz,
            *self.axis_vec,
            self.seq,
            self.tool_id,
            self.flags,
            self.confidence_q16,
        )

    @classmethod
    def from_bytes(cls, data: bytes | bytearray | memoryview) -> "ToolState":
        (ts, tx, ty, tz, ax, ay, az, seq, tool, flags, conf) = cls._STRUCT.unpack(
            cls._require_size(data)
        )
        return cls(
            timestamp_ns=ts,
            tip_xyz=(tx, ty, tz),
            axis_vec=(ax, ay, az),
            seq=seq,
            tool_id=tool,
            flags=flags,
            confidence_q16=conf,
        )

    @property
    def confidence(self) -> float:
        """``confidence_q16`` unscaled to ``[0.0, 1.0]``."""
        return self.confidence_q16 / 65535.0


@dataclass(frozen=True, slots=True)
class ManipulatorState(_Frame):
    """Encoder feedback from an executor, mirrored over the conflated ZMQ link.

    ``joint_positions`` is mm or rad depending on the device, zero-padded to 6
    axes; consumers use :attr:`device_id` to interpret it.
    """

    SIZE: ClassVar[int] = 64
    _STRUCT: ClassVar[struct.Struct] = struct.Struct("<Q6dIHH")

    timestamp_ns: int = 0
    joint_positions: tuple[float, ...] = (0.0, 0.0, 0.0, 0.0, 0.0, 0.0)
    seq: int = 0
    device_id: int = 0
    state_flags: int = 0

    def to_bytes(self) -> bytes:
        if len(self.joint_positions) != 6:
            raise ValueError("ManipulatorState.joint_positions must have 6 axes")
        return self._STRUCT.pack(
            self.timestamp_ns, *self.joint_positions, self.seq, self.device_id, self.state_flags
        )

    @classmethod
    def from_bytes(cls, data: bytes | bytearray | memoryview) -> "ManipulatorState":
        ts, *rest = cls._STRUCT.unpack(cls._require_size(data))
        joints = tuple(rest[:6])
        seq, device, flags = rest[6:]
        return cls(
            timestamp_ns=ts,
            joint_positions=joints,
            seq=seq,
            device_id=device,
            state_flags=flags,
        )


@dataclass(frozen=True, slots=True)
class TrajectoryPoint(_Frame):
    """One streamed setpoint on the HAL channel (``TCP_NODELAY``, 100-1000 Hz).

    ``target_values`` holds either 6 joint displacements (PTP) or a 6-DOF pose
    ``[x, y, z, rx, ry, rz]`` (streamed pseudo-CP), selected by ``mode``.
    ``override_flag`` asks the controller to abort the in-flight interpolation
    and cut over to this point - the mechanism behind visual servo correction.
    """

    SIZE: ClassVar[int] = 64
    # The two reserved slots keep the float64 block 8-byte aligned so MATLAB and
    # C# can typecast the payload straight into a double array.
    _STRUCT: ClassVar[struct.Struct] = struct.Struct("<IBBHfI6d")

    point_id: int = 0
    mode: int = MotionMode.JOINT_PTP
    override_flag: bool = False
    feedforward_dt_ms: float = 0.0
    target_values: tuple[float, ...] = (0.0, 0.0, 0.0, 0.0, 0.0, 0.0)
    reserved0: int = 0
    reserved1: int = 0

    def to_bytes(self) -> bytes:
        if len(self.target_values) != 6:
            raise ValueError("TrajectoryPoint.target_values must have 6 elements")
        return self._STRUCT.pack(
            self.point_id,
            int(self.mode),
            int(self.override_flag),
            self.reserved0,
            self.feedforward_dt_ms,
            self.reserved1,
            *self.target_values,
        )

    @classmethod
    def from_bytes(cls, data: bytes | bytearray | memoryview) -> "TrajectoryPoint":
        (pid, mode, override, res0, dt, res1, *targets) = cls._STRUCT.unpack(
            cls._require_size(data)
        )
        return cls(
            point_id=pid,
            mode=mode,
            override_flag=bool(override),
            feedforward_dt_ms=dt,
            target_values=tuple(targets),
            reserved0=res0,
            reserved1=res1,
        )


@dataclass(frozen=True, slots=True)
class TargetState(_Frame):
    """One detected target: centroid, orientation, OBB size and tracking id.

    ``quat_xyzw`` also encodes a 2D OBB's in-plane yaw without discontinuity, so
    the same field serves a future 3D pose estimate.
    """

    SIZE: ClassVar[int] = 64
    _STRUCT: ClassVar[struct.Struct] = struct.Struct("<Q3d4f3fHBB")

    timestamp_ns: int = 0
    xyz: tuple[float, float, float] = (0.0, 0.0, 0.0)
    quat_xyzw: tuple[float, float, float, float] = (0.0, 0.0, 0.0, 1.0)
    length_mm: float = 0.0
    width_mm: float = 0.0
    confidence: float = 0.0
    instance_id: int = 0
    class_id: int = 0
    flags: int = 0

    def to_bytes(self) -> bytes:
        return self._STRUCT.pack(
            self.timestamp_ns,
            *self.xyz,
            *self.quat_xyzw,
            self.length_mm,
            self.width_mm,
            self.confidence,
            self.instance_id,
            self.class_id,
            self.flags,
        )

    @classmethod
    def from_bytes(cls, data: bytes | bytearray | memoryview) -> "TargetState":
        (ts, x, y, z, qx, qy, qz, qw, length, width, conf, inst, klass, flags) = cls._STRUCT.unpack(
            cls._require_size(data)
        )
        return cls(
            timestamp_ns=ts,
            xyz=(x, y, z),
            quat_xyzw=(qx, qy, qz, qw),
            length_mm=length,
            width_mm=width,
            confidence=conf,
            instance_id=inst,
            class_id=klass,
            flags=flags,
        )

    @property
    def is_valid(self) -> bool:
        return bool(self.flags & TargetStateFlags.VALID)


@dataclass(frozen=True, slots=True)
class TargetBatch(_Frame):
    """One OS page (4096 B) of detected targets: 64-B header + 63 target slots.

    ``valid_count`` is derived from ``items`` rather than stored separately, so the
    header and the payload cannot disagree. Unused slots are zero-padded on pack;
    readers must honour ``valid_count`` and never scan the full 63.
    """

    SIZE: ClassVar[int] = 4096
    HEADER_SIZE: ClassVar[int] = 64
    MAX_ITEMS: ClassVar[int] = 63
    _HEADER: ClassVar[struct.Struct] = struct.Struct("<QQHH44s")

    frame_seq: int = 0
    timestamp_ns: int = 0
    camera_id: int = 0
    reserved: bytes = b"\x00" * 44
    items: tuple[TargetState, ...] = ()

    @property
    def valid_count(self) -> int:
        return len(self.items)

    def to_bytes(self) -> bytes:
        if len(self.items) > self.MAX_ITEMS:
            raise ValueError(
                f"TargetBatch holds at most {self.MAX_ITEMS} targets, got {len(self.items)}"
            )
        if len(self.reserved) != 44:
            raise ValueError("TargetBatch.reserved must be exactly 44 bytes")
        payload = b"".join(item.to_bytes() for item in self.items)
        padding = self.SIZE - self.HEADER_SIZE - len(payload)
        return (
            self._HEADER.pack(
                self.frame_seq, self.timestamp_ns, len(self.items), self.camera_id, self.reserved
            )
            + payload
            + b"\x00" * padding
        )

    @classmethod
    def from_bytes(cls, data: bytes | bytearray | memoryview) -> "TargetBatch":
        raw = cls._require_size(data)
        frame_seq, ts, count, camera, reserved = cls._HEADER.unpack_from(raw, 0)
        if count > cls.MAX_ITEMS:
            raise ValueError(
                f"TargetBatch declares valid_count={count}, but the frame holds {cls.MAX_ITEMS}"
            )
        items = tuple(
            TargetState.from_bytes(raw[cls.HEADER_SIZE + k * 64 : cls.HEADER_SIZE + (k + 1) * 64])
            for k in range(count)
        )
        return cls(
            frame_seq=frame_seq,
            timestamp_ns=ts,
            camera_id=camera,
            reserved=reserved,
            items=items,
        )


FRAMES = (Pose6D, ToolState, ManipulatorState, TrajectoryPoint, TargetState, TargetBatch)
