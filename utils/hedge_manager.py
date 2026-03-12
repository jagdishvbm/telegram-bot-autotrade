"""
Hedge manager for Telegram Bot AutoTrade.

Provides delta-neutral hedging logic for options positions.
"""

import logging
import math
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)


class HedgeManager:
    """
    Manages delta-neutral hedging for options positions.

    Uses the Black-Scholes approximation for delta estimation and
    maintains a log of active hedges.
    """

    def __init__(self, hedge_ratio: float = 1.0) -> None:
        self.hedge_ratio = hedge_ratio
        self._active_hedges: List[Dict[str, Any]] = []

    # ------------------------------------------------------------------
    # Delta calculation (simplified Black-Scholes approximation)
    # ------------------------------------------------------------------
    @staticmethod
    def _estimate_delta(
        option_type: str,
        spot: float,
        strike: float,
        ttm: float = 0.1,
        volatility: float = 0.2,
    ) -> float:
        """
        Estimate option delta using a simplified normal approximation.

        Args:
            option_type: ``"CE"`` or ``"PE"``.
            spot: Current spot price of the underlying.
            strike: Option strike price.
            ttm: Time to maturity in years.
            volatility: Annualised implied volatility (e.g. 0.20 = 20 %).

        Returns:
            Delta value in ``[-1.0, 1.0]``.
        """
        if spot <= 0 or strike <= 0 or ttm <= 0 or volatility <= 0:
            return 0.5 if option_type.upper() in ("CE", "CALL") else -0.5

        try:
            d1 = (math.log(spot / strike) + 0.5 * volatility ** 2 * ttm) / (
                volatility * math.sqrt(ttm)
            )
            # Standard normal CDF approximation
            cdf = 0.5 * (1 + math.erf(d1 / math.sqrt(2)))
            return cdf if option_type.upper() in ("CE", "CALL") else cdf - 1.0
        except (ValueError, ZeroDivisionError):
            return 0.0

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------
    def calculate_hedge(self, position: Dict[str, Any]) -> Dict[str, Any]:
        """
        Calculate the hedge order required to neutralise the given position.

        Args:
            position: Dictionary with keys: ``symbol``, ``option_type``,
                ``quantity``, ``spot_price``, ``strike`` (optional),
                ``ttm`` (optional), ``volatility`` (optional).

        Returns:
            Hedge order dictionary with keys: ``symbol``, ``action``,
            ``quantity``, ``delta``, ``hedge_ratio``.
        """
        option_type: str = str(position.get("option_type", "CE")).upper()
        quantity: int = int(position.get("quantity", 0))
        spot: float = float(position.get("spot_price", 0))
        strike: float = float(position.get("strike", spot))
        ttm: float = float(position.get("ttm", 0.1))
        vol: float = float(position.get("volatility", 0.2))

        delta = self._estimate_delta(option_type, spot, strike, ttm, vol)
        hedge_qty = abs(int(delta * quantity * self.hedge_ratio))

        hedge_action = "SELL" if delta > 0 else "BUY"

        return {
            "symbol": position.get("symbol", ""),
            "action": hedge_action,
            "quantity": hedge_qty,
            "delta": round(delta, 4),
            "hedge_ratio": self.hedge_ratio,
        }

    def apply_hedge(self, position: Dict[str, Any]) -> bool:
        """
        Record the hedge for a position in the active hedges list.

        In production this would submit the hedge order to the broker;
        here it stores it in memory for tracking.

        Args:
            position: Position dictionary (same format as
                :meth:`calculate_hedge`).

        Returns:
            ``True`` if the hedge was accepted, ``False`` otherwise.
        """
        hedge = self.calculate_hedge(position)
        if hedge["quantity"] == 0:
            logger.info("Zero-quantity hedge calculated; skipping.")
            return False

        hedge["original_position"] = position
        self._active_hedges.append(hedge)
        logger.info(
            "Hedge applied: %s %s x%d (delta=%.4f)",
            hedge["action"],
            hedge["symbol"],
            hedge["quantity"],
            hedge["delta"],
        )
        return True

    def monitor_delta(self) -> float:
        """
        Return the aggregate net delta across all active hedges.

        Returns:
            Signed float representing the portfolio delta.
        """
        if not self._active_hedges:
            return 0.0
        total_delta = sum(
            h["delta"] * h.get("quantity", 0) * (-1 if h["action"] == "SELL" else 1)
            for h in self._active_hedges
        )
        logger.debug("Aggregate portfolio delta: %.4f", total_delta)
        return round(total_delta, 4)

    def clear_hedges(self) -> None:
        """Remove all tracked hedges (e.g. after positions are closed)."""
        self._active_hedges.clear()

    @property
    def active_hedges(self) -> List[Dict[str, Any]]:
        """Return a copy of the active hedges list."""
        return list(self._active_hedges)
