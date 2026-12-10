"""Binary layout tests for the fixed-size frames (contracts 6.2 §2.2).

The golden fixtures are shared with the MATLAB SDK, so these tests also guard
cross-language drift: ``matlab/tests/run_frame_tests.m`` re-packs the same bytes.
"""
from __future__ import annotations

import dataclasses
import json
import math
import random
import struct
from pathlib import Path

import pytest

from mrex_contracts import (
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
from mrex_contracts.frames import FRAMES

FIXTURES = Path(__file__).resolve().parent / "fixtures"


def f32(value: float) -> float:
    """Round-trip through float32 so equality tests are exact."""
    return struct.unpack("<f", struct.pack("<f", value))[0]


@pytest.mark.parametrize("cls", FRAMES)
def test_frames_are_fixed_size(cls):
    """Every frame packs to its declared size, whatever that size is."""
    assert len(cls().to_bytes()) == cls.SIZE


@pytest.mark.parametrize("cls", [c for c in FRAMES if c.SIZE == 64], ids=lambda c: c.__name__)
def test_scalar_frames_are_exactly_64_bytes(cls):
    assert struct.calcsize(cls._STRUCT.format) == 64


def test_target_batch_is_one_os_page():
    """4096 B = 64 B header + 63 x 64 B slots (spec: one memory page)."""
    assert TargetBatch.SIZE == 4096
    assert TargetBatch.HEADER_SIZE == 64
    assert TargetBatch.MAX_ITEMS == 63
    assert struct.calcsize(TargetBatch._HEADER.format) == 64
    assert TargetBatch.HEADER_SIZE + TargetBatch.MAX_ITEMS * 64 == TargetBatch.SIZE


@pytest.mark.parametrize("cls", FRAMES)
def test_frames_are_immutable_and_slot_based(cls):
    frame = cls()
    first = dataclasses.fields(cls)[0]
    with pytest.raises(dataclasses.FrozenInstanceError):
        setattr(frame, first.name, first.default)
    assert not hasattr(frame, "__dict__"), "slots must be used (hot path)"


@pytest.mark.parametrize("cls", FRAMES)
def test_unpack_accepts_bytes_like(cls):
    raw = cls().to_bytes()
    for data in (raw, bytearray(raw), memoryview(raw)):
        assert cls.from_bytes(data) == cls()


@pytest.mark.parametrize("cls", FRAMES)
@pytest.mark.parametrize("size", [0, 63, 65, 128])
def test_unpack_rejects_wrong_length(cls, size):
    with pytest.raises(ValueError, match=f"fixed {cls.SIZE}-byte frame"):
        cls.from_bytes(b"\x00" * size)


def test_little_endian_layout():
    """Every field must land at the spec offset, least-significant byte first."""
    frame = Pose6D(timestamp_ns=1)
    assert frame.to_bytes()[:8] == b"\x01" + b"\x00" * 7

    frame = Pose6D(timestamp_ns=1 << 56)
    assert frame.to_bytes()[:8] == b"\x00" * 7 + b"\x01"


def test_pose6d_field_offsets():
    """Pin the offsets the MATLAB typecast slices depend on."""
    raw = Pose6D(timestamp_ns=0x11, seq=0x22, body_id=0x33, flags=0x44).to_bytes()
    assert struct.unpack_from("<Q", raw, 0)[0] == 0x11
    assert struct.unpack_from("<I", raw, 48)[0] == 0x22
    assert struct.unpack_from("<H", raw, 56)[0] == 0x33
    assert struct.unpack_from("<H", raw, 58)[0] == 0x44
    assert raw[60:64] == b"\x00" * 4


def test_trajectory_point_field_offsets():
    tp = TrajectoryPoint(point_id=0x11, mode=1, override_flag=True, feedforward_dt_ms=5.0)
    raw = tp.to_bytes()
    assert struct.unpack_from("<I", raw, 0)[0] == 0x11
    assert raw[4] == 1
    assert raw[5] == 1
    assert struct.unpack_from("<f", raw, 8)[0] == 5.0
    # the float64 payload starts on an 8-byte boundary so it can be typecast
    assert struct.unpack_from("<6d", raw, 16)[0] == 0.0


def test_random_round_trips_are_byte_exact():
    rng = random.Random(20261209)
    for _ in range(200):
        pose = Pose6D(
            timestamp_ns=rng.getrandbits(64),
            xyz=tuple(rng.uniform(-1e3, 1e3) for _ in range(3)),
            quat_xyzw=tuple(f32(rng.uniform(-1, 1)) for _ in range(4)),
            seq=rng.getrandbits(32),
            reproj_error_px=f32(rng.uniform(0, 5)),
            body_id=rng.getrandbits(16),
            flags=rng.getrandbits(16),
        )
        assert Pose6D.from_bytes(pose.to_bytes()) == pose

        tp = TrajectoryPoint(
            point_id=rng.getrandbits(32),
            mode=rng.choice(list(MotionMode)),
            override_flag=rng.random() < 0.5,
            feedforward_dt_ms=f32(rng.uniform(0, 50)),
            target_values=tuple(rng.uniform(-1e3, 1e3) for _ in range(6)),
        )
        assert TrajectoryPoint.from_bytes(tp.to_bytes()) == tp

        state = ManipulatorState(
            timestamp_ns=rng.getrandbits(64),
            joint_positions=tuple(rng.uniform(-5, 5) for _ in range(6)),
            seq=rng.getrandbits(32),
            device_id=rng.getrandbits(16),
            state_flags=rng.getrandbits(16),
        )
        assert ManipulatorState.from_bytes(state.to_bytes()) == state

        tool = ToolState(
            timestamp_ns=rng.getrandbits(64),
            tip_xyz=tuple(rng.uniform(-100, 100) for _ in range(3)),
            axis_vec=tuple(rng.uniform(-1, 1) for _ in range(3)),
            seq=rng.getrandbits(32),
            tool_id=rng.getrandbits(8),
            flags=rng.getrandbits(8),
            confidence_q16=rng.getrandbits(16),
        )
        assert ToolState.from_bytes(tool.to_bytes()) == tool


# ------------------------------------------------------------------ golden bytes


def _golden(name: str) -> tuple[bytes, dict]:
    raw = bytes.fromhex((FIXTURES / f"{name}.golden.hex").read_text().strip())
    expected = json.loads((FIXTURES / f"{name}.golden.json").read_text())
    return raw, expected


def test_pose6d_golden_bytes():
    raw, expected = _golden("pose6d")
    pose = Pose6D.from_bytes(raw)
    assert pose.timestamp_ns == expected["timestamp_ns"]
    assert pose.xyz == pytest.approx(expected["xyz"])
    assert pose.quat_xyzw == pytest.approx(expected["quat_xyzw"], abs=1e-6)
    assert pose.seq == expected["seq"]
    assert pose.reproj_error_px == pytest.approx(expected["reproj_error_px"])
    assert pose.body_id == expected["body_id"]
    assert pose.flags == expected["flags"]
    assert pose.to_bytes() == raw


def test_trajectory_point_golden_bytes():
    raw, expected = _golden("trajectory_point")
    point = TrajectoryPoint.from_bytes(raw)
    assert point.point_id == expected["point_id"]
    assert point.mode == expected["mode"]
    assert point.override_flag is expected["override_flag"]
    assert point.feedforward_dt_ms == pytest.approx(expected["feedforward_dt_ms"])
    assert list(point.target_values) == pytest.approx(expected["target_values"])
    assert point.to_bytes() == raw


# ------------------------------------------------------------------- validation


def test_integer_range_is_enforced_by_pack():
    with pytest.raises(struct.error):
        Pose6D(body_id=1 << 16).to_bytes()  # uint16
    with pytest.raises(struct.error):
        Pose6D(seq=-1).to_bytes()  # unsigned
    with pytest.raises(struct.error):
        Pose6D(timestamp_ns=1 << 64).to_bytes()  # uint64


def test_payload_arity_is_checked():
    with pytest.raises(ValueError, match="6 elements"):
        TrajectoryPoint(target_values=(0.0,) * 5).to_bytes()
    with pytest.raises(ValueError, match="6 axes"):
        ManipulatorState(joint_positions=(0.0,) * 5).to_bytes()
    with pytest.raises(ValueError, match="4 bytes"):
        Pose6D(reserved=b"\x00").to_bytes()


def test_pose6d_quaternion_helpers():
    pose = Pose6D(quat_xyzw=(0.0, 0.0, 2.0, 2.0))
    assert pose.quaternion_norm() == pytest.approx(math.sqrt(8.0))

    unit = pose.normalized()
    assert unit.quaternion_norm() == pytest.approx(1.0)
    assert unit.xyz == pose.xyz

    with pytest.raises(ValueError, match="zero quaternion"):
        Pose6D(quat_xyzw=(0.0, 0.0, 0.0, 0.0)).normalized()


def test_tool_state_confidence_scaling():
    assert ToolState(confidence_q16=0).confidence == 0.0
    assert ToolState(confidence_q16=65535).confidence == 1.0
    assert ToolState(confidence_q16=32768).confidence == pytest.approx(0.5000076, abs=1e-6)


def test_flag_enums_match_spec_bits():
    assert int(Pose6DFlags.VALID) == 1
    assert int(Pose6DFlags.REPROJECTION_IN_TOLERANCE) == 2
    assert int(ToolStateFlags.DETECTED) == 1
    assert int(ToolStateFlags.TIP_ON_FOCUS_BASELINE) == 2
    assert int(ManipulatorStateFlags.SERVO_ENABLED) == 1
    assert int(ManipulatorStateFlags.MOVING) == 2
    assert int(ManipulatorStateFlags.LIMIT_OR_ESTOP) == 4


def test_motion_modes_match_spec():
    assert [int(m) for m in MotionMode] == [0, 1, 2]
    assert MotionMode.CARTESIAN_STREAM == 1


def test_override_flag_round_trips_as_bool():
    raw = TrajectoryPoint(override_flag=True).to_bytes()
    assert raw[5] == 1
    assert TrajectoryPoint.from_bytes(raw).override_flag is True


def test_tool_state_golden_bytes():
    raw, expected = _golden("tool_state")
    tool = ToolState.from_bytes(raw)
    assert tool.timestamp_ns == expected["timestamp_ns"]
    assert list(tool.tip_xyz) == pytest.approx(expected["tip_xyz"])
    assert list(tool.axis_vec) == pytest.approx(expected["axis_vec"])
    assert tool.seq == expected["seq"]
    assert tool.tool_id == expected["tool_id"]
    assert tool.flags == expected["flags"]
    assert tool.confidence_q16 == expected["confidence_q16"]
    assert tool.to_bytes() == raw


def test_manipulator_state_golden_bytes():
    raw, expected = _golden("manipulator_state")
    state = ManipulatorState.from_bytes(raw)
    assert state.timestamp_ns == expected["timestamp_ns"]
    assert list(state.joint_positions) == pytest.approx(expected["joint_positions"])
    assert state.seq == expected["seq"]
    assert state.device_id == expected["device_id"]
    assert state.state_flags == expected["state_flags"]
    assert state.to_bytes() == raw


@pytest.mark.parametrize("cls", FRAMES)
def test_every_frame_has_a_golden_fixture(cls):
    """A frame without golden bytes has no cross-language pin."""
    stem = {
        Pose6D: "pose6d",
        ToolState: "tool_state",
        ManipulatorState: "manipulator_state",
        TrajectoryPoint: "trajectory_point",
        TargetState: "target_state",
        TargetBatch: "target_batch",
    }[cls]
    assert (FIXTURES / f"{stem}.golden.hex").is_file()
    assert (FIXTURES / f"{stem}.golden.json").is_file()


def test_tool_state_field_offsets():
    """Pin the offsets against the spec, independent of the golden fixture."""
    raw = ToolState(seq=0x22, tool_id=0x33, flags=0x44, confidence_q16=0x55).to_bytes()
    assert struct.unpack_from("<I", raw, 56)[0] == 0x22
    assert raw[60] == 0x33
    assert raw[61] == 0x44
    assert struct.unpack_from("<H", raw, 62)[0] == 0x55


def test_manipulator_state_field_offsets():
    raw = ManipulatorState(seq=0x22, device_id=0x33, state_flags=0x44).to_bytes()
    assert struct.unpack_from("<d", raw, 8)[0] == 0.0  # joint_positions start
    assert struct.unpack_from("<I", raw, 56)[0] == 0x22
    assert struct.unpack_from("<H", raw, 60)[0] == 0x33
    assert struct.unpack_from("<H", raw, 62)[0] == 0x44


def test_target_state_golden_bytes():
    raw, expected = _golden("target_state")
    target = TargetState.from_bytes(raw)
    assert target.timestamp_ns == expected["timestamp_ns"]
    assert list(target.xyz) == pytest.approx(expected["xyz"])
    assert list(target.quat_xyzw) == pytest.approx(expected["quat_xyzw"], abs=1e-6)
    assert target.length_mm == pytest.approx(expected["length_mm"])
    assert target.width_mm == pytest.approx(expected["width_mm"])
    assert target.confidence == pytest.approx(expected["confidence"])
    assert target.instance_id == expected["instance_id"]
    assert target.class_id == expected["class_id"]
    assert target.flags == expected["flags"]
    assert target.to_bytes() == raw


def test_target_batch_golden_bytes():
    raw, expected = _golden("target_batch")
    batch = TargetBatch.from_bytes(raw)
    assert len(raw) == 4096
    assert batch.frame_seq == expected["frame_seq"]
    assert batch.timestamp_ns == expected["timestamp_ns"]
    assert batch.valid_count == expected["valid_count"]
    assert batch.camera_id == expected["camera_id"]
    assert len(batch.items) == expected["valid_count"], "readers must honour valid_count"
    assert batch.items[0].instance_id == expected["items"][0]["instance_id"]
    assert batch.to_bytes() == raw


def test_target_state_field_offsets():
    raw = TargetState(instance_id=0x11, class_id=0x22, flags=0x33).to_bytes()
    assert struct.unpack_from("<Q", raw, 0)[0] == 0
    assert struct.unpack_from("<H", raw, 60)[0] == 0x11
    assert raw[62] == 0x22
    assert raw[63] == 0x33


def test_target_batch_header_offsets():
    batch = TargetBatch(frame_seq=0x11, timestamp_ns=0x22, camera_id=0x33, items=(TargetState(),))
    raw = batch.to_bytes()
    assert struct.unpack_from("<Q", raw, 0)[0] == 0x11
    assert struct.unpack_from("<Q", raw, 8)[0] == 0x22
    assert struct.unpack_from("<H", raw, 16)[0] == 1  # valid_count == len(items)
    assert struct.unpack_from("<H", raw, 18)[0] == 0x33
    assert raw[20:64] == b"\x00" * 44


def test_valid_count_is_derived_not_settable():
    """Header and payload cannot disagree because there is one source."""
    assert TargetBatch(items=(TargetState(),) * 5).valid_count == 5
    assert TargetBatch().valid_count == 0
    # A derived property on a frozen+slots class refuses assignment; CPython
    # raises TypeError rather than FrozenInstanceError because there is no slot.
    with pytest.raises((TypeError, AttributeError, dataclasses.FrozenInstanceError)):
        TargetBatch().valid_count = 9  # type: ignore[misc]


def test_unused_slots_are_zero_padded():
    raw = TargetBatch(frame_seq=1, items=(TargetState(instance_id=3),)).to_bytes()
    payload_start = TargetBatch.HEADER_SIZE
    assert raw[payload_start + 64 :] == b"\x00" * (4096 - 64 - 64)


def test_full_batch_holds_63_targets():
    items = tuple(TargetState(instance_id=i) for i in range(TargetBatch.MAX_ITEMS))
    raw = TargetBatch(items=items).to_bytes()
    assert len(raw) == 4096
    assert TargetBatch.from_bytes(raw).valid_count == 63

    with pytest.raises(ValueError, match="at most 63"):
        TargetBatch(items=items + (TargetState(),)).to_bytes()


def test_corrupt_valid_count_is_rejected():
    raw = bytearray(TargetBatch().to_bytes())
    struct.pack_into("<H", raw, 16, 64)  # one past capacity
    with pytest.raises(ValueError, match="declares valid_count=64"):
        TargetBatch.from_bytes(bytes(raw))


def test_target_batch_reserved_must_be_44_bytes():
    with pytest.raises(ValueError, match="44 bytes"):
        TargetBatch(reserved=b"\x00").to_bytes()


def test_target_state_target_class_and_flags():
    assert TargetClass.DROSOPHILA_OOCYTE == 1
    assert int(TargetStateFlags.VALID) == 1
    assert int(TargetStateFlags.IN_FOCAL_PLANE) == 2
    assert int(TargetStateFlags.SELECTED) == 4
    assert TargetState(flags=3).is_valid
    assert not TargetState(flags=2).is_valid
