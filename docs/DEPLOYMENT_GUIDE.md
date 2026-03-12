# Deployment Guide

This guide covers deploying Telegram Bot AutoTrade to production environments.

---

## 1. Docker Deployment (Recommended)

### Prerequisites
- Docker ≥ 24
- Docker Compose v2

### Build and Run

```bash
# Clone the repository
git clone https://github.com/your-org/telegram-bot-autotrade.git
cd telegram-bot-autotrade

# Create your environment file
cp .env.example .env
# Edit .env with real credentials

# Build and start all services
docker compose up --build -d

# Tail logs
docker compose logs -f app
```

### Services Started by docker-compose

| Service | Port | Description |
|---|---|---|
| `app` | 5000, 8765 | Trading bot + Flask + WebSocket |
| `prometheus` | 9090 | Metrics collection |
| `grafana` | 3000 | Metrics visualisation |
| `redis` | 6379 | Optional caching layer |

### Stopping

```bash
docker compose down
```

### Persistent Data

State and logs are stored in Docker volumes:
- `./data` → `/app/data`
- `./logs` → `/app/logs`

---

## 2. AWS EC2 Deployment

### Step 1: Launch an EC2 Instance

- AMI: Ubuntu 22.04 LTS
- Instance type: t3.small (minimum)
- Security group: open ports 22 (SSH), 5000 (Flask), 8765 (WebSocket)

### Step 2: Install Dependencies

```bash
sudo apt update && sudo apt upgrade -y
sudo apt install -y python3.11 python3.11-venv python3-pip git
```

### Step 3: Deploy the Application

```bash
git clone https://github.com/your-org/telegram-bot-autotrade.git
cd telegram-bot-autotrade
python3.11 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# Edit .env
```

### Step 4: Create a systemd Service

```ini
# /etc/systemd/system/autotrade.service
[Unit]
Description=Telegram Bot AutoTrade
After=network.target

[Service]
Type=simple
User=ubuntu
WorkingDirectory=/home/ubuntu/telegram-bot-autotrade
EnvironmentFile=/home/ubuntu/telegram-bot-autotrade/.env
ExecStart=/home/ubuntu/telegram-bot-autotrade/.venv/bin/python main.py
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
```

```bash
sudo systemctl daemon-reload
sudo systemctl enable autotrade
sudo systemctl start autotrade
sudo systemctl status autotrade
```

---

## 3. GCP Cloud Run (Serverless)

> **Note**: Telethon maintains a persistent connection and is not suitable for
> stateless Cloud Run. Use a long-running GCE or GKE instance instead.

### Deploy to GCE

```bash
gcloud compute instances create autotrade-vm \
  --machine-type=e2-small \
  --image-family=ubuntu-2204-lts \
  --image-project=ubuntu-os-cloud \
  --zone=us-central1-a \
  --tags=http-server
```

Follow the EC2 instructions above after SSH-ing in.

---

## 4. Environment Variables in Production

Never store secrets in plain text.  Use:

- **AWS Secrets Manager** — reference via `aws secretsmanager get-secret-value`
- **GCP Secret Manager** — `gcloud secrets versions access latest --secret=MY_SECRET`
- **Docker Secrets** — for Swarm deployments
- **Kubernetes Secrets** — for K8s deployments

---

## 5. Monitoring Setup

### Prometheus

Prometheus scrapes the `/metrics` endpoint every 15 seconds (configured in
`prometheus.yml`).

Access Prometheus at `http://your-server:9090`.

### Grafana

1. Access Grafana at `http://your-server:3000` (default credentials: admin/admin).
2. Add Prometheus as a data source: `http://prometheus:9090`.
3. Import a pre-built Python application dashboard or create custom panels for:
   - `autotrade_win_rate`
   - `autotrade_profit_factor`
   - `autotrade_total_trades`
   - `autotrade_daily_pnl`

---

## 6. SSL / TLS

Use [Caddy](https://caddyserver.com/) for automatic HTTPS:

```
# Caddyfile
autotrade.yourdomain.com {
    reverse_proxy localhost:5000
}
```

---

## 7. Log Rotation

Logs rotate automatically via Python's `RotatingFileHandler`.  You can also
configure `logrotate` for additional control:

```
/home/ubuntu/telegram-bot-autotrade/logs/*.log {
    daily
    rotate 7
    compress
    missingok
    notifempty
}
```
