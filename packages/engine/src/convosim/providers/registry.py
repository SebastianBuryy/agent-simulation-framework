"""Built-in provider configurations and the TOML overlay that customizes them."""

import os
import tomllib
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from convosim.providers.base import Provider, ProviderConfig, ProviderError
from convosim.providers.fake import FAKE_CONFIG, FakeProvider
from convosim.providers.openai_compat import OpenAICompatProvider

CONFIG_ENV_VAR = "CONVOSIM_CONFIG"
DEFAULT_CONFIG_FILE = Path("convosim.toml")
# Ollama reads this itself and answers one request at a time without it. Reading it here too
# makes one setting enough to play that many conversations side by side.
_OLLAMA_SLOTS_ENV_VAR = "OLLAMA_NUM_PARALLEL"
# Twice what the longest answer, a drafted scenario, needs.
_LONGEST_ANSWER = 6000

# The Ollama default was the fastest of three models tried on an 8 GB GPU, and tied for best
# as judge. OpenRouter's was chosen by the comparison in docs/lessons.md. Groq's is untested.
BUILTIN_PROVIDERS: dict[str, ProviderConfig] = {
    "ollama": ProviderConfig(
        name="ollama",
        kind="local",
        # Not localhost, for which Windows tries IPv6 first and loses a quarter of a second.
        base_url="http://127.0.0.1:11434/v1",
        model="gemma4:e4b-it-qat",
        # Hidden reasoning is discarded, yet it takes most of the generation time.
        reasoning_effort="none",
    ),
    "groq": ProviderConfig(
        name="groq",
        kind="hosted",
        base_url="https://api.groq.com/openai/v1",
        api_key_env="GROQ_API_KEY",
        model="openai/gpt-oss-20b",
        structured_output="json_object",
        max_output_tokens=_LONGEST_ANSWER,
        # This model always reasons. "low" is the least it accepts.
        reasoning_effort="low",
    ),
    "openrouter": ProviderConfig(
        name="openrouter",
        kind="hosted",
        base_url="https://openrouter.ai/api/v1",
        api_key_env="OPENROUTER_API_KEY",
        # The best of five at playing people, and as good a judge as any of the others.
        model="deepseek/deepseek-v4.1-flash-1214",
        reasoning_effort="none",
        # Above the list price, because requests also go to dearer hosts. This is what was billed.
        input_usd_per_mtok=0.04,
        output_usd_per_mtok=0.6,
        max_output_tokens=_LONGEST_ANSWER,
    ),
    "fake": FAKE_CONFIG,
}

_RECOMMENDED = "openrouter"


def is_recommended(config: ProviderConfig) -> bool:
    """Whether this is the hosted model that played people best in our comparison."""
    return config.name == _RECOMMENDED and config.model == BUILTIN_PROVIDERS[_RECOMMENDED].model


def _builtin_providers() -> dict[str, ProviderConfig]:
    configs = dict(BUILTIN_PROVIDERS)
    slots = os.environ.get(_OLLAMA_SLOTS_ENV_VAR, "")
    if slots.isdecimal() and int(slots) > 0:
        configs["ollama"] = configs["ollama"].model_copy(update={"max_concurrency": int(slots)})
    return configs


def _resolve_config_path(config_path: Path | None) -> Path | None:
    if config_path is not None:
        return config_path
    if env_path := os.environ.get(CONFIG_ENV_VAR):
        return Path(env_path)
    return DEFAULT_CONFIG_FILE if DEFAULT_CONFIG_FILE.exists() else None


def load_provider_configs(config_path: Path | None = None) -> dict[str, ProviderConfig]:
    """Returns the built-in providers overlaid with `[providers.<name>]` TOML tables."""
    configs = _builtin_providers()
    path = _resolve_config_path(config_path)
    if path is None:
        return configs
    try:
        with path.open("rb") as handle:
            tables: dict[str, dict[str, Any]] = tomllib.load(handle).get("providers", {})
    except (OSError, tomllib.TOMLDecodeError) as error:
        raise ProviderError(f"Cannot read provider config '{path}': {error}") from error
    for name, table in tables.items():
        base = configs[name].model_dump() if name in configs else {}
        try:
            configs[name] = ProviderConfig.model_validate({**base, **table, "name": name})
        except ValidationError as error:
            raise ProviderError(f"Invalid provider '{name}' in '{path}': {error}") from error
    return configs


def create_provider(config: ProviderConfig) -> Provider:
    if config.base_url == FAKE_CONFIG.base_url:
        return FakeProvider(config=config)
    api_key = None
    if config.api_key_env is not None:
        api_key = os.environ.get(config.api_key_env)
        if not api_key:
            raise ProviderError(
                f"Provider '{config.name}' needs the {config.api_key_env} environment variable."
            )
    return OpenAICompatProvider(config, api_key=api_key)
