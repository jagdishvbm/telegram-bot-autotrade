"""
WebSocket server for broadcasting trade signals to connected clients.

Provides real-time updates to web dashboards and external consumers.
"""

import asyncio
import json
import logging
from datetime import datetime, timezone
from typing import Any, Dict, Optional, Set

try:
    import websockets
    from websockets.server import WebSocketServerProtocol
except ImportError:  # pragma: no cover
    websockets = None  # type: ignore

logger = logging.getLogger(__name__)


class WebSocketServer:
    """
    Async WebSocket server that maintains connected clients and
    broadcasts trade-signal messages to all of them.
    """

    def __init__(self, host: str = "0.0.0.0", port: int = 8765) -> None:
        self.host = host
        self.port = port
        self._clients: Set[Any] = set()
        self._message_queue: asyncio.Queue[str] = asyncio.Queue()
        self._running = False
        self._server: Optional[Any] = None

    # ------------------------------------------------------------------
    # Connection management
    # ------------------------------------------------------------------
    async def _register(self, websocket: Any) -> None:
        """Register a new client connection."""
        self._clients.add(websocket)
        client_addr = websocket.remote_address if hasattr(websocket, "remote_address") else "unknown"
        logger.info("WebSocket client connected: %s (total=%d)", client_addr, len(self._clients))
        await self._send_to(websocket, {"type": "connected", "timestamp": datetime.now(timezone.utc).isoformat()})

    async def _unregister(self, websocket: Any) -> None:
        """Remove a disconnected client."""
        self._clients.discard(websocket)
        logger.info("WebSocket client disconnected (total=%d)", len(self._clients))

    # ------------------------------------------------------------------
    # Message sending
    # ------------------------------------------------------------------
    async def _send_to(self, websocket: Any, payload: Dict[str, Any]) -> None:
        """Send a JSON payload to a single client, ignoring errors."""
        try:
            await websocket.send(json.dumps(payload))
        except Exception as exc:
            logger.debug("Error sending to client: %s", exc)

    async def broadcast(self, payload: Dict[str, Any]) -> None:
        """Broadcast a payload to all connected clients."""
        if not self._clients:
            return
        message = json.dumps(payload)
        dead: Set[Any] = set()
        for ws in list(self._clients):
            try:
                await ws.send(message)
            except Exception:
                dead.add(ws)
        for ws in dead:
            await self._unregister(ws)

    async def enqueue(self, payload: Dict[str, Any]) -> None:
        """Put a message on the internal queue to be broadcast."""
        await self._message_queue.put(json.dumps(payload))

    # ------------------------------------------------------------------
    # Handler & broadcaster coroutines
    # ------------------------------------------------------------------
    async def _handler(self, websocket: Any) -> None:
        """Handle a single WebSocket connection lifecycle."""
        await self._register(websocket)
        try:
            async for raw_message in websocket:
                await self._handle_incoming(websocket, raw_message)
        except Exception as exc:
            logger.debug("WebSocket handler error: %s", exc)
        finally:
            await self._unregister(websocket)

    async def _handle_incoming(self, websocket: Any, raw: str) -> None:
        """Process a message received from a client."""
        try:
            data = json.loads(raw)
            msg_type = data.get("type", "unknown")
            logger.debug("Received from client: type=%s", msg_type)
            if msg_type == "ping":
                await self._send_to(websocket, {"type": "pong", "timestamp": datetime.now(timezone.utc).isoformat()})
        except json.JSONDecodeError:
            await self._send_to(websocket, {"type": "error", "message": "invalid JSON"})

    async def _queue_broadcaster(self) -> None:
        """Drain the internal message queue and broadcast each message."""
        while self._running:
            try:
                message = await asyncio.wait_for(self._message_queue.get(), timeout=1.0)
                if self._clients:
                    dead: Set[Any] = set()
                    for ws in list(self._clients):
                        try:
                            await ws.send(message)
                        except Exception:
                            dead.add(ws)
                    for ws in dead:
                        await self._unregister(ws)
            except asyncio.TimeoutError:
                continue

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------
    async def start(self) -> None:
        """Start the WebSocket server and the queue-broadcaster coroutine."""
        if websockets is None:
            logger.error("websockets library not installed.")
            return
        self._running = True
        broadcaster_task = asyncio.create_task(self._queue_broadcaster())
        self._server = await websockets.serve(self._handler, self.host, self.port)
        logger.info("WebSocket server listening on ws://%s:%d", self.host, self.port)
        try:
            await self._server.wait_closed()
        finally:
            broadcaster_task.cancel()

    def stop(self) -> None:
        """Signal the server to stop."""
        self._running = False
        if self._server is not None:
            self._server.close()
            logger.info("WebSocket server stopped.")

    # ------------------------------------------------------------------
    # Helper: publish a trade signal
    # ------------------------------------------------------------------
    def publish_signal(self, signal: Dict[str, Any]) -> None:
        """Thread-safe helper to enqueue a trade-signal broadcast."""
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            loop = None
        if loop and loop.is_running():
            asyncio.ensure_future(
                self.enqueue({"type": "signal", "data": signal, "timestamp": datetime.now(timezone.utc).isoformat()})
            )

    def publish_trade(self, trade: Dict[str, Any]) -> None:
        """Thread-safe helper to enqueue a trade-execution broadcast."""
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            loop = None
        if loop and loop.is_running():
            asyncio.ensure_future(
                self.enqueue({"type": "trade", "data": trade, "timestamp": datetime.now(timezone.utc).isoformat()})
            )
