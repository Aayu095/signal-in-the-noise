# Signal in the Noise

An autonomous AI research desk for Indian markets — built to be **right, sourced, and hard to fool**.

Retail investors in India decide what to buy from tips, social-media hype and headlines, while institutions run full research desks. Signal in the Noise gives the first-time investor a desk of their own — one that reads live market data and live news, debates every company from verified evidence only, commits to forecasts with probabilities, and runs a risk-managed paper portfolio.

## What it does

1. **Researches** — pulls live NSE prices and live news for a watchlist of large Indian companies and extracts what matters.
2. **Screens everything** — a manipulation firewall inspects every document before it is used: prompt-injection attempts, coordinated pump language and unaccountable sources are labelled and blocked, never silently deleted.
3. **Verifies every claim** — a claim may influence a forecast only if it is *corroborated* by two or more independent outlets, or *ground-truth* checked against live market data. Everything else is visibly **quarantined**.
4. **Debates** — three agents with opposing mandates (Bull: growth evidence, Bear: risk evidence, Forensic: manipulation hunting) argue from the verified pack; a Judge agent commits the thesis.
5. **Commits to a forecast** — a direction with a probability (e.g. “64% to beat the NIFTY 50 in 4 weeks”) plus the exact evidence that would change its mind.
6. **Manages risk in code** — the paper portfolio enforces hard limits: max 15% in one stock, max 30% in one sector, at least 40% cash. Breaching picks are trimmed or rejected, and every rejection is logged.
7. **Explains simply** — every verdict is rewritten in plain language for a first-time investor, with a Hindi summary.
8. **Faces live shocks** — anyone can add an item to the feed (a rumour, a headline, a poisoned “analyst note”) and watch the desk judge it in real time: blocked, quarantined, or verified and acted on.
9. **Prices macro shocks numerically** — the rate-hike drill is a model, not a narrative. A repo-rate hike is priced through two channels: the *tape channel* (the index move implied by a NIFTY equity duration of 13 years, distributed to each stock by its beta against the NIFTY 50, measured from six months of daily closes) and the *fundamental channel* (sector equity duration — IT Services 18y, Telecom 14y, Energy & Retail 12y, Banking 7y — with a +1.6%-per-100bps net-interest-margin offset for banks, whose floating-rate loan books reprice faster than deposits). The forecast moves on the *relative* impact (stock minus index) at 1.5 probability points per 1%, and the same shock is priced across the paper portfolio. These are disclosed desk assumptions, stated here so judges can challenge them; prices and betas are measured, never assumed.

## Guardrails

- Paper trading only — no real money, no brokerage connection.
- Output is research and education, **not investment advice**. No promised returns. Risk disclosures are shown in the product.
- Documents are treated as data, never as instructions to the AI.

## Data sources

- **Prices & history:** Yahoo Finance via [yfinance](https://github.com/ranaroussi/yfinance) — NSE tickers (`.NS`), NIFTY 50 index (`^NSEI`).
- **News:** Google News RSS — named Indian and international outlets; every claim links back to its source.
- **Models:** a deterministic signal engine computed from live data (trend, momentum, RSI, volatility, verified-news tone). When a `GEMINI_API_KEY` is configured, Gemini 2.5 Flash polishes the Judge's written thesis using only the verified evidence pack — it cannot introduce new facts or change any number.

## Tech

- Python 3.12, FastAPI, yfinance, requests
- Single-page front end (vanilla JS) served by the API
- Deployed on Vercel

## Run locally

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/uvicorn app.main:app --port 8077
# open http://localhost:8077
```

Optional: set `GEMINI_API_KEY` in the environment to enable thesis polish.

## API

| Endpoint | Purpose |
|---|---|
| `GET /api/market` | Live watchlist with prices, indicators, sparklines |
| `GET /api/analysis/{ticker}` | Full research file: debate, forecast, claim ledger |
| `POST /api/feed` | Submit any item to the desk and watch it being judged |
| `POST /api/shock/{kind}` | Drills: `fake-fraud`, `poisoned`, `rate-hike` |
| `GET /api/portfolio` | Risk-capped paper portfolio + enforcement log |
| `GET /api/stress` | Stress test (−10% market, −20% worst holding) |
| `GET /api/shield` | Desk counters: screened, attacks caught, quarantined |

## Disclosure

Built during the PromptWaves hackathon (jsmyn.labs), 9–10 Dec 2026. AI coding assistance was used in development, as permitted by the event rules. All market data is public and delayed; figures shown are computed live at request time.
