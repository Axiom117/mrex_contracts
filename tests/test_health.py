"""HealthStatus is the value object the Fault Guard acts on."""

from __future__ import annotations

import dataclasses

import pytest

from mrex_contracts import HealthState, HealthStatus


def test_ok_shortcut():
    status = HealthStatus.ok()
    assert status.state is HealthState.OK
    assert status.code is None
    assert status.is_healthy


def test_faulted_carries_a_machine_readable_code():
    status = HealthStatus.faulted("E_TCP_TIMEOUT", "handshake took 3 s")
    assert status.state is HealthState.FAULTED
    assert status.code == "E_TCP_TIMEOUT"
    assert not status.is_healthy


def test_degraded_is_not_healthy():
    assert not HealthStatus(HealthState.DEGRADED).is_healthy


def test_state_serialises_as_a_plain_string():
    assert HealthState.OK == "ok"
    assert str(HealthState.DEGRADED) in {"degraded", "HealthState.DEGRADED"}


def test_status_is_immutable():
    status = HealthStatus.ok()
    with pytest.raises(dataclasses.FrozenInstanceError):
        status.state = HealthState.FAULTED
