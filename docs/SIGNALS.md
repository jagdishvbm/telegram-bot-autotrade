# Signal Formats

Telegram Bot AutoTrade understands multiple common signal formats used by
Indian and global trading channels.

---

## Supported Formats

### Format 1 — Options with comma-separated fields

```
BUY NIFTY 18000 CE @ 150, SL: 100, Target: 200
SELL BANKNIFTY 42000 PE @ 80, SL: 100, Target: 60
```

Components:
```
<ACTION> <SYMBOL> <STRIKE> <OPTION_TYPE> @ <ENTRY>, SL: <STOP_LOSS>, Target: <TARGET>
```

---

### Format 2 — Options with space-separated SL and TGT

```
SELL BANKNIFTY 42000 PE @ 200 SL 150 TGT 250
BUY NIFTY 17500 CE @ 120 SL 90 TGT 160
```

---

### Format 3 — Equity with directional keyword

```
Buy RELIANCE above 2500 SL 2450 Target 2600
Sell INFY below 1800 SL 1850 Target 1750
```

---

### Format 4 — Symbol-first option signal

```
NIFTY 18000 CE BUY @ 150 SL 100 TARGET 200
BANKNIFTY 42000 PE SELL @ 200 SL 230 TARGET 170
```

---

## Field Descriptions

| Field | Type | Required | Description |
|---|---|---|---|
| `symbol` | string | ✅ | Trading symbol (e.g. `NIFTY`, `RELIANCE`) |
| `action` | string | ✅ | `BUY` or `SELL` |
| `strike` | float | options only | Option strike price |
| `option_type` | string | options only | `CE` (Call) or `PE` (Put) |
| `entry_price` | float | ✅ | Target entry price |
| `stop_loss` | float | recommended | Stop-loss price |
| `targets` | list[float] | recommended | One or more profit targets |
| `confidence` | float 0–1 | auto | Computed by the parser |
| `raw_text` | string | auto | Original message text |

---

## Confidence Scoring

The parser assigns a confidence score (0–1) based on which fields were extracted:

| Extracted Field | Score Added |
|---|---|
| `entry_price` | +0.30 |
| `stop_loss` | +0.20 |
| at least one `target` | +0.20 |
| `option_type` | +0.15 |
| `strike` | +0.15 |
| **Maximum** | **1.00** |

Signals with a confidence score below `signal_parser.confidence_threshold`
(default **0.5** in `config.yml`) are rejected by the `SignalValidator`.

A signal with only entry price has confidence **0.30** — below the default
threshold.  Adding a stop-loss raises it to **0.50** (exactly at threshold).
Adding a target raises it to **0.70**, which comfortably passes.

---

## Multiple Targets

Multiple targets in the same message are all captured:

```
BUY NIFTY 18000 CE @ 150 SL 100 Target 1: 180 Target 2: 200 Target 3: 220
```

The `targets` field in the result will be `[180.0, 200.0, 220.0]`.

---

## Action Aliases

The parser recognises these aliases and normalises them:

| Input | Normalised |
|---|---|
| `buy`, `Buy`, `BUY`, `long`, `bought` | `BUY` |
| `sell`, `Sell`, `SELL`, `short`, `sold` | `SELL` |

---

## Unsupported / Invalid Signals

Messages that do not match any pattern return an **empty dict `{}`**.
An empty string or `None` raises a `SignalParseError`.

Use the `confidence_threshold` setting to tune the sensitivity of the parser
to noisy or incomplete signals.
