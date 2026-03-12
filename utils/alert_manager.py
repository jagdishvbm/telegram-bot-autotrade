"""
Alert manager for Telegram Bot AutoTrade.

Sends alerts via Telegram Bot API with rate-limiting to prevent spam.
Supports plain-text alerts, trade alerts, and error alerts.
"""

import logging
import os
import time
from typing import Any, Dict, Optional

import requests

logger = logging.getLogger(__name__)

_DEFAULT_MIN_INTERVAL = 60  # minimum seconds between repeated identical alerts
_TELEGRAM_API_BASE = "https://api.telegram.org/bot{token}/sendMessage"


class AlertManager:
    """
    Sends formatted alert messages via the Telegram Bot API.

    Rate-limiting prevents the same message from being sent more often
    than once per ``min_interval`` seconds.
    """

    def __init__(
        self,
        bot_token: Optional[str] = None,
        chat_id: Optional[str] = None,
        min_interval: int = _DEFAULT_MIN_INTERVAL,
    ) -> None:
        self._bot_token = bot_token or os.getenv("ALERT_BOT_TOKEN", "")
        self._chat_id = chat_id or os.getenv("ALERT_CHAT_ID", "")
        self._min_interval = min_interval
        self._last_sent: Dict[str, float] = {}  # message_hash -> timestamp

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------
    def _should_send(self, key: str) -> bool:
        """Return True if enough time has passed since the last send."""
        last = self._last_sent.get(key, 0.0)
        return (time.monotonic() - last) >= self._min_interval

    def _record_sent(self, key: str) -> None:
        """Record that a message was just sent."""
        self._last_sent[key] = time.monotonic()

    def _post(self, text: str) -> bool:
        """
        Send *text* to the configured Telegram chat.

        Args:
            text: Markdown-formatted message text.

        Returns:
            ``True`` on success, ``False`` on failure.
        """
        if not self._bot_token or not self._chat_id:
            logger.debug("Alert skipped (no bot token / chat ID configured).")
            return False
        url = _TELEGRAM_API_BASE.format(token=self._bot_token)
        try:
            resp = requests.post(
                url,
                json={
                    "chat_id": self._chat_id,
                    "text": text,
                    "parse_mode": "Markdown",
                    "disable_web_page_preview": True,
                },
                timeout=5,
            )
            resp.raise_for_status()
            return True
        except Exception as exc:
            logger.error("Failed to send alert: %s", exc)
            return False

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------
    def send_alert(self, message: str, level: str = "INFO") -> None:
        """
        Send a plain-text alert.

        Args:
            message: Alert body text.
            level: Severity label (``"INFO"``, ``"WARNING"``, ``"ERROR"``).
        """
        key = f"{level}:{hash(message)}"
        if not self._should_send(key):
            logger.debug("Rate-limited alert suppressed: %s", message[:60])
            return

        emoji = {"INFO": "ℹ️", "WARNING": "⚠️", "ERROR": "🚨"}.get(level.upper(), "📢")
        text = f"{emoji} *[{level}]* {message}"
        if self._post(text):
            self._record_sent(key)
        logger.log(
            logging.getLevelName(level.upper()),
            "Alert sent [%s]: %s",
            level,
            message,
        )

    def send_trade_alert(self, trade: Dict[str, Any]) -> None:
        """
        Send a formatted trade execution alert.

        Args:
            trade: Trade dictionary with keys ``symbol``, ``action``,
                ``price``, ``stop_loss``, ``target``, ``status``.
        """
        symbol = trade.get("symbol", "N/A")
        action = str(trade.get("action", "N/A")).upper()
        price = trade.get("price", "N/A")
        sl = trade.get("stop_loss", "N/A")
        target = trade.get("target", "N/A")
        status = trade.get("status", "N/A")

        key = f"trade:{symbol}:{action}:{price}"
        if not self._should_send(key):
            return

        text = (
            f"📊 *Trade Alert*\n"
            f"Symbol: `{symbol}`\n"
            f"Action: `{action}`\n"
            f"Entry: `{price}`\n"
            f"SL: `{sl}`\n"
            f"Target: `{target}`\n"
            f"Status: `{status}`"
        )
        if self._post(text):
            self._record_sent(key)

    def send_error_alert(self, error: str) -> None:
        """
        Send an error alert with a distinct prefix.

        Args:
            error: Error description string.
        """
        self.send_alert(error, level="ERROR")

    def reset_rate_limits(self) -> None:
        """Clear the rate-limit history (useful in tests)."""
        self._last_sent.clear()
