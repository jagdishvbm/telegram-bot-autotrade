# Changelog

All notable changes to Telegram Bot AutoTrade are documented here.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.0.0/).

---

## [Unreleased]

### Planned
- Support for websocket-based broker APIs
- Strategy back-testing module
- Grafana dashboard templates

---

## [1.0.0] — 2024-01-15

### Added
- Initial release of Telegram Bot AutoTrade
- Multi-pattern signal parser (`EnhancedSignalParser`) supporting 4 formats
- Confidence scoring for parsed signals (0–1 scale)
- `SignalValidator` with configurable rules
- `RiskManager` with daily loss limits, max-trades quota, and position sizing
- `StateManager` with JSON persistence and thread-safe operations
- `Analytics` module with win rate, profit factor, and CSV export
- `OpenAlgoClient` with retry logic for order placement
- Flask REST API dashboard (health, status, trades, signal injection, metrics)
- WebSocket server for real-time trade broadcasting
- `MLValidator` using scikit-learn `RandomForestClassifier`
- `HedgeManager` for delta-neutral hedging
- `NewsFilter` with TTL caching via NewsAPI
- `AlertManager` with Telegram Bot API and rate limiting
- `WebhookReceiver` with HMAC-SHA256 signature verification
- `ConfigLoader` with YAML and environment variable override support
- Rotating file logger with colour console output
- Custom exceptions: `TradingError`, `SignalParseError`, `APIError`
- `retry` decorator and `safe_execute` context manager
- Comprehensive pytest test suite (4 test modules, 40+ assertions)
- GitHub Actions CI pipeline (tests, CodeQL, Docker build, release)
- Multi-stage Dockerfile and docker-compose with Prometheus + Grafana
- Full documentation (Setup, Signals, API, Architecture, Deployment)

---

## [0.1.0] — 2024-01-01

### Added
- Project scaffold and requirements

---

[Unreleased]: https://github.com/your-org/telegram-bot-autotrade/compare/v1.0.0...HEAD
[1.0.0]: https://github.com/your-org/telegram-bot-autotrade/releases/tag/v1.0.0
[0.1.0]: https://github.com/your-org/telegram-bot-autotrade/releases/tag/v0.1.0
