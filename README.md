> 📈 **free trading signals — daily picks** — [subscribe here](https://194-242-56-10.sslip.io/m/gh)

[README.md](https://github.com/user-attachments/files/30181633/README.md)
# Nifty Options Algorithmic Trading & Backtesting Engine

A Python-based algorithmic trading system for Nifty index options that combines multiple technical indicators with a strict risk-management and filtering layer to reduce false signals.

> **Note:** Source code is inside the `/upload` folder.

## Overview

This project implements two independent signal-generation strategies for intraday Nifty options trading:

1. **Stoch RSI + Supertrend** — momentum + trend confirmation with ATR-based stop-loss/target
2. **EMA/VWAP Breakout** — support/resistance breakout confirmed by volume, candle strength, RSI, VWAP, and EMA20/50 crossover

Both strategies pass through a **4-gate filter system** before a trade is logged:
- Session filter (trades only during defined market hours)
- Volume filter (minimum volume vs moving average)
- EMA200 trend filter (trade only in direction of higher timeframe trend)
- ATR-based dynamic stop-loss and target calculation

## Features

- **Historical data fetching** from Dhan API (5-min candles, up to 5 years)
- **Backtesting engine** with win rate, P&L, and trade-by-trade reporting
- **Paper trading mode** — live signal detection with automatic CSV logging
- **Risk management module** — position sizing based on capital and risk %, R:R-based target calculation
- **Trade journal** — CSV-based logging for both live and paper trades

## Tech Stack

- **Language:** Python
- **Libraries:** pandas, numpy, httpx
- **Broker API:** Dhan (v2)
- **Data handling:** CSV-based trade logs and journals

## Project Structure

```
upload/
├── main.py                  # Entry point — runs backtest + paper trade
├── live_trader.py           # Live trading execution logic
└── modules/
    ├── data_feed.py          # Historical data fetching (Dhan API)
    ├── dhan_data.py           # Alternate data fetch utility
    ├── backtest.py            # Stoch RSI + Supertrend backtest engine
    ├── strategy.py             # EMA/VWAP breakout signal generation
    ├── risk_manager.py         # Position sizing & risk calculations
    ├── paper_trader.py         # Live paper trading simulation
    └── journal.py               # Trade journal logging
```

## How It Works

1. Historical/live candle data is fetched via the Dhan API
2. Indicators (Stoch RSI, Supertrend, RSI, VWAP, EMA) are calculated
3. Entry signals are generated when strategy conditions align
4. Each signal passes through the 4-gate filter before being accepted
5. Stop-loss and targets are calculated dynamically using ATR
6. Trades are logged to CSV for performance tracking (backtest) or paper trading (live monitoring)

## Sample Backtest Output

```
BACKTEST — Stoch RSI + Supertrend + Filters
=============================================
Total Trades   : XX
Win Rate       : XX.X%
Total PnL      : Rs.XX,XXX.XX
```

## Setup

```bash
pip install pandas numpy httpx python-dotenv
```

Create a `.env` file with your Dhan API credentials:
```
DHAN_CLIENT_ID=your_client_id
DHAN_ACCESS_TOKEN=your_access_token
```

Run:
```bash
python main.py
```

## Disclaimer

This project is for educational and research purposes. It does not constitute financial advice. Trading in options carries significant risk.

## Author

**Chandiraprakash N.**
Assistant Professor, Computer Science & Engineering | Algorithmic Trading Developer

---

### 📡 Follow

free trading signals — daily picks → https://194-242-56-10.sslip.io/m/gh
