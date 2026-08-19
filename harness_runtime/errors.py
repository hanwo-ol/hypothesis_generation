class HarnessError(RuntimeError):
    """Base error for rejected harness operations."""


class ContractError(HarnessError):
    """Raised when a schema or semantic contract is violated."""


class TransitionError(HarnessError):
    """Raised when a state transition is not allowed or lacks evidence."""


class ArtifactError(HarnessError):
    """Raised when an artifact cannot be committed or verified."""
