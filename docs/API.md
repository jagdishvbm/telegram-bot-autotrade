# REST API Reference

The Flask dashboard is available on port **5000** by default.

---

## Authentication

The dashboard does not require authentication by default.  For production
deployments, place it behind a reverse proxy (nginx / Caddy) with basic auth
or mTLS.

The `/webhook` endpoint supports **HMAC-SHA256** signature verification when
`WEBHOOK_SECRET` is set in the environment.

---

## Endpoints

### `GET /health`

Health check.

**Response `200 OK`**
```json
{
  "status": "ok",
  "timestamp": "2024-01-15T10:30:00.123456"
}
```

---

### `GET /status`

Current bot status and today's trading statistics.

**Response `200 OK`**
```json
{
  "date": "2024-01-15",
  "total_trades": 5,
  "winning_trades": 3,
  "losing_trades": 2,
  "total_pnl": 1250.50,
  "total_loss": 300.00,
  "trades": [
    {"symbol": "NIFTY", "action": "BUY", "pnl": 500.0, "status": "EXECUTED"},
    "..."
  ]
}
```

**Response `503 Service Unavailable`** — Engine not yet initialised.

---

### `GET /trades`

Returns performance analytics summary.

**Response `200 OK`**
```json
{
  "total_trades": 42,
  "win_rate": 0.6190,
  "profit_factor": 1.85,
  "daily_pnl": 750.00,
  "total_pnl": 12500.00,
  "average_pnl": 297.62,
  "max_drawdown": 2100.00
}
```

---

### `POST /signal`

Inject a trading signal manually (for testing or external webhooks).

**Request Body**
```json
{
  "symbol": "NIFTY",
  "action": "BUY",
  "entry_price": 150.0,
  "stop_loss": 100.0,
  "targets": [200.0],
  "confidence": 0.85
}
```

**Response `202 Accepted`**
```json
{"status": "queued"}
```

**Response `400 Bad Request`** — Empty payload.

**Response `503 Service Unavailable`** — Engine not initialised.

---

### `GET /metrics`

Prometheus-compatible plain-text metrics.

**Response `200 OK`** (text/plain)
```
autotrade_win_rate 0.6190
autotrade_profit_factor 1.8500
autotrade_total_trades 42
autotrade_daily_pnl 750.00
```

---

### `POST /webhook`

Receive a trading signal via webhook (e.g. TradingView alerts).

**Headers**
```
Content-Type: application/json
X-Webhook-Signature: sha256=<hmac_hex_digest>   (required when WEBHOOK_SECRET is set)
```

**Request Body**
```json
{
  "symbol": "BANKNIFTY",
  "action": "SELL",
  "entry_price": 200.0,
  "stop_loss": 230.0
}
```

Or nested:
```json
{
  "signal": {
    "symbol": "BANKNIFTY",
    "action": "SELL",
    "entry_price": 200.0
  }
}
```

**Response `202 Accepted`**
```json
{"status": "queued"}
```

**Response `400 Bad Request`** — Missing required fields.

**Response `401 Unauthorized`** — Invalid HMAC signature.

---

## Error Response Format

All error responses follow this shape:

```json
{
  "error": "human-readable error message"
}
```

---

## Rate Limits

No rate limits are applied by the Flask app.  If exposing the API publicly,
configure rate limiting at the reverse-proxy layer.
