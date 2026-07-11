"""Cycle-013 plausibility spike (THROWAWAY, not production). Does DeepSeek news sentiment separate
next-day returns at all, on POST-cutoff data (DeepSeek cutoff Apr-2024)? If the +1 bucket doesn't
beat the -1 bucket, skip the full gateway news build. Hits Alpaca (news + adjusted bars) and
DeepSeek directly; scores are disk-cached. Anonymization is deferred (post-cutoff is the main
contamination guard for a spike)."""

from __future__ import annotations

import asyncio
import json
import os
from pathlib import Path

import httpx
from openai import AsyncOpenAI

KID = os.environ["APCA_API_KEY_ID"]
SEC = os.environ["APCA_API_SECRET_KEY"]
ALPACA_HDR = {"APCA-API-KEY-ID": KID, "APCA-API-SECRET-KEY": SEC}
NEWS_URL = "https://data.alpaca.markets/v1beta1/news"
BARS_URL = "https://data.alpaca.markets/v2/stocks/{sym}/bars"
CACHE = Path(os.environ["SPIKE_CACHE"])
CACHE.mkdir(parents=True, exist_ok=True)

# Newsy large caps; post-cutoff window (DeepSeek knows nothing after Apr 2024).
UNIVERSE = ["AAPL", "NVDA", "TSLA", "AMZN", "META", "MSFT", "AMD", "GOOGL", "NFLX", "JPM"]
START = "2024-04-15T00:00:00Z"
END = "2025-01-08T00:00:00Z"
MAX_PER_SYMBOL = 80  # keep the spike cheap (~cents)

_llm = AsyncOpenAI(base_url=os.environ["LLM_BASE_URL"], api_key=os.environ["LLM_API_KEY"])
_MODEL = os.environ.get("LLM_MODEL", "deepseek-chat")


async def fetch_news(client: httpx.AsyncClient, sym: str) -> list[dict]:
    cache = CACHE / f"news_{sym}.json"
    if cache.exists():
        return json.loads(cache.read_text())
    out: list[dict] = []
    token = None
    while len(out) < MAX_PER_SYMBOL:
        params = {"symbols": sym, "start": START, "end": END, "limit": 50, "sort": "asc"}
        if token:
            params["page_token"] = token
        r = await client.get(NEWS_URL, headers=ALPACA_HDR, params=params, timeout=30)
        r.raise_for_status()
        d = r.json()
        for n in d.get("news", []):
            out.append({"created_at": n["created_at"], "headline": n["headline"],
                        "symbols": n.get("symbols", [])})
        token = d.get("next_page_token")
        if not token:
            break
    out = out[:MAX_PER_SYMBOL]
    cache.write_text(json.dumps(out))
    return out


async def fetch_closes(client: httpx.AsyncClient, sym: str) -> dict[str, float]:
    cache = CACHE / f"bars_{sym}.json"
    if cache.exists():
        return json.loads(cache.read_text())
    closes: dict[str, float] = {}
    token = None
    while True:
        params = {"timeframe": "1Day", "adjustment": "all", "start": "2024-03-01T00:00:00Z",
                  "end": "2025-01-20T00:00:00Z", "limit": 1000}
        if token:
            params["page_token"] = token
        url = BARS_URL.format(sym=sym)
        r = await client.get(url, headers=ALPACA_HDR, params=params, timeout=30)
        r.raise_for_status()
        d = r.json()
        for b in d.get("bars", []):
            closes[b["t"][:10]] = b["c"]
        token = d.get("next_page_token")
        if not token:
            break
    cache.write_text(json.dumps(closes))
    return closes


async def score(headline: str, cache: dict[str, int]) -> int:
    if headline in cache:
        return cache[headline]
    prompt = (
        "Score the sentiment of this financial news headline for the primary company's stock over "
        "the next few days. Reply with ONLY one token: -1 (bearish), 0 (neutral), or 1 (bullish).\n"
        f"Headline: {headline}"
    )
    resp = await _llm.chat.completions.create(
        model=_MODEL, messages=[{"role": "user", "content": prompt}], temperature=0, max_tokens=8
    )
    txt = (resp.choices[0].message.content or "0").strip()
    val = 1 if "1" in txt and "-1" not in txt else (-1 if "-1" in txt else 0)
    cache[headline] = val
    return val


def _next_day_return(closes: dict[str, float], sorted_days: list[str], date: str) -> float | None:
    # first trading day strictly after `date`, and the one after it → close-to-close return
    import bisect
    i = bisect.bisect_right(sorted_days, date)
    if i + 1 >= len(sorted_days):
        return None
    d0, d1 = sorted_days[i], sorted_days[i + 1]
    c0, c1 = closes.get(d0), closes.get(d1)
    return (c1 / c0 - 1.0) if c0 and c1 else None


async def main() -> None:
    score_cache_path = CACHE / "scores.json"
    score_cache: dict[str, int] = (
        json.loads(score_cache_path.read_text()) if score_cache_path.exists() else {}
    )
    buckets: dict[int, list[float]] = {-1: [], 0: [], 1: []}
    total_headlines = 0
    async with httpx.AsyncClient() as client:
        for sym in UNIVERSE:
            news = await fetch_news(client, sym)
            closes = await fetch_closes(client, sym)
            days = sorted(closes)
            # only headlines where this symbol is among the first 3 tagged (primary-ish)
            relevant = [n for n in news if sym in n["symbols"][:3]]
            for n in relevant:
                s = await score(n["headline"], score_cache)
                ret = _next_day_return(closes, days, n["created_at"][:10])
                if ret is not None:
                    buckets[s].append(ret)
                    total_headlines += 1
            score_cache_path.write_text(json.dumps(score_cache))
            print(f"  {sym}: {len(relevant)} relevant headlines scored")

    print(f"\n  Post-cutoff spike: {total_headlines} (headline, next-day-return) pairs\n")
    import statistics
    for s in (1, 0, -1):
        rs = buckets[s]
        if rs:
            mean = statistics.mean(rs) * 100
            n = len(rs)
            sd = statistics.pstdev(rs) * 100 if n > 1 else 0.0
            se = sd / (n ** 0.5) if n else 0.0
            print(f"  sentiment {s:+d}: n={n:4d}  mean next-day ret={mean:+.3f}%  (±{se:.3f}% SE)")
    up, dn = buckets[1], buckets[-1]
    if up and dn:
        spread = (statistics.mean(up) - statistics.mean(dn)) * 100
        # crude two-sample t on the +1 vs -1 difference
        import math
        vu = statistics.pvariance(up) if len(up) > 1 else 0.0
        vd = statistics.pvariance(dn) if len(dn) > 1 else 0.0
        se = math.sqrt(vu / len(up) + vd / len(dn)) * 100 if vu + vd > 0 else 0.0
        t = spread / se if se else 0.0
        print(f"\n  (+1) − (−1) next-day spread = {spread:+.3f}%   t≈{t:+.2f}")
        print("  → plausible signal" if t > 2 else "  → NO meaningful separation (skip the build)")


if __name__ == "__main__":
    asyncio.run(main())
