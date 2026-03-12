"""
Thread-safe state manager with JSON persistence.

Maintains in-memory application state and persists it to disk so that
the bot can resume after a restart without losing daily statistics.
"""

import json
import logging
import os
import threading
from datetime import date
from typing import Any, Dict, Optional

logger = logging.getLogger(__name__)


class StateManager:
    """
    Thread-safe key-value store backed by a JSON file.

    All public methods acquire an internal :class:`threading.Lock` before
    reading or mutating state, making them safe to call from multiple
    threads (e.g. Flask + trading engine).
    """

    def __init__(self, persist_path: str = "data/state.json") -> None:
        self._persist_path = persist_path
        self._lock = threading.Lock()
        self._state: Dict[str, Any] = {}
        self._load()

    # ------------------------------------------------------------------
    # Generic state operations
    # ------------------------------------------------------------------
    def get_state(self, key: str, default: Any = None) -> Any:
        """
        Retrieve the value stored under *key*.

        Args:
            key: State key.
            default: Returned when *key* is absent.

        Returns:
            Stored value or *default*.
        """
        with self._lock:
            return self._state.get(key, default)

    def set_state(self, key: str, value: Any) -> None:
        """
        Store *value* under *key* and persist to disk.

        Args:
            key: State key.
            value: JSON-serialisable value.
        """
        with self._lock:
            self._state[key] = value
            self._persist()

    def delete_state(self, key: str) -> None:
        """
        Remove a key from the state store.

        Args:
            key: Key to remove.  No-op if absent.
        """
        with self._lock:
            self._state.pop(key, None)
            self._persist()

    def clear(self) -> None:
        """Wipe the entire state store and persist the empty state."""
        with self._lock:
            self._state.clear()
            self._persist()

    # ------------------------------------------------------------------
    # Trade statistics
    # ------------------------------------------------------------------
    def update_trade_stats(self, trade: Dict[str, Any]) -> None:
        """
        Update today's cumulative trade statistics with a new trade record.

        Args:
            trade: Dictionary containing at least ``status``, ``pnl`` (optional),
                and ``action`` keys.
        """
        with self._lock:
            today = str(date.today())
            daily: Dict[str, Any] = self._state.get("daily_stats", {})

            if daily.get("date") != today:
                # New day: reset counters
                daily = {
                    "date": today,
                    "total_trades": 0,
                    "winning_trades": 0,
                    "losing_trades": 0,
                    "total_pnl": 0.0,
                    "total_loss": 0.0,
                    "trades": [],
                }

            daily["total_trades"] = daily.get("total_trades", 0) + 1

            pnl: float = float(trade.get("pnl", 0.0))
            daily["total_pnl"] = daily.get("total_pnl", 0.0) + pnl

            if pnl > 0:
                daily["winning_trades"] = daily.get("winning_trades", 0) + 1
            elif pnl < 0:
                daily["losing_trades"] = daily.get("losing_trades", 0) + 1
                daily["total_loss"] = daily.get("total_loss", 0.0) + abs(pnl)

            # Keep a light-weight summary per trade (not the full dict)
            summary = {
                "symbol": trade.get("symbol"),
                "action": trade.get("action"),
                "pnl": pnl,
                "status": trade.get("status"),
            }
            daily.setdefault("trades", []).append(summary)

            self._state["daily_stats"] = daily
            self._persist()

    def get_daily_stats(self) -> Dict[str, Any]:
        """
        Return today's trading statistics.

        Returns:
            Dictionary with keys: date, total_trades, winning_trades,
            losing_trades, total_pnl, total_loss, trades.
        """
        with self._lock:
            today = str(date.today())
            daily: Dict[str, Any] = self._state.get("daily_stats", {})
            if daily.get("date") != today:
                return {
                    "date": today,
                    "total_trades": 0,
                    "winning_trades": 0,
                    "losing_trades": 0,
                    "total_pnl": 0.0,
                    "total_loss": 0.0,
                    "trades": [],
                }
            return dict(daily)

    # ------------------------------------------------------------------
    # Persistence helpers
    # ------------------------------------------------------------------
    def _persist(self) -> None:
        """Write the current state to the JSON file (called under lock)."""
        try:
            dir_path = os.path.dirname(self._persist_path)
            if dir_path:
                os.makedirs(dir_path, exist_ok=True)
            with open(self._persist_path, "w", encoding="utf-8") as fh:
                json.dump(self._state, fh, indent=2, default=str)
        except OSError as exc:
            logger.error("Failed to persist state: %s", exc)

    def _load(self) -> None:
        """Load state from the JSON file if it exists."""
        if not os.path.exists(self._persist_path):
            logger.debug("No existing state file at '%s'.", self._persist_path)
            return
        try:
            with open(self._persist_path, "r", encoding="utf-8") as fh:
                self._state = json.load(fh)
            logger.debug("State loaded from '%s'.", self._persist_path)
        except (OSError, json.JSONDecodeError) as exc:
            logger.warning("Could not load state file: %s", exc)
            self._state = {}
