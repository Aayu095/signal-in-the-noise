"""Claim extraction and verification.

The rule of the desk: a claim may influence a forecast or the portfolio
only when it is VERIFIED. Verification has exactly two routes:

1. Corroboration — the same story is carried by at least two independent,
   named outlets.
2. Ground truth — the claim is a number that matches live market data.

Everything else is quarantined: visible, labelled, and kept out of the
evidence pack the agents are allowed to use.
"""
import re

from . import firewall

STOP = set("the a an of to in for on and or is are was were has have with at by from as it its this that after over under amid".split())


def _tokens(text: str) -> set[str]:
    return {t for t in re.findall(r"[a-z0-9]+", text.lower()) if t not in STOP and len(t) > 2}


def _similar(a: str, b: str) -> float:
    ta, tb = _tokens(a), _tokens(b)
    if not ta or not tb:
        return 0.0
    return len(ta & tb) / max(1, min(len(ta), len(tb)))


def data_claims(stock: dict) -> list[dict]:
    """Claims computed directly from live market data — ground truth."""
    name = stock["name"]
    claims = []
    claims.append({
        "text": f"{name} last traded at ₹{stock['price']:,} ({stock['change_pct']:+.2f}% on the day).",
        "passage": f"price={stock['price']}, day change={stock['change_pct']}%",
        "source": "NSE market data (Yahoo Finance)",
        "link": "",
        "status": "verified",
        "route": "ground-truth",
    })
    claims.append({
        "text": f"{name} is {abs(stock['drawdown_from_high_pct']):.1f}% below its 6-month high of ₹{stock['high_6m']:,}.",
        "passage": f"6m high={stock['high_6m']}, drawdown={stock['drawdown_from_high_pct']}%",
        "source": "NSE market data (Yahoo Finance)",
        "link": "",
        "status": "verified",
        "route": "ground-truth",
    })
    trend = "above" if stock["price"] > stock["sma50"] else "below"
    claims.append({
        "text": f"{name} trades {trend} its 50-day average (₹{stock['sma50']:,}); RSI(14) is {stock['rsi14']}.",
        "passage": f"sma50={stock['sma50']}, rsi14={stock['rsi14']}",
        "source": "NSE market data (Yahoo Finance)",
        "link": "",
        "status": "verified",
        "route": "ground-truth",
    })
    claims.append({
        "text": f"{name} returned {stock['return_30d_pct']:+.1f}% over 30 days; annualised volatility is {stock['volatility_pct']}%.",
        "passage": f"return_30d={stock['return_30d_pct']}%, volatility={stock['volatility_pct']}%",
        "source": "NSE market data (Yahoo Finance)",
        "link": "",
        "status": "verified",
        "route": "ground-truth",
    })
    return claims


_GENERIC = {
    "share", "shares", "stock", "stocks", "price", "prices", "lakh",
    "crore", "percent", "market", "today", "live", "news", "rises",
    "rise", "rising", "falls", "fall", "fell", "amid", "india",
    "indian", "company", "limited", "update", "report", "reports",
    "says", "said", "high", "low", "quarter", "earnings", "target",
    "targets", "rally", "jump", "jumps", "surge", "ahead", "week",
}


def _distinctive(tokens_by_doc: list[set[str]]) -> set[str]:
    """Tokens rare across the pack — names, firms, numbers. Two stories
    sharing two rare tokens are almost always the same story. Generic
    market vocabulary never counts: two different stories both say
    'lakh shares', and that must not corroborate either of them."""
    from collections import Counter
    freq = Counter()
    for toks in tokens_by_doc:
        freq.update(toks)
    return {t for t, n in freq.items() if n <= 2} - _GENERIC


def _common(tokens_by_doc: list[set[str]]) -> set[str]:
    """Tokens in more than half the pack (the company name, 'shares',
    'stock') say nothing about whether two stories are the same."""
    from collections import Counter
    freq = Counter()
    for toks in tokens_by_doc:
        freq.update(toks)
    return {t for t, n in freq.items() if n > len(tokens_by_doc) / 2}


def _same_story(a: dict, b: dict, rare: set[str], common: set[str] | None = None) -> bool:
    common = common or set()
    ta = _tokens(a["title"]) - common
    tb = _tokens(b["title"]) - common
    if not ta or not tb:
        return False
    overlap = len(ta & tb) / max(1, min(len(ta), len(tb)))
    if overlap >= 0.40:
        return True
    return len((ta & tb) & rare) >= 2 and overlap >= 0.18


def verify_news_claims(docs: list[dict]) -> tuple[list[dict], list[dict]]:
    """Screen + verify news documents. Documents telling the same story
    are clustered into one claim; a cluster carried by two or more
    independent outlets is verified. Returns (claims, screened_docs)."""
    screened = []
    for d in docs:
        verdict = firewall.screen_document(d)
        screened.append({**d, "screen": verdict})

    toks = [_tokens(d["title"]) for d in screened]
    rare = _distinctive(toks)
    common = _common(toks)

    # union-find clustering over non-blocked docs
    parent = list(range(len(screened)))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(x, y):
        parent[find(x)] = find(y)

    for i in range(len(screened)):
        if screened[i]["screen"]["verdict"] in ("attack", "manipulation"):
            continue
        for j in range(i + 1, len(screened)):
            if screened[j]["screen"]["verdict"] in ("attack", "manipulation"):
                continue
            if screened[i]["source"] != screened[j]["source"] and _same_story(screened[i], screened[j], rare, common):
                union(i, j)

    clusters: dict[int, list[int]] = {}
    for i in range(len(screened)):
        clusters.setdefault(find(i), []).append(i)

    claims = []
    for members in clusters.values():
        docs_m = [screened[i] for i in members]
        head = docs_m[0]
        blocked = head["screen"]["verdict"] in ("attack", "manipulation")
        sources = sorted({d["source"] for d in docs_m})
        if blocked:
            status, route = "quarantined", "blocked-by-firewall"
        elif len(sources) >= 2:
            status, route = "verified", "corroborated"
        else:
            status, route = "quarantined", "single-source"
        claims.append({
            "text": head["title"],
            "passage": head["text"][:280],
            "source": head["source"] if len(sources) == 1 else f"{len(sources)} outlets: " + ", ".join(sources[:3]),
            "link": head["link"],
            "status": status,
            "route": route,
            "screen": head["screen"]["verdict"],
        })
    return claims, screened
