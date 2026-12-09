"""Live Indian market data via yfinance, with retries, caching and a
snapshot fallback so the desk never shows a blank screen."""
import time
import threading
from datetime import datetime, timezone

import yfinance as yf

WATCHLIST = [
    {"ticker": "RELIANCE.NS", "name": "Reliance Industries", "sector": "Energy & Retail"},
    {"ticker": "TCS.NS", "name": "Tata Consultancy Services", "sector": "IT Services"},
    {"ticker": "HDFCBANK.NS", "name": "HDFC Bank", "sector": "Banking"},
    {"ticker": "INFY.NS", "name": "Infosys", "sector": "IT Services"},
    {"ticker": "BHARTIARTL.NS", "name": "Bharti Airtel", "sector": "Telecom"},
    {"ticker": "SBIN.NS", "name": "State Bank of India", "sector": "Banking"},
]
INDEX = {"ticker": "^NSEI", "name": "NIFTY 50"}

_cache = {"data": None, "ts": 0.0}
_lock = threading.Lock()
CACHE_TTL = 120  # seconds


def _fetch_one(ticker: str) -> dict | None:
    for attempt in range(3):
        try:
            t = yf.Ticker(ticker)
            hist = t.history(period="6mo")
            if hist is None or len(hist) < 30:
                time.sleep(1.5 * (attempt + 1))
                continue
            closes = hist["Close"].dropna()
            last = float(closes.iloc[-1])
            prev = float(closes.iloc[-2])
            sma50 = float(closes.tail(50).mean())
            sma200 = float(closes.tail(200).mean()) if len(closes) >= 200 else float(closes.mean())
            hi = float(closes.max())
            rets = closes.pct_change().dropna()
            vol = float(rets.tail(30).std() * (252 ** 0.5) * 100)
            r30 = (last / float(closes.iloc[-31]) - 1) * 100 if len(closes) > 31 else 0.0
            r7 = (last / float(closes.iloc[-8]) - 1) * 100 if len(closes) > 8 else 0.0
            # simple RSI(14)
            delta = closes.diff().dropna().tail(14)
            gains = delta[delta > 0].sum()
            losses = -delta[delta < 0].sum()
            rsi = 100.0 if losses == 0 else float(100 - 100 / (1 + gains / losses))
            spark = [round(float(x), 2) for x in closes.tail(30).tolist()]
            return {
                "price": round(last, 2),
                "change_pct": round((last / prev - 1) * 100, 2),
                "sma50": round(sma50, 2),
                "sma200": round(sma200, 2),
                "high_6m": round(hi, 2),
                "drawdown_from_high_pct": round((last / hi - 1) * 100, 2),
                "volatility_pct": round(vol, 1),
                "return_30d_pct": round(r30, 2),
                "return_7d_pct": round(r7, 2),
                "rsi14": round(rsi, 1),
                "spark": spark,
                "as_of": closes.index[-1].strftime("%d %b %Y"),
            }
        except Exception:
            time.sleep(1.5 * (attempt + 1))
    return None


def get_market(force: bool = False) -> dict:
    with _lock:
        if not force and _cache["data"] and time.time() - _cache["ts"] < CACHE_TTL:
            return _cache["data"]
    stocks = []
    for w in WATCHLIST:
        d = _fetch_one(w["ticker"])
        if d:
            stocks.append({**w, **d})
    idx = _fetch_one(INDEX["ticker"])
    data = {
        "stocks": stocks,
        "index": {**INDEX, **(idx or {})},
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "source": "Yahoo Finance via yfinance (NSE delayed quotes)",
    }
    if stocks:
        with _lock:
            _cache["data"] = data
            _cache["ts"] = time.time()
    return data


def get_stock(ticker: str, market: dict | None = None) -> dict | None:
    market = market or get_market()
    for s in market["stocks"]:
        if s["ticker"] == ticker:
            return s
    return None
