"""
Enhanced signal parser for Telegram Bot AutoTrade.

Parses natural-language trading signals from Telegram messages into
structured dictionaries using multiple regex patterns and a confidence
scoring system.
"""

import logging
import re
from typing import Any, Dict, List, Optional, Tuple

from utils.error_handlers import SignalParseError

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Normalisation maps
# ---------------------------------------------------------------------------
_ACTION_MAP = {
    "buy": "BUY",
    "bought": "BUY",
    "long": "BUY",
    "sell": "SELL",
    "sold": "SELL",
    "short": "SELL",
}

_OPTION_TYPE_MAP = {
    "ce": "CE",
    "call": "CE",
    "pe": "PE",
    "put": "PE",
}

# ---------------------------------------------------------------------------
# Regex patterns
# ---------------------------------------------------------------------------
# Pattern 1: "BUY NIFTY 18000 CE @ 150, SL: 100, Target: 200"
_PAT1 = re.compile(
    r"(?P<action>buy|sell)\s+"
    r"(?P<symbol>[A-Z&a-z]+)\s+"
    r"(?P<strike>\d+(?:\.\d+)?)\s+"
    r"(?P<option_type>CE|PE|CALL|PUT)\s+"
    r"@\s*(?P<entry>\d+(?:\.\d+)?)"
    r"(?:[,\s]+(?:SL|S/L|STOPLOSS|STOP.?LOSS)\s*[:\-]?\s*(?P<sl>\d+(?:\.\d+)?))?"
    r"(?:[,\s]+(?:TARGET|TGT|TP|T)\s*[:\-]?\s*(?P<target>\d+(?:\.\d+)?))?",
    re.IGNORECASE,
)

# Pattern 2: "SELL BANKNIFTY 42000 PE @ 200 SL 150 TGT 250"
_PAT2 = re.compile(
    r"(?P<action>buy|sell)\s+"
    r"(?P<symbol>[A-Z&a-z]+)\s+"
    r"(?P<strike>\d+(?:\.\d+)?)\s+"
    r"(?P<option_type>CE|PE|CALL|PUT)\s+"
    r"@\s*(?P<entry>\d+(?:\.\d+)?)"
    r"(?:\s+(?:SL|STOP.?LOSS)\s+(?P<sl>\d+(?:\.\d+)?))?"
    r"(?:\s+(?:TGT|TARGET|TP)\s+(?P<target>\d+(?:\.\d+)?))?",
    re.IGNORECASE,
)

# Pattern 3: "Buy RELIANCE above 2500 SL 2450 Target 2600"
_PAT3 = re.compile(
    r"(?P<action>buy|sell)\s+"
    r"(?P<symbol>[A-Z&a-z]+)\s+"
    r"(?:above|below|@|near)?\s*"
    r"(?P<entry>\d+(?:\.\d+)?)"
    r"(?:\s+(?:SL|STOP.?LOSS)\s+(?P<sl>\d+(?:\.\d+)?))?"
    r"(?:\s+(?:TARGET|TGT|TP|T)\s+(?P<target>\d+(?:\.\d+)?))?",
    re.IGNORECASE,
)

# Pattern 4: "NIFTY 18000 CE BUY @ 150 SL 100 TARGET 200"
_PAT4 = re.compile(
    r"(?P<symbol>[A-Z&a-z]+)\s+"
    r"(?P<strike>\d+(?:\.\d+)?)\s+"
    r"(?P<option_type>CE|PE|CALL|PUT)\s+"
    r"(?P<action>BUY|SELL)\s+"
    r"@\s*(?P<entry>\d+(?:\.\d+)?)"
    r"(?:\s+(?:SL|STOP.?LOSS)\s+(?P<sl>\d+(?:\.\d+)?))?"
    r"(?:\s+(?:TARGET|TGT|TP)\s+(?P<target>\d+(?:\.\d+)?))?",
    re.IGNORECASE,
)

# Multiple target pattern: "Target 1: 200  Target 2: 250"
_MULTI_TARGET = re.compile(
    r"(?:TARGET|TGT|TP|T)\s*\d*\s*[:\-]?\s*(\d+(?:\.\d+)?)",
    re.IGNORECASE,
)

_PATTERNS: List[Tuple[str, re.Pattern]] = [  # type: ignore[type-arg]
    ("format4", _PAT4),
    ("format1", _PAT1),
    ("format2", _PAT2),
    ("format3", _PAT3),
]


class EnhancedSignalParser:
    """
    Multi-pattern Telegram signal parser.

    Tries each regex pattern in order of specificity.  The first match
    is used to build the result dictionary.  A confidence score (0–1) is
    computed based on how many expected fields were successfully extracted.
    """

    def __init__(self, confidence_threshold: float = 0.0) -> None:
        """
        Args:
            confidence_threshold: Minimum confidence to return a result.
                Signals below this threshold are treated as failed parses.
        """
        self.confidence_threshold = confidence_threshold

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------
    def parse_signal(self, text: str) -> Dict[str, Any]:
        """
        Parse a raw Telegram message into a structured signal dictionary.

        Tries each built-in pattern in order.  Returns the first
        successful match that meets the confidence threshold.

        Args:
            text: Raw message text from Telegram.

        Returns:
            Signal dictionary with keys:
            ``symbol``, ``action``, ``strike``, ``option_type``,
            ``entry_price``, ``stop_loss``, ``targets``,
            ``confidence``, ``raw_text``.
            Returns an empty dict ``{}`` when parsing fails.

        Raises:
            SignalParseError: When *text* is empty or ``None``.
        """
        if not text or not text.strip():
            raise SignalParseError("Cannot parse empty signal text.")

        cleaned = self._clean_text(text)

        for fmt_name, pattern in _PATTERNS:
            match = pattern.search(cleaned)
            if match:
                result = self._build_result(match, cleaned, fmt_name)
                if result and result.get("confidence", 0) >= self.confidence_threshold:
                    logger.debug(
                        "Signal parsed via %s: %s %s (confidence=%.2f)",
                        fmt_name,
                        result.get("action"),
                        result.get("symbol"),
                        result.get("confidence", 0),
                    )
                    return result

        logger.debug("No pattern matched for message: %.60s…", cleaned)
        return {}

    # ------------------------------------------------------------------
    # Internals
    # ------------------------------------------------------------------
    @staticmethod
    def _clean_text(text: str) -> str:
        """Normalise whitespace and strip zero-width characters."""
        text = re.sub(r"[\u200b-\u200d\ufeff]", "", text)
        text = re.sub(r"\s+", " ", text)
        return text.strip()

    def _build_result(
        self, match: re.Match, raw_text: str, fmt: str  # type: ignore[type-arg]
    ) -> Optional[Dict[str, Any]]:
        """
        Convert a regex match object into a normalised result dictionary.

        Args:
            match: A successful regex match.
            raw_text: The cleaned original text (for ``raw_text`` field).
            fmt: Pattern format name (used in debug logs).

        Returns:
            Result dictionary or ``None`` if the match lacks required fields.
        """
        groups = match.groupdict()

        action_raw = groups.get("action", "")
        action = _ACTION_MAP.get(action_raw.lower(), action_raw.upper()) if action_raw else ""
        if not action:
            return None

        symbol = (groups.get("symbol") or "").upper().strip()
        if not symbol:
            return None

        option_type_raw = (groups.get("option_type") or "").strip()
        option_type = _OPTION_TYPE_MAP.get(option_type_raw.lower(), option_type_raw.upper())

        strike = self._to_float(groups.get("strike"))
        entry_price = self._to_float(groups.get("entry"))
        stop_loss = self._to_float(groups.get("sl"))

        # Gather all targets (single + multi-target patterns)
        targets: List[float] = []
        single_tgt = self._to_float(groups.get("target"))
        if single_tgt is not None:
            targets.append(single_tgt)
        for m in _MULTI_TARGET.finditer(raw_text):
            val = self._to_float(m.group(1))
            if val is not None and val not in targets:
                targets.append(val)

        confidence = self._compute_confidence(
            entry_price=entry_price,
            stop_loss=stop_loss,
            targets=targets,
            option_type=option_type,
            strike=strike,
        )

        return {
            "symbol": symbol,
            "action": action,
            "strike": strike,
            "option_type": option_type,
            "entry_price": entry_price,
            "stop_loss": stop_loss,
            "targets": targets,
            "confidence": round(confidence, 3),
            "raw_text": raw_text,
        }

    @staticmethod
    def _to_float(value: Optional[str]) -> Optional[float]:
        """Convert a string to float, returning ``None`` on failure."""
        if value is None:
            return None
        try:
            return float(str(value).replace(",", ""))
        except (ValueError, TypeError):
            return None

    @staticmethod
    def _compute_confidence(
        entry_price: Optional[float],
        stop_loss: Optional[float],
        targets: List[float],
        option_type: str,
        strike: Optional[float],
    ) -> float:
        """
        Compute a 0–1 confidence score based on the richness of the parse.

        Scoring rubric:
        - +0.3  entry price extracted
        - +0.2  stop-loss extracted
        - +0.2  at least one target extracted
        - +0.15 option type extracted
        - +0.15 strike price extracted
        """
        score = 0.0
        if entry_price is not None and entry_price > 0:
            score += 0.30
        if stop_loss is not None and stop_loss > 0:
            score += 0.20
        if targets:
            score += 0.20
        if option_type:
            score += 0.15
        if strike is not None and strike > 0:
            score += 0.15
        return min(score, 1.0)
