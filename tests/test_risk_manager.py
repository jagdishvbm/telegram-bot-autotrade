"""
Tests for RiskManager.

All tests use an in-process mock config and require no external services.
"""

from typing import Any, Dict
from unittest.mock import MagicMock

import pytest

from utils.risk_manager import RiskManager


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------
@pytest.fixture
def mock_config() -> MagicMock:
    """Return a mock ConfigLoader with test trading configuration."""
    cfg = MagicMock()
    cfg.get.side_effect = lambda key, default=None: {
        "trading": {
            "max_daily_loss": 5000.0,
            "max_position_size": 100_000.0,
            "max_daily_trades": 10,
            "risk_per_trade": 1.0,
        }
    }.get(key, default)
    return cfg


@pytest.fixture
def rm(mock_config: MagicMock) -> RiskManager:
    """Return a RiskManager backed by the test config."""
    return RiskManager(mock_config)


@pytest.fixture
def valid_trade() -> Dict[str, Any]:
    """Return a minimal valid BUY trade dictionary."""
    return {
        "symbol": "NIFTY",
        "action": "BUY",
        "entry_price": 150.0,
        "stop_loss": 100.0,
    }


# ---------------------------------------------------------------------------
# Daily loss limit tests
# ---------------------------------------------------------------------------
def test_daily_loss_limit_not_exceeded(rm: RiskManager) -> None:
    """Loss below the limit should allow trading to continue."""
    assert rm.check_daily_loss_limit(4999.99) is True


def test_daily_loss_limit_exactly_at_limit(rm: RiskManager) -> None:
    """Loss exactly at the limit should block trading (strict <)."""
    assert rm.check_daily_loss_limit(5000.0) is False


def test_daily_loss_limit_exceeded(rm: RiskManager) -> None:
    """Loss above the limit should block trading."""
    assert rm.check_daily_loss_limit(6000.0) is False


def test_daily_loss_limit_zero(rm: RiskManager) -> None:
    """Zero loss should always be below the limit."""
    assert rm.check_daily_loss_limit(0.0) is True


# ---------------------------------------------------------------------------
# Max trades tests
# ---------------------------------------------------------------------------
def test_max_trades_not_exceeded(rm: RiskManager) -> None:
    """Trade count below max should allow more trades."""
    assert rm.check_max_trades(9) is True


def test_max_trades_exactly_at_limit(rm: RiskManager) -> None:
    """Trade count equal to max should block further trades (strict <)."""
    assert rm.check_max_trades(10) is False


def test_max_trades_exceeded(rm: RiskManager) -> None:
    """Trade count above max should block trading."""
    assert rm.check_max_trades(15) is False


def test_max_trades_zero(rm: RiskManager) -> None:
    """Zero trades should always be below the limit."""
    assert rm.check_max_trades(0) is True


# ---------------------------------------------------------------------------
# Position size calculation
# ---------------------------------------------------------------------------
def test_calculate_position_size(rm: RiskManager) -> None:
    """Standard position sizing: 1 % of 100 000 / (150 - 100) = 20 units."""
    size = rm.calculate_position_size(
        capital=100_000.0,
        risk_pct=1.0,
        entry=150.0,
        stop_loss=100.0,
    )
    assert size == 20


def test_calculate_position_size_zero_capital(rm: RiskManager) -> None:
    """Zero capital should return 0 units."""
    size = rm.calculate_position_size(capital=0.0, risk_pct=1.0, entry=150.0, stop_loss=100.0)
    assert size == 0


def test_calculate_position_size_equal_entry_sl(rm: RiskManager) -> None:
    """Entry == stop-loss should return 0 units (avoid division by zero)."""
    size = rm.calculate_position_size(capital=100_000.0, risk_pct=1.0, entry=150.0, stop_loss=150.0)
    assert size == 0


def test_calculate_position_size_capped_by_max(rm: RiskManager) -> None:
    """Position size should be capped by the max_position_size limit."""
    # 5 % of 10 000 000 / 1 = 500 000 units, but max is 100 000 / 0.01 = 10 000 000
    # With entry=0.01 the cap would be 100_000 / 0.01 = 10_000_000 – hard to trigger here.
    # Instead use a very small entry to force the cap.
    size = rm.calculate_position_size(
        capital=1_000_000.0,
        risk_pct=100.0,  # risk entire capital
        entry=1.0,
        stop_loss=0.5,
    )
    # cap: max_position_size / entry = 100_000 / 1 = 100_000
    assert size <= 100_000


# ---------------------------------------------------------------------------
# validate_trade tests
# ---------------------------------------------------------------------------
def test_validate_trade_valid(rm: RiskManager, valid_trade: Dict[str, Any]) -> None:
    """A valid BUY trade should pass validation."""
    ok, reason = rm.validate_trade(valid_trade)
    assert ok, f"Expected valid trade, got: {reason}"
    assert reason == "ok"


def test_validate_trade_invalid_missing_symbol(
    rm: RiskManager, valid_trade: Dict[str, Any]
) -> None:
    """A trade without a symbol should fail validation."""
    valid_trade.pop("symbol")
    ok, reason = rm.validate_trade(valid_trade)
    assert not ok
    assert "symbol" in reason.lower()


def test_validate_trade_invalid_action(rm: RiskManager, valid_trade: Dict[str, Any]) -> None:
    """A trade with an unrecognised action should fail validation."""
    valid_trade["action"] = "HOLD"
    ok, reason = rm.validate_trade(valid_trade)
    assert not ok
    assert "action" in reason.lower()


def test_validate_trade_sl_above_entry_buy(
    rm: RiskManager, valid_trade: Dict[str, Any]
) -> None:
    """BUY trade with SL >= entry should fail."""
    valid_trade["stop_loss"] = 200.0  # above entry 150
    ok, reason = rm.validate_trade(valid_trade)
    assert not ok
    assert "stop-loss" in reason.lower()


def test_validate_trade_negative_entry(rm: RiskManager, valid_trade: Dict[str, Any]) -> None:
    """Trade with negative entry price should fail."""
    valid_trade["entry_price"] = -10.0
    ok, reason = rm.validate_trade(valid_trade)
    assert not ok
    assert "negative" in reason.lower()


# ---------------------------------------------------------------------------
# Risk metrics
# ---------------------------------------------------------------------------
def test_get_risk_metrics(rm: RiskManager) -> None:
    """get_risk_metrics should return a dict with expected keys."""
    metrics = rm.get_risk_metrics()
    assert "max_daily_loss" in metrics
    assert "max_position_size" in metrics
    assert "max_daily_trades" in metrics
    assert "risk_per_trade" in metrics
    assert metrics["max_daily_loss"] == pytest.approx(5000.0)
    assert metrics["max_daily_trades"] == 10
