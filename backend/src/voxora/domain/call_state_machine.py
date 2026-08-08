"""Call status state machine with explicit valid transitions."""
from enum import StrEnum


class CallStatus(StrEnum):
    INITIATED = "initiated"
    RINGING = "ringing"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELED = "canceled"


class InvalidTransitionError(Exception):
    """Raised when a Call status transition is not allowed."""
    pass


_TRANSITIONS: dict[tuple[CallStatus, str], CallStatus] = {
    (CallStatus.INITIATED, "ringing"): CallStatus.RINGING,
    (CallStatus.INITIATED, "canceled"): CallStatus.CANCELED,
    (CallStatus.INITIATED, "failed"): CallStatus.FAILED,
    (CallStatus.RINGING, "answered"): CallStatus.IN_PROGRESS,
    (CallStatus.RINGING, "no_answer"): CallStatus.FAILED,
    (CallStatus.RINGING, "canceled"): CallStatus.CANCELED,
    (CallStatus.RINGING, "failed"): CallStatus.FAILED,
    (CallStatus.IN_PROGRESS, "completed"): CallStatus.COMPLETED,
    (CallStatus.IN_PROGRESS, "failed"): CallStatus.FAILED,
}


def transition(current: CallStatus, event: str) -> CallStatus:
    """Apply a named event to a call status, returning the new status."""
    try:
        return _TRANSITIONS[(current, event)]
    except KeyError as exc:
        raise InvalidTransitionError(
            f"Cannot transition from {current.value} via event '{event}'"
        ) from exc
