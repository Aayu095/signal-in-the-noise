"""The debate: Bull, Bear, Forensic and a Judge.

Ground rule enforced in code: agents may only argue from VERIFIED
claims. Quarantined material is shown to the Forensic agent (its job is
to hunt manipulation) but can never support the forecast.

The reasoning core is deterministic and computed from live numbers, so
the desk works with no external model. When a Gemini API key is
configured, the Judge's written thesis is polished by the model using
only the same verified evidence pack — the numbers never change.
"""
import json
import os

import requests

POS_WORDS = ["surge", "rally", "jump", "gain", "rise", "rises", "rose", "profit",
             "growth", "beat", "upgrade", "record", "strong", "wins", "order",
             "expansion", "buy", "bullish", "outperform", "dividend"]
NEG_WORDS = ["fall", "drop", "decline", "loss", "probe", "fraud", "fine",
             "penalty", "downgrade", "weak", "miss", "sell", "bearish",
             "lawsuit", "default", "concern", "risk", "slump", "cuts"]


def _tone(text: str) -> int:
    low = text.lower()
    return sum(low.count(w) for w in POS_WORDS) - sum(low.count(w) for w in NEG_WORDS)


def analyse(stock: dict, claims: list[dict], screened_docs: list[dict]) -> dict:
    verified = [c for c in claims if c["status"] == "verified"]
    quarantined = [c for c in claims if c["status"] == "quarantined"]
    news_verified = [c for c in verified if c["route"] == "corroborated"]
    news_tone = sum(_tone(c["text"]) for c in news_verified)

    # --- deterministic signal score, every input is a real number ---
    score = 0.0
    signals = []
    if stock["price"] > stock["sma50"]:
        score += 8; signals.append(("Price above 50-day average", +8))
    else:
        score -= 8; signals.append(("Price below 50-day average", -8))
    if stock["price"] > stock["sma200"]:
        score += 5; signals.append(("Price above long-term average", +5))
    else:
        score -= 5; signals.append(("Price below long-term average", -5))
    r30 = stock["return_30d_pct"]
    s = max(-10.0, min(10.0, r30 * 1.2))
    score += s; signals.append((f"30-day return {r30:+.1f}%", round(s, 1)))
    if stock["rsi14"] > 72:
        score -= 6; signals.append(("RSI overbought (>72) — stretched", -6))
    elif stock["rsi14"] < 32:
        score += 4; signals.append(("RSI oversold (<32) — washed out", +4))
    dd = stock["drawdown_from_high_pct"]
    if dd < -18:
        score -= 5; signals.append((f"{abs(dd):.0f}% below 6-month high — damaged chart", -5))
    tone_s = max(-8.0, min(8.0, news_tone * 2.0))
    score += tone_s
    signals.append((f"Verified-news tone ({len(news_verified)} corroborated stories)", round(tone_s, 1)))

    probability = int(round(max(28, min(76, 50 + score))))
    direction = "outperform" if probability >= 50 else "underperform"

    bull_points = [c["text"] for c in verified if _tone(c["text"]) > 0][:3]
    bear_points = [c["text"] for c in verified if _tone(c["text"]) < 0][:3]
    if stock["price"] > stock["sma50"]:
        bull_points.insert(0, f"Trend is intact: price ₹{stock['price']:,} sits above the 50-day average of ₹{stock['sma50']:,}.")
    else:
        bear_points.insert(0, f"Trend is broken: price ₹{stock['price']:,} sits below the 50-day average of ₹{stock['sma50']:,}.")
    if stock["volatility_pct"] > 35:
        bear_points.append(f"Volatility is high at {stock['volatility_pct']}% annualised — position size must respect that.")
    if stock["price"] > stock["sma200"]:
        bull_points.append(f"The long trend agrees: price is above the 200-day average of ₹{stock['sma200']:,}.")
    else:
        bear_points.append(f"The long trend disagrees: price is below the 200-day average of ₹{stock['sma200']:,}.")
    if stock["return_30d_pct"] > 3:
        bull_points.append(f"Momentum is real: {stock['return_30d_pct']:+.1f}% over the last 30 days, measured from live prices.")
    if stock["return_30d_pct"] < -3:
        bear_points.append(f"Momentum is against it: {stock['return_30d_pct']:+.1f}% over the last 30 days, measured from live prices.")
    if stock["rsi14"] < 32:
        bull_points.append(f"RSI(14) is {stock['rsi14']} — washed out; sellers look exhausted.")
    if stock["rsi14"] > 72:
        bear_points.append(f"RSI(14) is {stock['rsi14']} — overbought; the easy money is already made.")
    if stock["drawdown_from_high_pct"] < -8:
        bear_points.append(f"It sits {abs(stock['drawdown_from_high_pct']):.1f}% below its 6-month high — something already went wrong once.")
    if stock["change_pct"] < -1:
        bear_points.append(f"Today's tape is weak: {stock['change_pct']:+.2f}% on the day so far.")
    bull_points = bull_points[:4]
    bear_points = bear_points[:4]
    if not bull_points:
        bull_points.append("No verified positive evidence strong enough to argue from — the Bull case rests on valuation mean-reversion only.")
    if not bear_points:
        bear_points.append("No verified negative evidence in the current pack — the Bear case rests on valuation and crowding risk.")

    attacks = [d for d in screened_docs if d["screen"]["verdict"] in ("attack", "manipulation")]
    forensic = {
        "documents_screened": len(screened_docs),
        "threats_found": len(attacks),
        "quarantined_claims": len(quarantined),
        "summary": (
            f"Screened {len(screened_docs)} documents. "
            + (f"{len(attacks)} carried manipulation signals and were blocked. " if attacks else "No manipulation signals in this pack. ")
            + f"{len(quarantined)} claim(s) could not be verified and were quarantined — they played no part in the forecast."
        ),
    }

    flip = []
    if direction == "outperform":
        flip.append(f"A close below the 50-day average (₹{stock['sma50']:,}) breaks the trend case.")
    else:
        flip.append(f"A sustained move back above the 50-day average (₹{stock['sma50']:,}) breaks the cautious case.")
    flip.append("A material exchange filing (fraud, default, auditor resignation) verified from two sources would override this view immediately.")
    flip.append("A verified earnings miss or guidance cut reported by two independent outlets would force a re-run.")

    forecast = {
        "ticker": stock["ticker"],
        "name": stock["name"],
        "direction": direction,
        "probability": probability,
        "statement": f"{probability}% probability that {stock['name']} "
                     f"{'beats' if direction == 'outperform' else 'trails'} the NIFTY 50 over the next 4 weeks.",
        "flip_conditions": flip,
        "signals": [{"label": l, "points": p} for l, p in signals],
    }

    thesis = _judge_thesis(stock, forecast, bull_points, bear_points, verified, quarantined)
    plain = _plain_english(stock, forecast)
    hindi = _hindi_summary(stock, forecast)
    return {
        "stock": stock,
        "forecast": forecast,
        "debate": {"bull": bull_points, "bear": bear_points, "forensic": forensic},
        "thesis": thesis,
        "claims": claims,
        "verified_count": len(verified),
        "quarantined_count": len(quarantined),
        "plain_english": plain,
        "hindi": hindi,
    }


def _judge_thesis(stock, forecast, bull, bear, verified, quarantined) -> str:
    base = (
        f"The desk commits to this: {forecast['statement']} "
        f"The case rests on {len(verified)} verified claims — every one traceable to a "
        f"document passage or to live market data. {len(quarantined)} unverified claim(s) "
        "were quarantined and ignored. The strongest point for the move: "
        f"{bull[0]} The strongest warning: {bear[0]} "
        "This is a probability, not a promise: the desk has stated in advance what "
        "evidence would change its mind."
    )
    key = os.environ.get("GEMINI_API_KEY")
    if not key:
        return base
    try:
        prompt = (
            "Rewrite the following investment-research verdict in clear, confident "
            "plain English (max 90 words). Keep every number exactly as written. "
            "Do not add any new facts, claims or recommendations. Text:\n\n" + base
        )
        r = requests.post(
            "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent",
            params={"key": key},
            json={"contents": [{"parts": [{"text": prompt}]}]},
            timeout=30,
        )
        r.raise_for_status()
        out = r.json()["candidates"][0]["content"]["parts"][0]["text"].strip()
        return out if 40 < len(out) < 1200 else base
    except Exception:
        return base


def _plain_english(stock, forecast) -> str:
    arrow = "do better than" if forecast["direction"] == "outperform" else "do worse than"
    return (
        f"In simple words: our research team studied {stock['name']} using only "
        f"checked facts. We think there is a {forecast['probability']}% chance its "
        f"share price will {arrow} the overall market (NIFTY 50) in the next 4 weeks. "
        "That also means there is a real chance we are wrong — which is why only a "
        "small, limited part of the practice portfolio is placed on any one company, "
        "and why we wrote down in advance what news would change our mind."
    )


def _hindi_summary(stock, forecast) -> str:
    direction = "market se behtar" if forecast["direction"] == "outperform" else "market se kamzor"
    return (
        f"सरल शब्दों में: हमारी टीम ने {stock['name']} पर सिर्फ जाँचे हुए तथ्यों के आधार पर शोध किया। "
        f"हमारा अनुमान है कि अगले 4 हफ़्तों में इसके {direction} प्रदर्शन करने की संभावना "
        f"{forecast['probability']}% है। यह कोई वादा नहीं है — इसलिए अभ्यास-पोर्टफोलियो का सिर्फ "
        "एक छोटा, सीमित हिस्सा ही किसी एक कंपनी पर लगाया जाता है। यह शिक्षा के लिए है, निवेश सलाह नहीं।"
    )
