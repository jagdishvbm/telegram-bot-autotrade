"""
Main trading engine for Telegram Bot AutoTrade system.

Integrates Telethon Telegram client, signal processing pipeline,
OpenAlgo API for trade execution, and Flask REST API dashboard.
"""

import asyncio
import logging
import os
import signal
import sys
import threading
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import requests
import yaml
from dotenv import load_dotenv
from flask import Flask, jsonify, request

from parser.enhanced_signal_parser import EnhancedSignalParser
from utils.analytics import Analytics
from utils.config_loader import ConfigLoader
from utils.error_handlers import APIError, TradingError, handle_error, retry
from utils.logger_setup import setup_logger
from utils.risk_manager import RiskManager
from utils.signal_validator import SignalValidator
from utils.state_manager import StateManager

load_dotenv()

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------
logger = setup_logger(
    name="autotrade",
    level=os.getenv("LOG_LEVEL", "INFO"),
    log_file=os.getenv("LOG_FILE", "logs/autotrade.log"),
)

# ---------------------------------------------------------------------------
# Flask dashboard
# ---------------------------------------------------------------------------
app = Flask(__name__)
app.secret_key = os.getenv("FLASK_SECRET_KEY", "changeme")

_state_manager: Optional[StateManager] = None
_analytics: Optional[Analytics] = None
_trading_engine: Optional["TradingEngine"] = None


@app.route("/health", methods=["GET"])
def health() -> Any:
    """Health-check endpoint."""
    return jsonify({"status": "ok", "timestamp": datetime.now(timezone.utc).isoformat()})


@app.route("/status", methods=["GET"])
def status() -> Any:
    """Return current bot status and daily statistics."""
    if _state_manager is None:
        return jsonify({"error": "engine not initialised"}), 503
    return jsonify(_state_manager.get_daily_stats())


@app.route("/trades", methods=["GET"])
def trades() -> Any:
    """Return trade history."""
    if _analytics is None:
        return jsonify([])
    return jsonify(_analytics.get_performance_summary())


@app.route("/signal", methods=["POST"])
def inject_signal() -> Any:
    """Manually inject a trading signal (for testing / webhook forwarding)."""
    payload = request.get_json(silent=True) or {}
    if not payload:
        return jsonify({"error": "empty payload"}), 400
    if _trading_engine is None:
        return jsonify({"error": "engine not initialised"}), 503
    asyncio.run_coroutine_threadsafe(
        _trading_engine.process_signal(payload),
        _trading_engine.loop,
    )
    return jsonify({"status": "queued"}), 202


@app.route("/metrics", methods=["GET"])
def metrics() -> Any:
    """Return Prometheus-style text metrics."""
    if _analytics is None:
        return "# no data\n", 200
    summary = _analytics.get_performance_summary()
    lines = [
        f'autotrade_win_rate {summary.get("win_rate", 0):.4f}',
        f'autotrade_profit_factor {summary.get("profit_factor", 0):.4f}',
        f'autotrade_total_trades {summary.get("total_trades", 0)}',
        f'autotrade_daily_pnl {summary.get("daily_pnl", 0):.2f}',
    ]
    return "\n".join(lines) + "\n", 200, {"Content-Type": "text/plain"}


# ---------------------------------------------------------------------------
# OpenAlgo API client
# ---------------------------------------------------------------------------
class OpenAlgoClient:
    """HTTP client for the OpenAlgo trading API."""

    def __init__(self, base_url: str, api_key: str, timeout: int = 10) -> None:
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.timeout = timeout
        self._session = requests.Session()
        self._session.headers.update(
            {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
        )

    @retry(max_attempts=3, delay=1.0)
    def place_order(self, order: Dict[str, Any]) -> Dict[str, Any]:
        """Place a new order via OpenAlgo API."""
        url = f"{self.base_url}/api/v1/placeorder"
        response = self._session.post(url, json=order, timeout=self.timeout)
        response.raise_for_status()
        return response.json()

    @retry(max_attempts=3, delay=1.0)
    def get_positions(self) -> List[Dict[str, Any]]:
        """Fetch open positions."""
        url = f"{self.base_url}/api/v1/positions"
        response = self._session.get(url, timeout=self.timeout)
        response.raise_for_status()
        return response.json().get("data", [])

    def close(self) -> None:
        """Close the underlying HTTP session."""
        self._session.close()


# ---------------------------------------------------------------------------
# Trading engine
# ---------------------------------------------------------------------------
class TradingEngine:
    """
    Core trading engine that:
    - Listens to Telegram channels via Telethon
    - Parses signals with EnhancedSignalParser
    - Validates signals with SignalValidator
    - Checks risk constraints with RiskManager
    - Executes trades via OpenAlgoClient
    - Persists state with StateManager
    - Records analytics with Analytics
    """

    def __init__(self, config: ConfigLoader) -> None:
        self.config = config
        self.loop: asyncio.AbstractEventLoop = asyncio.new_event_loop()
        self.parser = EnhancedSignalParser()
        self.validator = SignalValidator(config)
        self.risk_manager = RiskManager(config)
        self.state = StateManager(
            persist_path=config.get("state_file", "data/state.json")
        )
        self.analytics = Analytics()
        self._running = False

        openalgo_cfg = config.get("openalgo", {})
        self.openalgo = OpenAlgoClient(
            base_url=os.getenv("OPENALGO_BASE_URL", openalgo_cfg.get("base_url", "")),
            api_key=os.getenv("OPENALGO_API_KEY", ""),
            timeout=openalgo_cfg.get("timeout", 10),
        )

        # Expose globals for Flask routes
        global _state_manager, _analytics, _trading_engine
        _state_manager = self.state
        _analytics = self.analytics
        _trading_engine = self

    # ------------------------------------------------------------------
    # Telegram listener (Telethon)
    # ------------------------------------------------------------------
    async def _start_telegram_listener(self) -> None:
        """Start Telethon client and listen to configured channels."""
        try:
            from telethon import TelegramClient, events  # type: ignore

            api_id = int(os.getenv("TELEGRAM_API_ID", "0"))
            api_hash = os.getenv("TELEGRAM_API_HASH", "")
            phone = os.getenv("TELEGRAM_PHONE", "")
            session = self.config.get("telegram", {}).get(
                "session_name", "autotrade_session"
            )

            if not api_id or not api_hash:
                logger.warning("Telegram credentials not set – skipping Telethon.")
                return

            raw_ids = os.getenv("TELEGRAM_CHANNEL_IDS", "")
            channel_ids: List[int] = [
                int(c.strip()) for c in raw_ids.split(",") if c.strip()
            ]

            client = TelegramClient(session, api_id, api_hash)
            await client.start(phone=phone)
            logger.info("Telegram client connected.")

            @client.on(events.NewMessage(chats=channel_ids or None))
            async def handler(event: Any) -> None:
                text: str = event.raw_text or ""
                if text:
                    await self.handle_telegram_message(text)

            await client.run_until_disconnected()
        except Exception as exc:
            handle_error(exc, "telegram_listener")

    # ------------------------------------------------------------------
    # Message & signal processing
    # ------------------------------------------------------------------
    async def handle_telegram_message(self, text: str) -> None:
        """Parse and process a raw Telegram message."""
        signal_data = self.parser.parse_signal(text)
        if signal_data:
            await self.process_signal(signal_data)

    async def process_signal(self, signal_data: Dict[str, Any]) -> None:
        """Validate, risk-check, and execute a parsed trading signal."""
        valid, reason = self.validator.validate(signal_data)
        if not valid:
            logger.info("Signal rejected by validator: %s", reason)
            return

        daily_stats = self.state.get_daily_stats()
        trades_today: int = daily_stats.get("total_trades", 0)
        if not self.risk_manager.check_max_trades(trades_today):
            logger.warning("Max daily trades reached – signal skipped.")
            return

        current_loss: float = daily_stats.get("total_loss", 0.0)
        if not self.risk_manager.check_daily_loss_limit(current_loss):
            logger.warning("Daily loss limit reached – signal skipped.")
            return

        trade_valid, trade_reason = self.risk_manager.validate_trade(signal_data)
        if not trade_valid:
            logger.info("Trade rejected by risk manager: %s", trade_reason)
            return

        await self._execute_trade(signal_data)

    async def _execute_trade(self, signal_data: Dict[str, Any]) -> None:
        """Build an order and send it to OpenAlgo."""
        order = {
            "symbol": signal_data.get("symbol", ""),
            "action": signal_data.get("action", "BUY"),
            "quantity": self.config.get("trading", {}).get("default_quantity", 1),
            "price": signal_data.get("entry_price", 0),
            "stop_loss": signal_data.get("stop_loss"),
            "target": signal_data.get("targets", [None])[0],
            "order_type": "LIMIT" if signal_data.get("entry_price") else "MARKET",
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
        try:
            result = self.openalgo.place_order(order)
            trade_record = {**order, "result": result, "status": "EXECUTED"}
            self.state.update_trade_stats(trade_record)
            self.analytics.record_trade(trade_record)
            logger.info("Trade executed: %s", trade_record)
        except Exception as exc:
            handle_error(exc, "execute_trade")

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------
    def start(self) -> None:
        """Start the engine: Flask in a daemon thread + Telethon event loop."""
        self._running = True
        flask_cfg = self.config.get("flask", {})
        flask_thread = threading.Thread(
            target=lambda: app.run(
                host=flask_cfg.get("host", "0.0.0.0"),
                port=int(flask_cfg.get("port", 5000)),
                debug=False,
                use_reloader=False,
            ),
            daemon=True,
        )
        flask_thread.start()
        logger.info("Flask dashboard started on port %s", flask_cfg.get("port", 5000))

        asyncio.set_event_loop(self.loop)
        try:
            self.loop.run_until_complete(self._start_telegram_listener())
        except KeyboardInterrupt:
            self.shutdown()

    def shutdown(self) -> None:
        """Gracefully shut down the engine."""
        logger.info("Shutting down trading engine…")
        self._running = False
        self.openalgo.close()
        pending = asyncio.all_tasks(self.loop)
        for task in pending:
            task.cancel()
        if pending:
            self.loop.run_until_complete(asyncio.gather(*pending, return_exceptions=True))
        self.loop.close()
        logger.info("Engine stopped.")


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------
def _handle_signal(signum: int, frame: Any) -> None:  # noqa: ANN001
    """OS signal handler for graceful shutdown."""
    if _trading_engine is not None:
        _trading_engine.shutdown()
    sys.exit(0)


def main() -> None:
    """Initialise and start the trading engine."""
    config = ConfigLoader("config.yml")
    engine = TradingEngine(config)

    signal.signal(signal.SIGINT, _handle_signal)
    signal.signal(signal.SIGTERM, _handle_signal)

    logger.info("Starting Telegram Bot AutoTrade…")
    engine.start()


if __name__ == "__main__":
    main()
