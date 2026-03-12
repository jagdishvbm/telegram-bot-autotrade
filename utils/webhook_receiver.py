"""
Webhook receiver for Telegram Bot AutoTrade.

Provides a Flask Blueprint with an HMAC-verified ``/webhook`` endpoint
that parses incoming signal payloads and queues them for processing.
"""

import hashlib
import hmac
import json
import logging
import os
import queue
from typing import Any, Dict, Optional, Tuple

from flask import Blueprint, Response, jsonify, request

from utils.error_handlers import SignalParseError

logger = logging.getLogger(__name__)

# Module-level signal queue shared between the webhook and the engine
signal_queue: "queue.Queue[Dict[str, Any]]" = queue.Queue()

webhook_blueprint = Blueprint("webhook", __name__)


def _verify_signature(payload_body: bytes, signature: str, secret: str) -> bool:
    """
    Verify an HMAC-SHA256 request signature.

    Args:
        payload_body: Raw request body bytes.
        signature: Signature from the ``X-Webhook-Signature`` header
            (expected format: ``sha256=<hex_digest>``).
        secret: HMAC secret key.

    Returns:
        ``True`` if the signature matches, ``False`` otherwise.
    """
    if not signature.startswith("sha256="):
        logger.warning("Webhook signature missing 'sha256=' prefix.")
        return False
    expected = "sha256=" + hmac.new(
        secret.encode(), payload_body, hashlib.sha256
    ).hexdigest()
    match = hmac.compare_digest(expected, signature)
    if not match:
        logger.warning("Webhook HMAC signature mismatch — possible tampering.")
    return match


def _parse_payload(data: Dict[str, Any]) -> Dict[str, Any]:
    """
    Extract a normalised signal dictionary from a webhook payload.

    Supports two payload shapes:
    - Direct signal fields at the top level.
    - Nested under a ``"signal"`` key.

    Args:
        data: Decoded JSON payload.

    Returns:
        Normalised signal dictionary.

    Raises:
        SignalParseError: If the payload cannot be parsed into a signal.
    """
    if not data:
        raise SignalParseError("Empty webhook payload.")

    signal = data.get("signal") or data
    required = ("symbol", "action")
    for field in required:
        if not signal.get(field):
            raise SignalParseError(f"Webhook payload missing required field: {field!r}")
    return signal


@webhook_blueprint.route("/webhook", methods=["POST"])
def receive_webhook() -> Tuple[Response, int]:
    """
    Receive a trading signal via HTTP POST.

    The endpoint optionally verifies an HMAC-SHA256 signature when
    ``WEBHOOK_SECRET`` is set in the environment.  Verified (or
    unauthenticated) signals are placed on the :data:`signal_queue`.

    Returns:
        JSON response with status ``queued`` (202) on success, or an
        error message (400 / 401 / 500) on failure.
    """
    secret = os.getenv("WEBHOOK_SECRET", "")

    if secret:
        sig_header = request.headers.get("X-Webhook-Signature", "")
        if not _verify_signature(request.data, sig_header, secret):
            logger.warning("Webhook received with invalid signature.")
            return jsonify({"error": "invalid signature"}), 401

    try:
        payload = request.get_json(force=True, silent=True) or {}
        signal = _parse_payload(payload)
        signal_queue.put(signal)
        logger.info("Webhook signal queued: %s %s", signal.get("action"), signal.get("symbol"))
        return jsonify({"status": "queued"}), 202
    except SignalParseError as exc:
        logger.warning("Webhook parse error: %s", exc)
        return jsonify({"error": str(exc)}), 400
    except Exception as exc:  # pragma: no cover
        logger.error("Unexpected webhook error: %s", exc)
        return jsonify({"error": "internal error"}), 500


class WebhookReceiver:
    """
    Convenience wrapper that registers the webhook Blueprint on a Flask app.
    """

    def __init__(self, app: Any = None) -> None:
        self._app = app
        if app is not None:
            self.init_app(app)

    def init_app(self, app: Any) -> None:
        """Register the webhook blueprint on *app*."""
        app.register_blueprint(webhook_blueprint)
        logger.info("WebhookReceiver registered at /webhook")

    @property
    def queue(self) -> "queue.Queue[Dict[str, Any]]":
        """Return the shared signal queue."""
        return signal_queue
