"""Coin Metrics community-API ingest — the effect edge for on-chain metrics (cycle-14, exp 014).
Fetches BTC daily PriceUSD + CapMVRVCur (MVRV ratio); httpx errors mapped into a Result. Free, no
key. Disk-cached (closed daily points are immutable). Returns plain aligned rows (date, price,
mvrv) — no domain interpretation here."""

from __future__ import annotations

import json
import os
from pathlib import Path

import httpx
from returns.result import Failure, Result, Success

_URL = "https://community-api.coinmetrics.io/v4/timeseries/asset-metrics"


class CoinMetricsClient:
    def __init__(self, cache_dir: str | None = None, timeout: float = 60.0) -> None:
        default_cache = os.environ.get("COINMETRICS_CACHE", "/tmp/coinmetrics-cache")
        self._cache = Path(cache_dir or default_cache)
        self._cache.mkdir(parents=True, exist_ok=True)
        self._timeout = timeout

    async def asset_metrics(
        self, asset: str, metrics: list[str], start: str = "2010-01-01"
    ) -> Result[list[dict[str, str]], str]:
        """Raw daily rows for `metrics` on `asset` (each row: {time, <metric>: str, ...})."""
        key = f"{asset}_{'_'.join(sorted(metrics))}.json"
        cache = self._cache / key
        if cache.exists():
            return Success(json.loads(cache.read_text()))
        # A single page_size=10000 request returns the full daily history for any single asset
        # (BTC ~5.8k points since 2010); no pagination — the community API hands back a
        # next_page_token even past the last page, so a token loop never terminates cleanly.
        params = {
            "assets": asset, "metrics": ",".join(metrics),
            "frequency": "1d", "start_time": start, "page_size": "10000",
        }
        try:
            async with httpx.AsyncClient(timeout=self._timeout) as client:
                resp = await client.get(_URL, params=params)
        except httpx.HTTPError as exc:
            return Failure(f"coinmetrics {asset}: {exc}")
        if resp.status_code != 200:
            return Failure(f"coinmetrics {asset}: HTTP {resp.status_code}")
        rows: list[dict[str, str]] = resp.json().get("data", [])
        cache.write_text(json.dumps(rows))
        return Success(rows)


def aligned_price_mvrv(rows: list[dict[str, str]]) -> tuple[list[str], list[float], list[float]]:
    """From raw CapMVRVCur+PriceUSD rows, the ascending (dates, closes, mvrv) with both present.
    Pure."""
    dates: list[str] = []
    closes: list[float] = []
    mvrv: list[float] = []
    for r in sorted(rows, key=lambda x: x["time"]):
        p, m = r.get("PriceUSD"), r.get("CapMVRVCur")
        if p is None or m is None:
            continue
        dates.append(r["time"][:10])
        closes.append(float(p))
        mvrv.append(float(m))
    return dates, closes, mvrv
