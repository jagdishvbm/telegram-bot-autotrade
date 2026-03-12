"""
Analytics module for Telegram Bot AutoTrade.

Tracks and reports trading performance metrics including win rate,
profit factor, daily PnL, and exports trade history to CSV.
"""

import csv
import logging
from datetime import date, datetime, timezone
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)


class Analytics:
    """
    In-memory trade recorder and performance calculator.

    All trades are stored in a list.  Metrics are computed on-the-fly
    from that list, so no database is required.
    """

    def __init__(self) -> None:
        self._trades: List[Dict[str, Any]] = []

    # ------------------------------------------------------------------
    # Recording
    # ------------------------------------------------------------------
    def record_trade(self, trade: Dict[str, Any]) -> None:
        """
        Add a completed trade to the analytics store.

        Args:
            trade: Trade dictionary.  Expected keys: ``symbol``,
                ``action``, ``pnl``, ``status``, ``timestamp``
                (all optional but recommended).
        """
        record = {
            "symbol": trade.get("symbol", ""),
            "action": str(trade.get("action", "")).upper(),
            "entry_price": float(trade.get("price", 0) or 0),
            "stop_loss": trade.get("stop_loss"),
            "target": trade.get("target"),
            "pnl": float(trade.get("pnl", 0) or 0),
            "status": trade.get("status", "UNKNOWN"),
            "timestamp": trade.get(
                "timestamp", datetime.now(timezone.utc).isoformat()
            ),
            "date": str(date.today()),
        }
        self._trades.append(record)
        logger.debug("Trade recorded: %s %s pnl=%.2f", record["action"], record["symbol"], record["pnl"])

    # ------------------------------------------------------------------
    # Metrics
    # ------------------------------------------------------------------
    def get_win_rate(self) -> float:
        """
        Return the fraction of trades with positive PnL.

        Returns:
            Float in ``[0.0, 1.0]``.  Returns ``0.0`` when no trades exist.
        """
        if not self._trades:
            return 0.0
        winners = sum(1 for t in self._trades if t["pnl"] > 0)
        return winners / len(self._trades)

    def get_profit_factor(self) -> float:
        """
        Return gross profit divided by gross loss.

        Returns:
            Float >= 0.  Returns ``0.0`` when there are no losing trades.
        """
        gross_profit = sum(t["pnl"] for t in self._trades if t["pnl"] > 0)
        gross_loss = sum(abs(t["pnl"]) for t in self._trades if t["pnl"] < 0)
        if gross_loss == 0:
            return 0.0
        return gross_profit / gross_loss

    def get_daily_pnl(self) -> float:
        """
        Return the total PnL for today only.

        Returns:
            Float representing today's net profit/loss.
        """
        today = str(date.today())
        return sum(t["pnl"] for t in self._trades if t.get("date") == today)

    def get_average_pnl(self) -> float:
        """Return mean PnL per trade. Returns 0.0 when no trades exist."""
        if not self._trades:
            return 0.0
        return sum(t["pnl"] for t in self._trades) / len(self._trades)

    def get_max_drawdown(self) -> float:
        """
        Calculate the maximum drawdown from cumulative PnL curve.

        Returns:
            Non-negative float representing the worst peak-to-trough decline.
        """
        if not self._trades:
            return 0.0
        cumulative = 0.0
        peak = 0.0
        max_dd = 0.0
        for t in self._trades:
            cumulative += t["pnl"]
            if cumulative > peak:
                peak = cumulative
            drawdown = peak - cumulative
            if drawdown > max_dd:
                max_dd = drawdown
        return max_dd

    # ------------------------------------------------------------------
    # Summary
    # ------------------------------------------------------------------
    def get_performance_summary(self) -> Dict[str, Any]:
        """
        Return a comprehensive performance summary dictionary.

        Returns:
            Dictionary with keys: total_trades, win_rate, profit_factor,
            daily_pnl, total_pnl, average_pnl, max_drawdown.
        """
        return {
            "total_trades": len(self._trades),
            "win_rate": round(self.get_win_rate(), 4),
            "profit_factor": round(self.get_profit_factor(), 4),
            "daily_pnl": round(self.get_daily_pnl(), 2),
            "total_pnl": round(sum(t["pnl"] for t in self._trades), 2),
            "average_pnl": round(self.get_average_pnl(), 2),
            "max_drawdown": round(self.get_max_drawdown(), 2),
        }

    # ------------------------------------------------------------------
    # Export
    # ------------------------------------------------------------------
    def export_to_csv(self, filename: str) -> None:
        """
        Export all recorded trades to a CSV file.

        Args:
            filename: Path to the output CSV file.

        Raises:
            OSError: If the file cannot be written.
        """
        if not self._trades:
            logger.warning("No trades to export.")
            return

        fieldnames = [
            "timestamp", "date", "symbol", "action",
            "entry_price", "stop_loss", "target", "pnl", "status",
        ]
        with open(filename, "w", newline="", encoding="utf-8") as csvfile:
            writer = csv.DictWriter(csvfile, fieldnames=fieldnames, extrasaction="ignore")
            writer.writeheader()
            writer.writerows(self._trades)

        logger.info("Exported %d trades to '%s'.", len(self._trades), filename)

    def reset(self) -> None:
        """Clear all recorded trades (useful for testing)."""
        self._trades.clear()

    def __len__(self) -> int:
        return len(self._trades)
