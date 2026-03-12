"""
Signal validator for Telegram Bot AutoTrade.

Validates parsed trading signals against a set of configurable rules
before they are forwarded to the risk manager and execution layer.
"""

import logging
from typing import Any, Dict, List, Optional, Set, Tuple

logger = logging.getLogger(__name__)

_VALID_ACTIONS: Set[str] = {"BUY", "SELL"}
_VALID_OPTION_TYPES: Set[str] = {"CE", "PE", "CALL", "PUT", ""}

_DEFAULT_CONFIDENCE_THRESHOLD = 0.5
_DEFAULT_SYMBOL_WHITELIST: List[str] = []
_DEFAULT_SYMBOL_BLACKLIST: List[str] = []


class SignalValidator:
    """
    Validates a parsed signal dictionary against configurable rules.

    Rules applied (in order):
    1. Required field check (symbol, action)
    2. Action normalisation and validity
    3. Price non-negativity (entry_price, stop_loss, targets)
    4. BUY: stop_loss < entry_price
    5. SELL: stop_loss > entry_price
    6. Confidence threshold
    7. Symbol whitelist / blacklist
    """

    def __init__(self, config: Any = None) -> None:
        parser_cfg: Dict[str, Any] = {}
        if config is not None:
            parser_cfg = config.get("signal_parser") or {}

        self.confidence_threshold: float = float(
            parser_cfg.get("confidence_threshold", _DEFAULT_CONFIDENCE_THRESHOLD)
        )
        self.symbol_whitelist: List[str] = [
            s.upper() for s in parser_cfg.get("symbol_whitelist", _DEFAULT_SYMBOL_WHITELIST)
        ]
        self.symbol_blacklist: List[str] = [
            s.upper() for s in parser_cfg.get("symbol_blacklist", _DEFAULT_SYMBOL_BLACKLIST)
        ]

    # ------------------------------------------------------------------
    # Main validation entry point
    # ------------------------------------------------------------------
    def validate(self, signal: Dict[str, Any]) -> Tuple[bool, str]:
        """
        Run all validation rules on *signal*.

        Args:
            signal: Parsed signal dictionary.

        Returns:
            ``(True, "ok")`` when the signal passes all checks, or
            ``(False, reason)`` for the first failing check.
        """
        checks = [
            self._check_required_fields,
            self._check_action,
            self._check_prices,
            self._check_sl_vs_entry,
            self._check_confidence,
            self._check_symbol_lists,
        ]
        for check in checks:
            ok, reason = check(signal)
            if not ok:
                return False, reason
        return True, "ok"

    # ------------------------------------------------------------------
    # Individual checks
    # ------------------------------------------------------------------
    def _check_required_fields(self, signal: Dict[str, Any]) -> Tuple[bool, str]:
        """Ensure mandatory fields are present and non-empty."""
        for field in ("symbol", "action"):
            if not signal.get(field):
                return False, f"missing required field: {field!r}"
        return True, "ok"

    def _check_action(self, signal: Dict[str, Any]) -> Tuple[bool, str]:
        """Validate that action is BUY or SELL."""
        action = str(signal.get("action", "")).upper()
        if action not in _VALID_ACTIONS:
            return False, f"invalid action: {action!r} (must be BUY or SELL)"
        return True, "ok"

    def _check_prices(self, signal: Dict[str, Any]) -> Tuple[bool, str]:
        """Ensure prices are non-negative."""
        for price_field in ("entry_price", "stop_loss"):
            value = signal.get(price_field)
            if value is not None:
                try:
                    if float(value) < 0:
                        return False, f"{price_field} must not be negative"
                except (TypeError, ValueError):
                    return False, f"{price_field} is not a valid number"

        targets = signal.get("targets") or []
        for i, t in enumerate(targets):
            try:
                if float(t) < 0:
                    return False, f"target[{i}] must not be negative"
            except (TypeError, ValueError):
                return False, f"target[{i}] is not a valid number"

        return True, "ok"

    def _check_sl_vs_entry(self, signal: Dict[str, Any]) -> Tuple[bool, str]:
        """Validate stop-loss direction relative to entry price."""
        entry = signal.get("entry_price")
        sl = signal.get("stop_loss")
        action = str(signal.get("action", "")).upper()

        if entry is None or sl is None:
            return True, "ok"  # cannot check without both values

        try:
            entry_f = float(entry)
            sl_f = float(sl)
        except (TypeError, ValueError):
            return True, "ok"

        if entry_f <= 0:
            return True, "ok"  # market orders – skip check

        if action == "BUY" and sl_f >= entry_f:
            return False, "stop-loss must be below entry price for BUY"
        if action == "SELL" and sl_f <= entry_f:
            return False, "stop-loss must be above entry price for SELL"

        return True, "ok"

    def _check_confidence(self, signal: Dict[str, Any]) -> Tuple[bool, str]:
        """Reject signals whose confidence is below the threshold."""
        confidence = signal.get("confidence")
        if confidence is None:
            return True, "ok"  # no confidence supplied – pass
        try:
            if float(confidence) < self.confidence_threshold:
                return (
                    False,
                    f"confidence {confidence:.2f} below threshold {self.confidence_threshold:.2f}",
                )
        except (TypeError, ValueError):
            pass
        return True, "ok"

    def _check_symbol_lists(self, signal: Dict[str, Any]) -> Tuple[bool, str]:
        """Apply whitelist / blacklist filtering on the symbol."""
        symbol: str = str(signal.get("symbol", "")).upper()

        if self.symbol_blacklist and symbol in self.symbol_blacklist:
            return False, f"symbol {symbol!r} is blacklisted"

        if self.symbol_whitelist and symbol not in self.symbol_whitelist:
            return False, f"symbol {symbol!r} is not in the whitelist"

        return True, "ok"
