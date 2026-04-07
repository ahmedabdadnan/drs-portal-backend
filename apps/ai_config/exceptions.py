class AIConfigError(Exception):
    pass


class ProviderUnavailableError(AIConfigError):
    pass


class ModelNotFoundError(AIConfigError):
    pass


class ModelTypeMismatchError(AIConfigError):
    pass


class AgentAlreadyDefaultError(AIConfigError):
    pass


class BudgetExceededError(AIConfigError):
    pass


class SyncFailedError(AIConfigError):
    pass


class ConfigNotFoundError(AIConfigError):
    pass
