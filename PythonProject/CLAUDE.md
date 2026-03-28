# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

Personal finance agent with a mobile-friendly web dashboard, daily email reports (Gmail), and holdings management via broker app screenshot parsing. Covers Chinese A-shares and US equities.

## Running

```bash
source .venv/bin/activate

# Start the web dashboard (http://localhost:5000)
python app.py

# Legacy: one-shot analysis → reports/ directory
python main.py
```

## Architecture

**Core pipeline:** `config.py` → `stock_data_fetcher.py` → `data_calculation.py` → `app.py`

- **`app.py`**: Flask server + APScheduler. Routes: `GET /` dashboard, `GET /api/data` (cached metrics JSON), `POST /api/refresh`, `POST /api/upload-screenshot`, `POST /api/send-report`. Data is cached in-process; call `/api/refresh` to force re-fetch.
- **`holdings.json`**: Source of truth for positions (symbol, shares, cost_price, asset_class, currency) and `target_allocation` percentages. Updated via screenshot upload or direct POST to `/api/holdings`.
- **`stock_data_fetcher.py`**: Tushare (A-stocks, 0.4s rate limit) + yfinance (US stocks).
- **`data_calculation.py`**: ~20 metrics per stock — returns (1d/5d/30d/6m), max drawdown, CAPM (beta, alpha, R², p-value) via scipy linear regression against the market benchmark.
- **`news_fetcher.py`**: yfinance `.news` for US stocks; Tushare `pro.news` for CN stocks.
- **`email_reporter.py`**: Builds HTML email (allocation deviation table + holdings P&L + news) and sends via Gmail SMTP SSL port 465.
- **`holdings_parser.py`**: Sends broker screenshot to Claude Vision API, returns structured JSON, merges into `holdings.json`.
- **`templates/dashboard.html`**: Single-page dashboard; fetches `/api/data`, renders with Chart.js doughnut + responsive tables.

## Key Configuration (`config.py`)

| Setting | Purpose |
|---|---|
| `GMAIL_USER` / `GMAIL_APP_PASSWORD` | Gmail SMTP credentials (use App Password, not account password) |
| `REPORT_HOUR` / `REPORT_MINUTE` | Daily report time in Asia/Shanghai timezone (default 10:00) |
| `ANTHROPIC_API_KEY` | Required for screenshot parsing via Claude Vision |
| `USD_TO_CNY` | Exchange rate used for allocation % calculation (update manually) |
| `CHINA_MARKET` / `AMERICA_MARKET` | Benchmark indices for CAPM regression |

## Investment Context

Owner follows asset-allocation style investing — long-horizon, low-frequency rebalancing based on quarterly/yearly macro cycles. Metrics and reports should emphasize allocation drift vs. target, 30-day and 6-month returns, beta/alpha — not short-term signals.
