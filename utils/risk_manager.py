"""
Risk manager for Telegram Bot AutoTrade.

Enforces trading risk rules including daily loss limits, position sizing,
maximum trade counts, and per-trade validation.
"""

import logging
from typing import Any, Dict, Tuple

logger = logging.getLogger(__name__)

_DEFAULT_MAX_DAILY_LOSS: float = 5000.0
_DEFAULT_MAX_POSITION_SIZE: float = 100_000.0
_DEFAULT_MAX_DAILY_TRADES: int = 20
_DEFAULT_RISK_PCT: float = 1.0


class RiskManager:
    """
    Enforces risk constraints before any trade is executed.

    Configuration is read from a :class:`~utils.config_loader.ConfigLoader`
    instance (``trading`` section) and can be overridden at construction
    time for testing purposes.
    """

    def __init__(self, config: Any = None) -> None:
        trading_cfg: Dict[str, Any] = {}
        if config is not None:
            trading_cfg = config.get("trading") or {}

        self.max_daily_loss: float = float(
            trading_cfg.get("max_daily_loss", _DEFAULT_MAX_DAILY_LOSS)
        )
        self.max_position_size: float = float(
            trading_cfg.get("max_position_size", _DEFAULT_MAX_POSITION_SIZE)
        )
        self.max_daily_trades: int = int(
            trading_cfg.get("max_daily_trades", _DEFAULT_MAX_DAILY_TRADES)
        )
        self.risk_per_trade: float = float(
            trading_cfg.get("risk_per_trade", _DEFAULT_RISK_PCT)
        )

    # ------------------------------------------------------------------
    # Limit checks
    # ------------------------------------------------------------------
    def check_daily_loss_limit(self, current_loss: float) -> bool:
        """
        Check whether the cumulative daily loss is within the allowed limit.

        Args:
            current_loss: Total absolute loss incurred today (positive number).

        Returns:
            ``True`` if trading may continue, ``False`` if the limit is hit.
        """
        allowed = current_loss < self.max_daily_loss
        if not allowed:
            logger.warning(
                "Daily loss limit reached: %.2f >= %.2f",
                current_loss,
                self.max_daily_loss,
            )
        return allowed

    def check_max_trades(self, trades_today: int) -> bool:
        """
        Check whether the maximum number of daily trades has been reached.

        Args:
            trades_today: Number of trades already executed today.

        Returns:
            ``True`` if more trades are allowed, ``False`` otherwise.
        """
        allowed = trades_today < self.max_daily_trades
        if not allowed:
            logger.warning(
                "Max daily trades reached: %d >= %d",
                trades_today,
                self.max_daily_trades,
            )
        return allowed

    # ------------------------------------------------------------------
    # Position sizing
    # ------------------------------------------------------------------
    def calculate_position_size(
        self,
        capital: float,
        risk_pct: float,
        entry: float,
        stop_loss: float,
    ) -> int:
        """
        Calculate the number of units to trade using fixed fractional sizing.

        Formula: ``floor( (capital * risk_pct / 100) / |entry - stop_loss| )``

        Args:
            capital: Total available trading capital.
            risk_pct: Percentage of capital to risk (e.g. ``1.0`` for 1 %).
            entry: Entry price of the trade.
            stop_loss: Stop-loss price of the trade.

        Returns:
            Integer number of units/lots to trade (minimum 0).
        """
        if entry <= 0 or capital <= 0:
            return 0
        risk_amount = capital * (risk_pct / 100.0)
        price_diff = abs(entry - stop_loss)
        if price_diff == 0:
            logger.warning("Entry equals stop-loss; cannot calculate position size.")
            return 0
        size = int(risk_amount / price_diff)
        # Cap by max position notional
        max_units = int(self.max_position_size / entry) if entry > 0 else size
        return min(size, max_units)

    # ------------------------------------------------------------------
    # Trade-level validation
    # ------------------------------------------------------------------
    def validate_trade(self, trade: Dict[str, Any]) -> Tuple[bool, str]:
        """
        Perform comprehensive risk validation on a trade signal.

        Args:
            trade: Signal / trade dictionary.

        Returns:
            ``(True, "ok")`` if the trade passes all checks, or
            ``(False, reason)`` describing the first failed check.
        """
        symbol: str = trade.get("symbol", "")
        if not symbol:
            return False, "missing symbol"

        action: str = str(trade.get("action", "")).upper()
        if action not in ("BUY", "SELL"):
            return False, f"invalid action: {action!r}"

        entry: float = float(trade.get("entry_price", 0) or 0)
        if entry < 0:
            return False, "negative entry price"

        stop_loss = trade.get("stop_loss")
        if stop_loss is not None:
            sl = float(stop_loss)
            if action == "BUY" and sl >= entry and entry > 0:
                return False, "stop-loss must be below entry for BUY"
            if action == "SELL" and sl <= entry and entry > 0:
                return False, "stop-loss must be above entry for SELL"

        return True, "ok"

    # ------------------------------------------------------------------
    # Metrics
    # ------------------------------------------------------------------
    def get_risk_metrics(self) -> Dict[str, Any]:
        """
        Return the current risk configuration as a metrics dictionary.

        Returns:
            Dictionary with max_daily_loss, max_position_size,
            max_daily_trades, and risk_per_trade.
        """
        return {
            "max_daily_loss": self.max_daily_loss,
            "max_position_size": self.max_position_size,
            "max_daily_trades": self.max_daily_trades,
            "risk_per_trade": self.risk_per_trade,
        }
