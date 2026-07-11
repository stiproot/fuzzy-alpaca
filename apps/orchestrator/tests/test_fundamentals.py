from orchestrator.application.fundamentals import (
    earnings_yield_series,
    gross_profitability_series,
)


def _facts(us_gaap: dict, dei: dict | None = None) -> dict:
    return {"facts": {"us-gaap": us_gaap, "dei": dei or {}}}


def _rows(rows: list[tuple[str, str, float]]) -> list[dict]:
    # (filed, end, val) -> annual 10-K facts
    return [{"filed": f, "end": e, "val": v, "form": "10-K"} for f, e, v in rows]


def _usd(rows: list[tuple[str, str, float]]) -> dict:
    return {"units": {"USD": _rows(rows)}}


def _shares(rows: list[tuple[str, str, float]]) -> dict:
    return {"units": {"shares": _rows(rows)}}


def test_pit_a_figure_is_invisible_before_its_filing_date() -> None:
    facts = _facts({
        "Revenues": _usd([("2022-02-01", "2021-12-31", 1000.0)]),
        "CostOfGoodsAndServicesSold": _usd([("2022-02-01", "2021-12-31", 600.0)]),
        "Assets": _usd([("2022-02-01", "2021-12-31", 800.0)]),
    })
    # day before the filing → undefined; on/after → (1000-600)/800 = 0.5
    gp = gross_profitability_series(facts, ["2022-01-31", "2022-02-01", "2022-03-01"])
    assert gp[0] is None
    assert gp[1] == 0.5 and gp[2] == 0.5


def test_gross_profitability_merges_tag_variants() -> None:
    # old `Revenues` tag stops 2019; new tag carries 2023 — must use latest, not the stale one
    facts = _facts({
        "Revenues": _usd([("2019-02-01", "2018-12-31", 100.0)]),
        "RevenueFromContractWithCustomerExcludingAssessedTax": _usd(
            [("2023-02-01", "2022-12-31", 500.0)]
        ),
        "CostOfGoodsAndServicesSold": _usd([("2023-02-01", "2022-12-31", 200.0)]),
        "Assets": _usd([("2023-02-01", "2022-12-31", 600.0)]),
    })
    gp = gross_profitability_series(facts, ["2023-06-01"])
    assert gp[0] is not None and abs(gp[0] - (500.0 - 200.0) / 600.0) < 1e-9


def test_earnings_yield_uses_shares_times_price_and_pit() -> None:
    facts = _facts(
        {"NetIncomeLoss": _usd([("2023-02-01", "2022-12-31", 90.0)])},
        dei={"EntityCommonStockSharesOutstanding": _shares([("2023-02-01", "2022-12-31", 100.0)])},
    )
    # market cap = 100 shares * $30 = 3000; EY = 90/3000 = 0.03
    ey = earnings_yield_series(facts, ["2023-01-01", "2023-06-01"], [30.0, 30.0])
    assert ey[0] is None  # before filing
    assert abs(ey[1] - 0.03) < 1e-9


def test_negative_earnings_yield_is_kept_not_dropped() -> None:
    facts = _facts(
        {"NetIncomeLoss": _usd([("2023-02-01", "2022-12-31", -50.0)])},
        dei={"EntityCommonStockSharesOutstanding": _shares([("2023-02-01", "2022-12-31", 100.0)])},
    )
    ey = earnings_yield_series(facts, ["2023-06-01"], [10.0])
    assert ey[0] is not None and ey[0] < 0  # a loss ranks as poor value, not missing


def test_degenerate_denominator_is_none() -> None:
    facts = _facts({
        "Revenues": _usd([("2022-02-01", "2021-12-31", 1000.0)]),
        "CostOfGoodsAndServicesSold": _usd([("2022-02-01", "2021-12-31", 600.0)]),
        "Assets": _usd([("2022-02-01", "2021-12-31", 0.0)]),  # zero assets
    })
    assert gross_profitability_series(facts, ["2022-06-01"]) == [None]


def test_prefix_invariance() -> None:
    facts = _facts(
        {
            "Revenues": _usd([("2022-02-01", "2021-12-31", 1000.0)]),
            "CostOfGoodsAndServicesSold": _usd([("2022-02-01", "2021-12-31", 600.0)]),
            "Assets": _usd([("2022-02-01", "2021-12-31", 800.0)]),
            "NetIncomeLoss": _usd([("2022-02-01", "2021-12-31", 90.0)]),
        },
        dei={"EntityCommonStockSharesOutstanding": _shares([("2022-02-01", "2021-12-31", 100.0)])},
    )
    dates = ["2022-01-31", "2022-02-01", "2022-03-01"]
    closes = [10.0, 11.0, 12.0]
    gp = gross_profitability_series(facts, dates)
    ey = earnings_yield_series(facts, dates, closes)
    assert gross_profitability_series(facts, dates[:2]) == gp[:2]
    assert earnings_yield_series(facts, dates[:2], closes[:2]) == ey[:2]
