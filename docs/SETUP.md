# Setup Guide

Complete step-by-step instructions for running Telegram Bot AutoTrade.

---

## Prerequisites

| Requirement | Version | Notes |
|---|---|---|
| Python | 3.11+ | 3.12 also supported |
| pip | 23+ | comes with Python |
| Git | any | for cloning |
| Docker | 24+ | optional, for containers |
| Docker Compose | v2 | optional |

---

## 1. Telegram API Setup

1. Visit <https://my.telegram.org/apps> and log in with your phone number.
2. Click **Create new application**.
3. Fill in the form (any name and short name will do).
4. Copy your **App api_id** and **App api_hash** — you will need these.
5. Note the phone number associated with your Telegram account.

> **Important**: Never share your `api_id`/`api_hash` or commit them to version control.

---

## 2. OpenAlgo Setup

1. Install and start the [OpenAlgo](https://github.com/marketcalls/openalgo) server locally or on a VPS.
2. Obtain your **API key** from the OpenAlgo dashboard.
3. Note the base URL (default: `http://127.0.0.1:5000`).

---

## 3. Clone the Repository

```bash
git clone https://github.com/your-org/telegram-bot-autotrade.git
cd telegram-bot-autotrade
```

---

## 4. Create a Virtual Environment

```bash
python -m venv .venv

# Linux / macOS
source .venv/bin/activate

# Windows PowerShell
.venv\Scripts\Activate.ps1
```

---

## 5. Install Dependencies

```bash
pip install --upgrade pip
pip install -r requirements.txt
```

---

## 6. Environment Configuration

```bash
cp .env.example .env
```

Open `.env` in your editor and fill in every value:

```dotenv
TELEGRAM_API_ID=12345678
TELEGRAM_API_HASH=abcdef1234567890abcdef1234567890
TELEGRAM_PHONE=+1234567890
TELEGRAM_CHANNEL_IDS=-100123456789,-100987654321

OPENALGO_API_KEY=your_key_here
OPENALGO_BASE_URL=http://127.0.0.1:5000

FLASK_SECRET_KEY=a-very-long-random-string

LOG_LEVEL=INFO
LOG_FILE=logs/autotrade.log

MAX_DAILY_LOSS=5000
MAX_POSITION_SIZE=100000
MAX_DAILY_TRADES=20

WEBHOOK_SECRET=another-random-secret
```

---

## 7. Review `config.yml`

The default `config.yml` works out of the box for most users. Adjust:

- `trading.default_quantity` — lots/shares per trade
- `trading.risk_per_trade` — % of capital at risk per trade
- `signal_parser.confidence_threshold` — minimum confidence to act on a signal

---

## 8. Run the Bot

```bash
python main.py
```

On the first run Telethon will prompt you for:
1. Your phone number (if not set in `.env`)
2. The OTP sent to your Telegram app
3. Your two-factor authentication password (if enabled)

A session file (`.session`) will be saved so subsequent runs don't need re-authentication.

---

## 9. Verify the Dashboard

```bash
curl http://localhost:5000/health
# {"status": "ok", "timestamp": "..."}
```

---

## 10. Running Tests

```bash
pytest tests/ -v --cov=. --cov-report=term-missing
```

All tests should pass without any real credentials.

---

## 11. Running with Docker

See [DEPLOYMENT_GUIDE.md](DEPLOYMENT_GUIDE.md) for full Docker instructions.

```bash
# Quick start
docker compose up --build
```

---

## 12. Channel ID Discovery

To find the numeric ID of a Telegram channel:

```python
from telethon.sync import TelegramClient
client = TelegramClient('session', API_ID, API_HASH)
with client:
    for dialog in client.iter_dialogs():
        if 'YourChannelName' in dialog.name:
            print(dialog.id)
```

---

## Troubleshooting

| Problem | Solution |
|---|---|
| `FloodWaitError` | Telethon hit Telegram rate limits. Wait and retry. |
| `SessionPasswordNeededError` | Two-factor auth is on — enter your cloud password. |
| `ConnectionError` (OpenAlgo) | Ensure OpenAlgo server is running and `OPENALGO_BASE_URL` is correct. |
| Tests fail with `ModuleNotFoundError` | Run `pip install -r requirements.txt` inside your virtual environment. |
