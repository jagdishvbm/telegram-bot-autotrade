# Complete Setup Checklist

Use this checklist before going live with Telegram Bot AutoTrade.

---

## ✅ Pre-requisites

- [ ] Python 3.11+ installed
- [ ] pip 23+ installed
- [ ] Git installed
- [ ] Virtual environment created and activated

---

## ✅ Telegram Setup

- [ ] Visited https://my.telegram.org/apps
- [ ] Created a Telegram application
- [ ] Copied `TELEGRAM_API_ID`
- [ ] Copied `TELEGRAM_API_HASH`
- [ ] Confirmed `TELEGRAM_PHONE` (E.164 format, e.g. `+1234567890`)
- [ ] Discovered target channel IDs
- [ ] Added channel IDs to `TELEGRAM_CHANNEL_IDS` (comma-separated)

---

## ✅ OpenAlgo Setup

- [ ] OpenAlgo server installed and running
- [ ] API key obtained from OpenAlgo dashboard
- [ ] `OPENALGO_API_KEY` set in `.env`
- [ ] `OPENALGO_BASE_URL` set in `.env`
- [ ] Tested a manual order via OpenAlgo dashboard

---

## ✅ Environment Configuration

- [ ] `.env` file created from `.env.example`
- [ ] `FLASK_SECRET_KEY` set to a long random string
- [ ] `WEBHOOK_SECRET` set (if using webhooks)
- [ ] `LOG_LEVEL` set (`INFO` for production)
- [ ] Risk parameters reviewed:
  - [ ] `MAX_DAILY_LOSS`
  - [ ] `MAX_POSITION_SIZE`
  - [ ] `MAX_DAILY_TRADES`

---

## ✅ Configuration Review (`config.yml`)

- [ ] `trading.default_quantity` appropriate for account size
- [ ] `trading.risk_per_trade` set (e.g. `1.0` for 1 %)
- [ ] `signal_parser.confidence_threshold` tuned (default `0.5`)
- [ ] `flask.port` confirmed free (default `5000`)

---

## ✅ Testing

- [ ] `pip install -r requirements.txt` ran without errors
- [ ] `pytest tests/ -v` passes all tests
- [ ] Manual test: `curl http://localhost:5000/health` returns `{"status":"ok"}`

---

## ✅ Security

- [ ] `.env` listed in `.gitignore` (never committed)
- [ ] Session files (`*.session`) listed in `.gitignore`
- [ ] Production secrets stored in a secrets manager (not plain text)
- [ ] Flask not running in debug mode (`flask.debug: false`)
- [ ] Webhook endpoint protected by HMAC signature

---

## ✅ Monitoring

- [ ] Prometheus running and scraping `/metrics`
- [ ] Grafana configured with Prometheus data source
- [ ] Alert rules created for daily loss and error spikes
- [ ] `AlertManager` configured with `ALERT_BOT_TOKEN` and `ALERT_CHAT_ID`

---

## ✅ Go Live

- [ ] Bot started: `python main.py`
- [ ] Tail logs: `tail -f logs/autotrade.log`
- [ ] Confirmed Telegram client authenticated (session file created)
- [ ] Sent a test signal message to a monitored channel
- [ ] Confirmed signal appeared in `/status` endpoint
- [ ] Set up systemd / supervisor for auto-restart on crash
