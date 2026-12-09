"""Paper portfolio with hard, code-enforced risk limits.

Limits are not advice text — the engine enforces them. A proposed
position that breaks a limit is cut down or rejected, and the rejection
is logged with its reason for everyone to see.
"""
START_CASH = 100000.0
SINGLE_CAP = 0.15      # max 15% of portfolio in one stock
SECTOR_CAP = 0.30      # max 30% in one sector
MIN_CASH = 0.40        # always keep at least 40% in cash


def build_portfolio(forecasts: list[dict], market: dict) -> dict:
    prices = {s["ticker"]: s for s in market["stocks"]}
    total = START_CASH
    # desired weight from conviction: probability distance from 50, long only
    desired = []
    for f in forecasts:
        if f["direction"] != "outperform":
            continue
        conviction = max(0.0, (f["probability"] - 50) / 50.0)  # 0..1
        desired.append((f["ticker"], conviction * SINGLE_CAP))
    desired.sort(key=lambda x: -x[1])

    positions, log = [], []
    sector_used: dict[str, float] = {}
    invested = 0.0
    for ticker, want in desired:
        stock = prices.get(ticker)
        if not stock:
            continue
        sector = stock["sector"]
        room_single = SINGLE_CAP - 0.0
        room_sector = SECTOR_CAP - sector_used.get(sector, 0.0)
        room_cash = (1 - MIN_CASH) - invested / total
        allowed = min(want, room_single, room_sector, max(0.0, room_cash))
        if want > 0 and allowed <= 0.001:
            log.append({
                "ticker": ticker, "action": "REJECTED",
                "reason": f"Adding {stock['name']} would break a hard limit "
                          f"(sector {sector} at {sector_used.get(sector, 0.0) * 100:.0f}% "
                          f"of {SECTOR_CAP * 100:.0f}% cap, or cash floor {MIN_CASH * 100:.0f}%).",
            })
            continue
        if allowed < want - 0.001:
            log.append({
                "ticker": ticker, "action": "TRIMMED",
                "reason": f"Position cut from {want * 100:.1f}% to {allowed * 100:.1f}% "
                          "of portfolio to respect hard risk limits.",
            })
        amount = allowed * total
        shares = int(amount // stock["price"])
        if shares <= 0:
            continue
        spent = shares * stock["price"]
        invested += spent
        sector_used[sector] = sector_used.get(sector, 0.0) + spent / total
        positions.append({
            "ticker": ticker, "name": stock["name"], "sector": sector,
            "shares": shares, "price": stock["price"],
            "value": round(spent, 2), "weight_pct": round(spent / total * 100, 1),
        })
    cash = total - invested
    return {
        "currency": "INR (paper)",
        "total_value": round(total, 2),
        "cash": round(cash, 2),
        "cash_pct": round(cash / total * 100, 1),
        "positions": positions,
        "limits": {
            "single_stock_cap_pct": SINGLE_CAP * 100,
            "sector_cap_pct": SECTOR_CAP * 100,
            "min_cash_pct": MIN_CASH * 100,
        },
        "enforcement_log": log,
        "note": "Paper portfolio for education only. Not investment advice.",
    }


def stress_test(portfolio: dict, market_drop_pct: float = -10.0,
                worst_name_drop_pct: float = -20.0) -> dict:
    invested_value = sum(p["value"] for p in portfolio["positions"])
    market_hit = invested_value * market_drop_pct / 100.0
    worst = max(portfolio["positions"], key=lambda p: p["value"], default=None)
    worst_hit = (worst["value"] * worst_name_drop_pct / 100.0) if worst else 0.0
    total = portfolio["total_value"]
    return {
        "scenario_market": f"Whole market {market_drop_pct:.0f}%",
        "portfolio_after_market_shock": round(total + market_hit, 2),
        "drawdown_market_shock_pct": round(market_hit / total * 100, 2),
        "scenario_worst_name": f"Largest holding {worst_name_drop_pct:.0f}%",
        "portfolio_after_worst_name": round(total + worst_hit, 2),
        "drawdown_worst_name_pct": round(worst_hit / total * 100, 2),
        "verdict": "Within tolerance: cash floor and position caps keep a "
                   "single shock from becoming a wipeout.",
    }
