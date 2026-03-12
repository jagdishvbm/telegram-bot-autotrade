# Architecture

## System Overview

```
┌─────────────────────────────────────────────────────────────────────┐
│                      Telegram Bot AutoTrade                         │
│                                                                     │
│  ┌─────────────────────────────────────────────────────────────┐   │
│  │                      main.py (TradingEngine)                │   │
│  │                                                             │   │
│  │  ┌──────────────┐   ┌─────────────────┐   ┌─────────────┐  │   │
│  │  │ Telethon     │   │EnhancedSignal   │   │ Signal      │  │   │
│  │  │ Client       │──▶│ Parser          │──▶│ Validator   │  │   │
│  │  └──────────────┘   └─────────────────┘   └──────┬──────┘  │   │
│  │                                                   │         │   │
│  │                      ┌────────────────────────────▼──────┐  │   │
│  │                      │         RiskManager               │  │   │
│  │                      │  - daily loss limit               │  │   │
│  │                      │  - max trades                     │  │   │
│  │                      │  - position sizing                │  │   │
│  │                      └───────────────┬───────────────────┘  │   │
│  │                                      │                      │   │
│  │                      ┌───────────────▼───────────────────┐  │   │
│  │                      │       OpenAlgoClient              │  │   │
│  │                      │  HTTP → broker API                │  │   │
│  │                      └───────────────┬───────────────────┘  │   │
│  │                                      │                      │   │
│  │       ┌──────────────┬───────────────▼────────────────┐    │   │
│  │       │              │                                 │    │   │
│  │  ┌────▼─────┐  ┌─────▼──────┐  ┌────────────────────┐ │    │   │
│  │  │StateManager│ │ Analytics │  │  WebSocketServer   │ │    │   │
│  │  │(JSON)    │  │            │  │  (port 8765)        │ │    │   │
│  │  └──────────┘  └────────────┘  └────────────────────┘ │    │   │
│  │                                                         │    │   │
│  └─────────────────────────────────────────────────────────┘   │   │
│                                                                     │
│  ┌───────────────────────────────────────────────────────────┐     │
│  │                  Flask REST API (port 5000)               │     │
│  │  GET /health  GET /status  GET /trades  POST /signal      │     │
│  │  GET /metrics  POST /webhook                              │     │
│  └───────────────────────────────────────────────────────────┘     │
│                                                                     │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────────────┐      │
│  │  Prometheus  │  │   Grafana    │  │    AlertManager      │      │
│  │  (port 8000) │  │ (port 3000)  │  │  (Telegram alerts)  │      │
│  └──────────────┘  └──────────────┘  └──────────────────────┘      │
└─────────────────────────────────────────────────────────────────────┘
```

---

## Data Flow

1. **Telegram message received** — Telethon fires a `NewMessage` event.
2. **Parsing** — `EnhancedSignalParser.parse_signal()` extracts structured fields
   from the raw text using multiple regex patterns.
3. **Validation** — `SignalValidator.validate()` checks required fields, price
   sanity, SL direction, confidence threshold, and symbol lists.
4. **Risk checks** — `RiskManager` enforces daily loss limits, max-trades quota,
   and per-trade validation.
5. **Execution** — `OpenAlgoClient.place_order()` sends the order to the broker.
6. **State update** — `StateManager.update_trade_stats()` persists the result.
7. **Analytics** — `Analytics.record_trade()` updates in-memory metrics.
8. **Broadcast** — `WebSocketServer` pushes the trade event to connected clients.
9. **Alerting** — `AlertManager` sends a Telegram notification.

---

## Module Descriptions

| Module | Responsibility |
|---|---|
| `main.py` | Engine orchestration, Flask routes, entry point |
| `parser/enhanced_signal_parser.py` | Multi-pattern signal parser |
| `utils/config_loader.py` | YAML config + env override |
| `utils/logger_setup.py` | Rotating file + colour console logging |
| `utils/state_manager.py` | Thread-safe JSON-backed state |
| `utils/risk_manager.py` | Trading risk constraints |
| `utils/signal_validator.py` | Signal field and price validation |
| `utils/analytics.py` | Trade metrics and CSV export |
| `utils/error_handlers.py` | Exception classes, retry decorator |
| `utils/ml_validator.py` | RandomForest confidence scoring |
| `utils/hedge_manager.py` | Delta-neutral hedging |
| `utils/news_filter.py` | High-impact event detection |
| `utils/alert_manager.py` | Telegram rate-limited alerts |
| `utils/webhook_receiver.py` | HMAC-verified webhook endpoint |
| `websocket_server.py` | Async WebSocket broadcaster |

---

## Concurrency Model

- The **Telethon** event loop runs on the main thread's asyncio loop.
- The **Flask** dashboard runs in a daemon `threading.Thread`.
- The **WebSocket** server is an async task within the same event loop.
- `StateManager` uses a `threading.Lock` for safe concurrent access.
