class IngestionDomainError(Exception):
    pass


class IngestionJobAlreadyExistsError(IngestionDomainError):
    pass


class IllegalStateTransitionError(IngestionDomainError):
    def __init__(self, current_state, requested_state):
        super().__init__(f"Cannot transition from {current_state} to {requested_state}")


class IngestionJobAlreadyTerminalError(IngestionDomainError):
    pass


class IngestionJobNotRetryableError(IngestionDomainError):
    pass


class MaxRetriesExceededError(IngestionDomainError):
    pass


class CompanySuspendedError(IngestionDomainError):
    pass


class ProjectArchivedError(IngestionDomainError):
    pass


class InvalidDocumentVersionStateError(IngestionDomainError):
    pass


class StepExecutionError(IngestionDomainError):
    def __init__(self, step, error_code, message):
        self.step = step
        self.error_code = error_code
        super().__init__(f"Step {step} failed: [{error_code}] {message}")
