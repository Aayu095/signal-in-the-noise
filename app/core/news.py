"""News ingestion from free public RSS (Google News). Every document that
enters the desk is a first-class record: source, time, text. Nothing is
trusted by default — the firewall and claim engine grade it later."""
import hashlib
import re
import urllib.parse
import xml.etree.ElementTree as ET
from datetime import datetime, timezone

import requests

QUERIES = {
    "RELIANCE.NS": "Reliance Industries share news",
    "TCS.NS": "TCS Tata Consultancy Services share news",
    "HDFCBANK.NS": "HDFC Bank share news",
    "INFY.NS": "Infosys share news",
    "BHARTIARTL.NS": "Bharti Airtel share news",
    "SBIN.NS": "State Bank of India share news",
    "MARKET": "NSE NIFTY Sensex Indian stock market today",
}

_cache: dict[str, dict] = {}


def _clean(html_text: str) -> str:
    text = re.sub(r"<[^>]+>", " ", html_text or "")
    return re.sub(r"\s+", " ", text).strip()


def fetch_feed(query: str, limit: int = 8) -> list[dict]:
    url = (
        "https://news.google.com/rss/search?q="
        + urllib.parse.quote(query)
        + "&hl=en-IN&gl=IN&ceid=IN:en"
    )
    try:
        r = requests.get(url, timeout=20,
                         headers={"User-Agent": "Mozilla/5.0 SignalDesk/1.0"})
        r.raise_for_status()
        root = ET.fromstring(r.content)
    except Exception:
        return _cache.get(query, {}).get("docs", [])
    docs = []
    for item in root.iter("item"):
        title = _clean(item.findtext("title") or "")
        desc = _clean(item.findtext("description") or "")
        link = item.findtext("link") or ""
        src_el = item.find("source")
        source = _clean(src_el.text if src_el is not None else "") or "Unknown outlet"
        pub = item.findtext("pubDate") or ""
        if not title:
            continue
        doc_id = hashlib.sha1((title + link).encode()).hexdigest()[:12]
        docs.append({
            "id": doc_id,
            "title": title,
            "text": (title + ". " + desc)[:1200],
            "source": source,
            "link": link,
            "published": pub,
            "ingested_at": datetime.now(timezone.utc).isoformat(),
            "origin": "live-feed",
        })
        if len(docs) >= limit:
            break
    _cache[query] = {"docs": docs, "ts": time.time()}
    return docs


import time  # noqa: E402


def get_news(ticker: str) -> list[dict]:
    cached = _cache.get(QUERIES.get(ticker, ""))
    if cached and time.time() - cached["ts"] < 600:
        return cached["docs"]
    return fetch_feed(QUERIES.get(ticker, ticker))


def get_market_news() -> list[dict]:
    return get_news("MARKET")
