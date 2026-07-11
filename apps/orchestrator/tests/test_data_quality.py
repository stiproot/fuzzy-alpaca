from orchestrator.application.data_quality import (
    SPLIT_MOVE_THRESHOLD,
    max_abs_daily_move,
    split_artifacts,
)
from orchestrator.domain.strategy import Bar


def _series(closes: list[float]) -> list[Bar]:
    return [
        Bar(ts=f"2024-01-{i + 1:02d}", open=c, high=c, low=c, close=c, volume=100.0)
        for i, c in enumerate(closes)
    ]


def test_max_abs_daily_move_finds_worst_and_date() -> None:
    move, when = max_abs_daily_move(_series([100.0, 105.0, 10.0, 11.0]))  # 105->10 = -90.5%
    assert abs(move - 0.9048) < 1e-3
    assert when == "2024-01-03"


def test_max_abs_daily_move_short_series() -> None:
    assert max_abs_daily_move(_series([100.0])) == (0.0, "")


def test_split_artifacts_flags_only_contaminated_names() -> None:
    uni = {
        "CLEAN": _series([100.0 * 1.01**i for i in range(10)]),  # steady, no big move
        "SPLIT": _series([1000.0, 1010.0, 100.0, 101.0]),  # 10:1 split artifact (-90%)
    }
    hits = split_artifacts(uni)
    assert [h[0] for h in hits] == ["SPLIT"]
    assert hits[0][1] > SPLIT_MOVE_THRESHOLD


def test_split_artifacts_clean_universe_is_empty() -> None:
    uni = {"A": _series([100.0 * 1.02**i for i in range(20)])}
    assert split_artifacts(uni) == []
