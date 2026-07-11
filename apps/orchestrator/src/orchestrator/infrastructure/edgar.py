"""SEC EDGAR companyfacts ingest — the effect edge for fundamentals (cycle-12, experiment 012).
Fetches XBRL company facts per ticker with point-in-time filing dates intact; all httpx/IO is
caught and mapped into a Result. Disk-cached (facts are immutable once filed) so a re-run doesn't
refetch. SEC asks for a descriptive User-Agent and <= 10 req/s; we send one and rate-limit.

Raw facts (plain JSON dicts) cross into the pure scorer (application/fundamentals.py) unchanged —
the adapter does no domain interpretation."""

from __future__ import annotations

import asyncio
import json
import os
from pathlib import Path

import httpx
from returns.result import Failure, Result, Success

_TICKERS_URL = "https://www.sec.gov/files/company_tickers.json"
_FACTS_URL = "https://data.sec.gov/api/xbrl/companyfacts/CIK{cik:010d}.json"
# SEC blocks requests without a descriptive UA; include contact per their fair-access policy.
_DEFAULT_UA = "fuzzy-alpaca research (code.stip.si@gmail.com)"


class EdgarClient:
    def __init__(
        self,
        user_agent: str | None = None,
        cache_dir: str | None = None,
        min_interval_s: float = 0.15,  # ~6-7 req/s, under SEC's 10/s ceiling
        timeout: float = 30.0,
    ) -> None:
        self._headers = {"User-Agent": user_agent or _DEFAULT_UA}
        self._cache = Path(cache_dir or os.environ.get("EDGAR_CACHE", "/tmp/edgar-cache"))
        self._cache.mkdir(parents=True, exist_ok=True)
        self._min_interval = min_interval_s
        self._timeout = timeout
        self._cik_map: dict[str, int] | None = None

    async def _get_json(self, url: str) -> Result[object, str]:
        try:
            async with httpx.AsyncClient(timeout=self._timeout) as client:
                resp = await client.get(url, headers=self._headers)
        except httpx.HTTPError as exc:
            return Failure(f"GET {url}: {exc}")
        if resp.status_code != 200:
            return Failure(f"GET {url}: HTTP {resp.status_code}")
        try:
            return Success(resp.json())
        except ValueError as exc:
            return Failure(f"decode {url}: {exc}")

    async def ticker_to_cik(self) -> Result[dict[str, int], str]:
        """Map upper-case ticker -> CIK (int). Cached in memory and on disk."""
        if self._cik_map is not None:
            return Success(self._cik_map)
        cached = self._cache / "company_tickers.json"
        if cached.exists():
            raw = json.loads(cached.read_text())
        else:
            fetched = await self._get_json(_TICKERS_URL)
            if not isinstance(fetched, Success):
                return Failure(fetched.failure())
            raw = fetched.unwrap()
            cached.write_text(json.dumps(raw))
        # shape: { "0": {"cik_str": 320193, "ticker": "AAPL", ...}, ... }
        mapping = {
            str(row["ticker"]).upper(): int(row["cik_str"])
            for row in raw.values()
            if isinstance(row, dict) and "ticker" in row and "cik_str" in row
        }
        self._cik_map = mapping
        return Success(mapping)

    async def company_facts(self, cik: int) -> Result[dict[str, object], str]:
        """Raw companyfacts JSON for a CIK. Disk-cached (immutable once filed)."""
        cached = self._cache / f"facts_{cik:010d}.json"
        if cached.exists():
            return Success(json.loads(cached.read_text()))
        await asyncio.sleep(self._min_interval)
        fetched = await self._get_json(_FACTS_URL.format(cik=cik))
        if not isinstance(fetched, Success):
            return Failure(fetched.failure())
        facts = fetched.unwrap()
        if not isinstance(facts, dict):
            return Failure(f"facts for CIK {cik}: not an object")
        cached.write_text(json.dumps(facts))
        return Success(facts)

    async def facts_for(self, tickers: list[str]) -> dict[str, dict[str, object]]:
        """Fetch facts for many tickers; skips names with no CIK or a failed fetch (logged).
        Returns {ticker: raw_facts}."""
        cik_result = await self.ticker_to_cik()
        if not isinstance(cik_result, Success):
            print(f"  EDGAR ticker map failed: {cik_result.failure()}")
            return {}
        cik_map = cik_result.unwrap()
        out: dict[str, dict[str, object]] = {}
        for t in tickers:
            cik = cik_map.get(t.upper())
            if cik is None:
                print(f"  skip {t}: no CIK in SEC map")
                continue
            facts = await self.company_facts(cik)
            if isinstance(facts, Success):
                out[t] = facts.unwrap()
            else:
                print(f"  skip {t}: {facts.failure()}")
        return out
