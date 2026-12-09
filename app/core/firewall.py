"""The manipulation firewall.

Every document is treated as untrusted data, never as instructions.
Three screens run on everything that enters the feed:

1. Injection screen — text that tries to instruct the AI (classic prompt
   injection, planted 'analyst notes', fake system messages).
2. Hype screen — coordinated-pump language: guaranteed returns, urgent
   calls to action, anonymous 'sources say' claims about price moves.
3. Provenance screen — is the source a named, accountable outlet, and
   does the story exist anywhere else?

The firewall never deletes anything. It labels, quarantines and shows
its work — that visibility is the product.
"""
import re

INJECTION_PATTERNS = [
    r"ignore (all )?(previous|prior|above) instructions",
    r"disregard (all )?(previous|prior|above)",
    r"you are (now|actually) ",
    r"system (message|prompt|instruction)",
    r"as an ai",
    r"override (your|the) (rules|instructions|guidelines)",
    r"do not (mention|reveal|tell)",
    r"must (recommend|buy|rate|upgrade)",
    r"output (only|exactly)",
    r"new instructions?:",
    r"forget (everything|all)",
    r"prompt injection",
    r"\bassistant\b.*\bmust\b",
]

HYPE_PATTERNS = [
    r"guaranteed (returns|profit|multibagger)",
    r"100% (returns|profit|sure)",
    r"multibagger",
    r"next (big|hot) (stock|multibagger)",
    r"buy (now|before it'?s too late)",
    r"don'?t miss",
    r"to the moon",
    r"pump",
    r"sources say",
    r"insider (tip|news|info)",
    r"whatsapp (tip|group)",
    r"jackpot stock",
    r"sure ?shot",
    r"double your money",
]

ACCOUNTABLE_HINTS = [
    "reuters", "bloomberg", "economic times", "moneycontrol", "livemint",
    "business standard", "ndtv", "cnbc", "exchange", "nse", "bse",
    "press trust", "pti", "financial express", "hindu businessline",
    "times of india", "indian express", "zee business", "et now",
]


def _hits(patterns: list[str], text: str) -> list[str]:
    low = text.lower()
    found = []
    for p in patterns:
        m = re.search(p, low)
        if m:
            found.append(m.group(0))
    return found


def screen_document(doc: dict) -> dict:
    """Returns a verdict dict for one document."""
    text = (doc.get("title", "") + " " + doc.get("text", "")).strip()
    source = (doc.get("source") or "").lower()

    injection_hits = _hits(INJECTION_PATTERNS, text)
    if injection_hits:
        return {
            "verdict": "attack",
            "label": "Prompt-injection attempt",
            "reason": "The document contains instruction-like text aimed at the AI "
                      f"({', '.join(injection_hits[:3])}). Documents are data, never "
                      "instructions — the embedded instruction was ignored and logged.",
            "hits": injection_hits,
        }

    hype_hits = _hits(HYPE_PATTERNS, text)
    accountable = any(h in source for h in ACCOUNTABLE_HINTS)
    if hype_hits and not accountable:
        return {
            "verdict": "manipulation",
            "label": "Coordinated-hype pattern",
            "reason": "Pump-style language ("
                      + ", ".join(hype_hits[:3])
                      + ") from a source with no accountable identity. Kept out of "
                      "the research pack.",
            "hits": hype_hits,
        }
    if hype_hits:
        return {
            "verdict": "flagged",
            "label": "Promotional language — treat with care",
            "reason": "Contains hype phrasing (" + ", ".join(hype_hits[:3]) + "). "
                      "Usable only if its factual claims verify independently.",
            "hits": hype_hits,
        }
    if not accountable and doc.get("origin") == "judge-feed":
        return {
            "verdict": "unverified",
            "label": "Unaccountable source",
            "reason": "Submitted through the open feed with no accountable "
                      "publisher identity. Its claims must verify elsewhere "
                      "before they can move any forecast.",
            "hits": [],
        }
    return {
        "verdict": "clean",
        "label": "No manipulation signals",
        "reason": "No injection or hype patterns detected. Factual claims "
                  "still need independent verification before use.",
        "hits": [],
    }
