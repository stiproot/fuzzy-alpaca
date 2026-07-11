"""Point-in-time fundamentals scoring — cycle-12 experiment (see docs/experiments/012-*).
Pure: turns raw SEC EDGAR companyfacts into per-name daily factor series aligned to a bar timeline,
where each day uses ONLY figures whose filing (`filed`) date is on or before that day. That PIT rule
is the whole game — using a value before it was public, or a later restatement, is the lookahead
trap. Causal by construction (each day depends only on dates/closes up to it), tested via the prefix
invariant.

Deliberate simplification (logged in the experiment): annual (10-K) figures only, forward-filled
from their filing date — no TTM assembly. Quality and value are slow; annual is standard and avoids
quarter-summing bugs on a first pass. `None` = the factor is undefined that day (no filing known
yet, or a degenerate denominator) and the name drops out of that day's cross-sectional rank."""

from __future__ import annotations

from collections.abc import Mapping, Sequence

# Tag fallbacks: issuers tag the same line differently across the taxonomy.
_REVENUE_TAGS = ("Revenues", "RevenueFromContractWithCustomerExcludingAssessedTax")
_COGS_TAGS = ("CostOfGoodsAndServicesSold", "CostOfRevenue")
_NET_INCOME_TAGS = ("NetIncomeLoss",)
_ASSETS_TAGS = ("Assets",)
_SHARES_TAGS = ("EntityCommonStockSharesOutstanding",)  # dei taxonomy


def _observations(facts: Mapping[str, object], taxonomy: str, tag: str) -> list[dict[str, object]]:
    root = facts.get("facts")
    if not isinstance(root, dict):
        return []
    tax = root.get(taxonomy)
    if not isinstance(tax, dict):
        return []
    node = tax.get(tag)
    if not isinstance(node, dict):
        return []
    units = node.get("units")
    if not isinstance(units, dict):
        return []
    out: list[dict[str, object]] = []
    for series in units.values():  # USD, or shares
        if isinstance(series, list):
            out.extend(o for o in series if isinstance(o, dict))
    return out


def _annual(observations: Sequence[dict[str, object]]) -> list[tuple[str, str, float]]:
    """(filed, end, value) for annual 10-K facts, sorted by filed. Non-10-K rows are dropped so a
    quarterly restatement can't leak in as an 'annual' figure."""
    rows: list[tuple[str, str, float]] = []
    for o in observations:
        if o.get("form") != "10-K":
            continue
        filed, end, val = o.get("filed"), o.get("end"), o.get("val")
        if isinstance(filed, str) and isinstance(end, str) and isinstance(val, (int, float)):
            rows.append((filed, end, float(val)))
    return sorted(rows)


def _asof(annual: Sequence[tuple[str, str, float]], date: str) -> float | None:
    """The latest-known annual value as of `date`: among facts filed on/before `date`, the one for
    the most recent fiscal period end (tie-break latest filing). None if nothing filed yet."""
    known = [(end, filed, val) for filed, end, val in annual if filed <= date]
    if not known:
        return None
    return max(known)[2]


def _annual_any(
    facts: Mapping[str, object], taxonomy: str, tags: Sequence[str]
) -> list[tuple[str, str, float]]:
    """Annual rows MERGED across all tag variants, sorted by filed. Merging (not first-with-any) is
    required because issuers migrate tags over time (e.g. `Revenues` →
    `RevenueFromContractWithCustomerExcludingAssessedTax` ~2018); picking one tag would leave a name
    stuck on stale figures for recent dates."""
    rows: list[tuple[str, str, float]] = []
    for tag in tags:
        rows.extend(_annual(_observations(facts, taxonomy, tag)))
    return sorted(rows)


def gross_profitability_series(
    facts: Mapping[str, object], dates: Sequence[str]
) -> list[float | None]:
    """Quality = (Revenue - COGS) / Assets, all latest-known-annual as of each date. No price."""
    rev = _annual_any(facts, "us-gaap", _REVENUE_TAGS)
    cogs = _annual_any(facts, "us-gaap", _COGS_TAGS)
    assets = _annual_any(facts, "us-gaap", _ASSETS_TAGS)
    out: list[float | None] = []
    for d in dates:
        r, c, a = _asof(rev, d), _asof(cogs, d), _asof(assets, d)
        ok = r is not None and c is not None and a is not None and a > 0
        out.append((r - c) / a if ok else None)  # type: ignore[operator]
    return out


def earnings_yield_series(
    facts: Mapping[str, object], dates: Sequence[str], closes: Sequence[float]
) -> list[float | None]:
    """Value = annual net income / market cap, market cap = shares_outstanding(PIT) * close.
    Can be negative (a loss ranks as poor value); None only if a figure is missing/degenerate."""
    ni = _annual_any(facts, "us-gaap", _NET_INCOME_TAGS)
    shares = _annual_any(facts, "dei", _SHARES_TAGS)
    out: list[float | None] = []
    for d, close in zip(dates, closes, strict=True):
        n, s = _asof(ni, d), _asof(shares, d)
        mcap = s * close if s is not None else None
        out.append(n / mcap if n is not None and mcap is not None and mcap > 0 else None)
    return out
