"""
Tests for SignalValidator.

All tests use mock config and require no external dependencies.
"""

from typing import Any, Dict
from unittest.mock import MagicMock

import pytest

from utils.signal_validator import SignalValidator


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------
@pytest.fixture
def mock_config() -> MagicMock:
    """Return a mock ConfigLoader with default signal_parser settings."""
    cfg = MagicMock()
    cfg.get.side_effect = lambda key, default=None: {
        "signal_parser": {
            "confidence_threshold": 0.5,
            "symbol_whitelist": [],
            "symbol_blacklist": [],
        }
    }.get(key, default)
    return cfg


@pytest.fixture
def validator(mock_config: MagicMock) -> SignalValidator:
    """Return a SignalValidator backed by the mock config."""
    return SignalValidator(mock_config)


@pytest.fixture
def valid_signal() -> Dict[str, Any]:
    """Return a minimal valid BUY signal dictionary."""
    return {
        "symbol": "NIFTY",
        "action": "BUY",
        "entry_price": 150.0,
        "stop_loss": 100.0,
        "targets": [200.0],
        "confidence": 0.8,
    }


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------
def test_valid_signal_passes(validator: SignalValidator, valid_signal: Dict[str, Any]) -> None:
    """A fully populated valid signal should pass all checks."""
    ok, reason = validator.validate(valid_signal)
    assert ok, f"Expected pass but got reason: {reason}"
    assert reason == "ok"


def test_missing_symbol_fails(validator: SignalValidator, valid_signal: Dict[str, Any]) -> None:
    """Signal without a symbol should fail."""
    valid_signal.pop("symbol")
    ok, reason = validator.validate(valid_signal)
    assert not ok
    assert "symbol" in reason.lower()


def test_missing_action_fails(validator: SignalValidator, valid_signal: Dict[str, Any]) -> None:
    """Signal without an action should fail."""
    valid_signal.pop("action")
    ok, reason = validator.validate(valid_signal)
    assert not ok
    assert "action" in reason.lower()


def test_invalid_action_fails(validator: SignalValidator, valid_signal: Dict[str, Any]) -> None:
    """Signal with an unrecognised action should fail."""
    valid_signal["action"] = "HOLD"
    ok, reason = validator.validate(valid_signal)
    assert not ok
    assert "action" in reason.lower()


def test_negative_price_fails(validator: SignalValidator, valid_signal: Dict[str, Any]) -> None:
    """Signal with a negative entry price should fail."""
    valid_signal["entry_price"] = -50.0
    ok, reason = validator.validate(valid_signal)
    assert not ok
    assert "negative" in reason.lower()


def test_sl_above_entry_for_buy_fails(
    validator: SignalValidator, valid_signal: Dict[str, Any]
) -> None:
    """For BUY: stop-loss at or above entry price should fail."""
    valid_signal["stop_loss"] = 200.0  # above entry_price 150
    ok, reason = validator.validate(valid_signal)
    assert not ok
    assert "stop-loss" in reason.lower()


def test_confidence_below_threshold_fails(
    validator: SignalValidator, valid_signal: Dict[str, Any]
) -> None:
    """Signal with confidence below the threshold should fail."""
    valid_signal["confidence"] = 0.2  # threshold is 0.5
    ok, reason = validator.validate(valid_signal)
    assert not ok
    assert "confidence" in reason.lower()


def test_sell_signal_sl_below_entry_fails(
    validator: SignalValidator, valid_signal: Dict[str, Any]
) -> None:
    """For SELL: stop-loss at or below entry price should fail."""
    valid_signal["action"] = "SELL"
    valid_signal["entry_price"] = 200.0
    valid_signal["stop_loss"] = 100.0  # below entry for SELL
    ok, reason = validator.validate(valid_signal)
    assert not ok
    assert "stop-loss" in reason.lower()


def test_blacklisted_symbol_fails(mock_config: MagicMock, valid_signal: Dict[str, Any]) -> None:
    """A blacklisted symbol should be rejected."""
    mock_config.get.side_effect = lambda key, default=None: {
        "signal_parser": {
            "confidence_threshold": 0.0,
            "symbol_whitelist": [],
            "symbol_blacklist": ["NIFTY"],
        }
    }.get(key, default)
    v = SignalValidator(mock_config)
    valid_signal["confidence"] = 1.0
    ok, reason = v.validate(valid_signal)
    assert not ok
    assert "blacklist" in reason.lower()


def test_signal_no_confidence_passes(
    validator: SignalValidator, valid_signal: Dict[str, Any]
) -> None:
    """A signal with no confidence field should pass the confidence check."""
    valid_signal.pop("confidence")
    ok, reason = validator.validate(valid_signal)
    assert ok, f"Expected pass but got: {reason}"


def test_negative_stop_loss_fails(
    validator: SignalValidator, valid_signal: Dict[str, Any]
) -> None:
    """A negative stop-loss value should be rejected."""
    valid_signal["stop_loss"] = -10.0
    ok, reason = validator.validate(valid_signal)
    assert not ok
    assert "negative" in reason.lower()
