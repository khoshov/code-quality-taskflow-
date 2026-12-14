"""Domain exceptions decoupled from HTTP transport layer."""


class TaskFlowError(Exception):
    """Base domain exception."""


class TaskNotFoundError(TaskFlowError):
    """Raised when a requested task does not exist."""


class TaskValidationError(TaskFlowError):
    """Raised when domain invariants or business transition rules are violated."""
