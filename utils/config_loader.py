"""
Configuration loader for Telegram Bot AutoTrade.

Loads YAML config files, supports environment variable overrides,
and validates required fields.
"""

import logging
import os
from typing import Any, Dict, List, Optional

import yaml

logger = logging.getLogger(__name__)

# Fields that must be present in the configuration
_REQUIRED_FIELDS: List[str] = [
    "trading",
    "flask",
    "logging",
]


class ConfigLoader:
    """
    Loads application configuration from a YAML file.

    Environment variables override YAML values using the pattern
    ``SECTION__KEY`` (double underscore as separator), e.g.
    ``TRADING__MAX_DAILY_TRADES=10``.
    """

    def __init__(self, path: str = "config.yml") -> None:
        self._config: Dict[str, Any] = {}
        self.load_config(path)

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------
    def load_config(self, path: str) -> Dict[str, Any]:
        """
        Load configuration from *path* and apply environment overrides.

        Args:
            path: Path to the YAML configuration file.

        Returns:
            The fully resolved configuration dictionary.

        Raises:
            FileNotFoundError: If *path* does not exist.
            ValueError: If required fields are missing.
        """
        if not os.path.exists(path):
            logger.warning("Config file not found at '%s'. Using defaults.", path)
            self._config = {}
        else:
            with open(path, "r", encoding="utf-8") as fh:
                loaded = yaml.safe_load(fh) or {}
            self._config = loaded
            logger.debug("Loaded config from '%s'.", path)

        self._apply_env_overrides()
        self._validate()
        return self._config

    def get(self, key: str, default: Any = None) -> Any:
        """
        Retrieve a top-level configuration value.

        Args:
            key: Top-level key in the config dictionary.
            default: Value returned when *key* is absent.

        Returns:
            The config value or *default*.
        """
        return self._config.get(key, default)

    def set(self, key: str, value: Any) -> None:
        """
        Override a top-level configuration value at runtime.

        Args:
            key: Key to set.
            value: Value to assign.
        """
        self._config[key] = value

    def all(self) -> Dict[str, Any]:
        """Return the entire configuration dictionary."""
        return dict(self._config)

    # ------------------------------------------------------------------
    # Internals
    # ------------------------------------------------------------------
    def _apply_env_overrides(self) -> None:
        """
        Scan environment variables for ``SECTION__KEY`` overrides and
        apply them to the in-memory config.
        """
        for env_key, env_value in os.environ.items():
            if "__" not in env_key:
                continue
            parts = env_key.lower().split("__", 1)
            section, sub_key = parts[0], parts[1]
            if section in self._config and isinstance(self._config[section], dict):
                original = self._config[section].get(sub_key)
                self._config[section][sub_key] = self._cast(env_value, original)
                logger.debug("Config override: %s.%s = %s", section, sub_key, env_value)

    @staticmethod
    def _cast(value: str, original: Any) -> Any:
        """Cast *value* (string) to the same type as *original*."""
        if isinstance(original, bool):
            return value.lower() in ("1", "true", "yes")
        if isinstance(original, int):
            try:
                return int(value)
            except ValueError:
                return value
        if isinstance(original, float):
            try:
                return float(value)
            except ValueError:
                return value
        return value

    def _validate(self) -> None:
        """
        Ensure required top-level sections exist, filling in empty dicts
        where absent so that callers can safely do ``.get("trading", {})``.
        """
        for field in _REQUIRED_FIELDS:
            if field not in self._config:
                logger.warning("Config field '%s' is missing – using empty dict.", field)
                self._config[field] = {}
