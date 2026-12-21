"""Model providers: the protocol, concrete implementations and the registry."""

from convosim.providers.base import (
    ChatMessage,
    Completion,
    Provider,
    ProviderConfig,
    ProviderError,
)
from convosim.providers.fake import FakeProvider, default_fake_responder
from convosim.providers.openai_compat import OpenAICompatProvider
from convosim.providers.registry import (
    BUILTIN_PROVIDERS,
    create_provider,
    load_provider_configs,
)

__all__ = [
    "BUILTIN_PROVIDERS",
    "ChatMessage",
    "Completion",
    "FakeProvider",
    "OpenAICompatProvider",
    "Provider",
    "ProviderConfig",
    "ProviderError",
    "create_provider",
    "default_fake_responder",
    "load_provider_configs",
]
