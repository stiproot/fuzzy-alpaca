from orchestrator.application.governor import governor_decision


def test_normal_below_halt_threshold() -> None:
    s = governor_decision(prior_peak=100_000.0, equity=95_000.0)  # -5%
    assert s.action == "normal" and abs(s.drawdown - 0.05) < 1e-9 and s.peak_equity == 100_000.0


def test_halt_buys_at_ten_percent() -> None:
    s = governor_decision(100_000.0, 90_000.0)  # -10%
    assert s.action == "halt_buys"


def test_flatten_at_fifteen_percent() -> None:
    s = governor_decision(100_000.0, 84_000.0)  # -16%
    assert s.action == "flatten"


def test_peak_ratchets_up_with_new_high() -> None:
    s = governor_decision(prior_peak=100_000.0, equity=110_000.0)
    assert s.peak_equity == 110_000.0 and s.action == "normal" and s.drawdown == 0.0


def test_custom_thresholds() -> None:
    assert governor_decision(100.0, 96.0, halt_pct=0.03, flatten_pct=0.05).action == "halt_buys"
    assert governor_decision(100.0, 94.0, halt_pct=0.03, flatten_pct=0.05).action == "flatten"
