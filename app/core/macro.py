"""Numerical macro shock model — the rate-hike drill, computed.

A rate shock reaches a stock through two channels, and the model keeps
them separate because a research desk should:

1. The tape channel (days): the whole market re-prices. The index move
   is estimated from an index equity-duration, and each stock's share of
   that move is its measured beta against the NIFTY 50, computed from
   six months of real daily closes.
2. The fundamental channel (weeks): a higher discount rate compresses
   valuations by an amount that depends on the sector's equity
   duration. Banks get a partial offset: floating-rate loan books
   reprice faster than deposits, so near-term net interest margins
   widen when rates rise.

The desk's forecast is relative — "beat the NIFTY 50" — so what moves
the probability is the stock's fundamental impact minus the index's.
Every assumption is a named constant below and is disclosed in the
README; every market input (price, beta) is measured from live data.
"""
import time

import yfinance as yf

# --- disclosed desk assumptions -------------------------------------
INDEX_DURATION = 13.0          # NIFTY 50 equity duration, years
SECTOR_DURATION = {            # equity duration by sector, years
    "IT Services": 18.0,       # long-dated growth cash flows
    "Telecom": 14.0,
    "Energy & Retail": 12.0,
    "Banking": 7.0,            # earnings are rate-linked, not distant
}
BANK_NIM_OFFSET_PER_100BPS = 1.6   # % earnings tailwind per +100bps
PROB_POINTS_PER_REL_PCT = 1.5      # forecast shift per 1% relative hit

_beta_cache: dict[str, tuple[float, float]] = {}
_BETA_TTL = 900


def measure_beta(ticker: str) -> float | None:
    """Beta of the stock against the NIFTY 50 from ~6 months of daily
    closes. Cached for 15 minutes; None when data is unavailable."""
    now = time.time()
    if ticker in _beta_cache and now - _beta_cache[ticker][1] < _BETA_TTL:
        return _beta_cache[ticker][0]
    try:
        s = yf.Ticker(ticker).history(period="6mo")["Close"].dropna()
        i = yf.Ticker("^NSEI").history(period="6mo")["Close"].dropna()
        df = (s.pct_change().dropna()).align(i.pct_change().dropna(),
                                             join="inner")
        sr, ir = df[0], df[1]
        if len(sr) < 40 or ir.var() == 0:
            return None
        beta = float(sr.cov(ir) / ir.var())
        beta = round(max(0.2, min(2.5, beta)), 2)
        _beta_cache[ticker] = (beta, now)
        return beta
    except Exception:
        return None


def rate_shock(stock: dict, hike_bps: int = 50) -> dict:
    """Full numerical breakdown of a repo-rate hike for one stock."""
    dr = hike_bps / 10000.0
    sector = stock["sector"]
    duration = SECTOR_DURATION.get(sector, 12.0)

    index_impact = -INDEX_DURATION * dr * 100            # %
    fundamental = -duration * dr * 100                   # %
    nim_offset = 0.0
    if sector == "Banking":
        nim_offset = BANK_NIM_OFFSET_PER_100BPS * (hike_bps / 100.0)
        fundamental += nim_offset
    relative = fundamental - index_impact                # % vs index

    beta = measure_beta(stock["ticker"])
    tape = round(beta * index_impact, 2) if beta is not None else None

    return {
        "hike_bps": hike_bps,
        "sector": sector,
        "equity_duration_years": duration,
        "beta_vs_nifty": beta,
        "index_impact_pct": round(index_impact, 2),
        "tape_impact_pct": tape,
        "fundamental_impact_pct": round(fundamental, 2),
        "nim_offset_pct": round(nim_offset, 2) if nim_offset else 0.0,
        "relative_impact_pct": round(relative, 2),
        "prob_shift_points": round(relative * PROB_POINTS_PER_REL_PCT, 1),
    }


def stressed_probability(probability: int, shock: dict) -> int:
    return int(round(max(5, min(95, probability + shock["prob_shift_points"]))))


def portfolio_rate_impact(positions: list[dict], total_value: float,
                          hike_bps: int = 50) -> dict:
    """Weighted fundamental impact of the hike on the paper portfolio.
    Cash is unaffected; that is the point of the cash floor."""
    dr = hike_bps / 10000.0
    hit_value = 0.0
    for p in positions:
        duration = SECTOR_DURATION.get(p["sector"], 12.0)
        impact = -duration * dr * 100
        if p["sector"] == "Banking":
            impact += BANK_NIM_OFFSET_PER_100BPS * (hike_bps / 100.0)
        hit_value += p["value"] * impact / 100.0
    after = total_value + hit_value
    return {
        "hike_bps": hike_bps,
        "portfolio_after": round(after, 2),
        "drawdown_pct": round((after / total_value - 1) * 100, 2) if total_value else 0.0,
    }
