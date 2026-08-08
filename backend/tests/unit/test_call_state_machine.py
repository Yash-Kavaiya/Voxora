"""Tests for call status state machine."""
import pytest
from voxora.domain.call_state_machine import CallStatus, InvalidTransitionError, transition


@pytest.mark.parametrize(
    "current, event, expected",
    [
        (CallStatus.INITIATED, "ringing", CallStatus.RINGING),
        (CallStatus.RINGING, "answered", CallStatus.IN_PROGRESS),
        (CallStatus.IN_PROGRESS, "completed", CallStatus.COMPLETED),
        (CallStatus.RINGING, "no_answer", CallStatus.FAILED),
        (CallStatus.INITIATED, "canceled", CallStatus.CANCELED),
        (CallStatus.IN_PROGRESS, "failed", CallStatus.FAILED),
    ],
)
def test_valid_transitions(current, event, expected):
    assert transition(current, event) == expected


@pytest.mark.parametrize(
    "current, event",
    [
        (CallStatus.COMPLETED, "ringing"),
        (CallStatus.FAILED, "answered"),
        (CallStatus.CANCELED, "completed"),
        (CallStatus.INITIATED, "completed"),
    ],
)
def test_invalid_transitions_raise(current, event):
    with pytest.raises(InvalidTransitionError):
        transition(current, event)
