class AIProviderError(Exception):
    """Base exception for known failures at the IAIProvider boundary."""


class AIProviderAuthenticationError(AIProviderError):
    """Raised when the provider rejects authentication or authorization."""


class AIProviderRateLimitError(AIProviderError):
    """Raised when a provider request limit or quota is reached."""


class AIProviderTimeoutError(AIProviderError):
    """Raised when the operation times out waiting for the provider."""


class AIProviderUnavailableError(AIProviderError):
    """Raised when the provider is unavailable or cannot be reached."""


class AIProviderInvalidResponseError(AIProviderError):
    """Raised when the provider response cannot be normalized."""


class AIProviderRequestError(AIProviderError):
    """Raised when the provider rejects the request for another known reason."""
