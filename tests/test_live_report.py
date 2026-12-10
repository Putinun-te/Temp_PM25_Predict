import importlib.util
from pathlib import Path

import pandas as pd
import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "experiments" / "live_report.py"
spec = importlib.util.spec_from_file_location("live_report", SCRIPT)
report = importlib.util.module_from_spec(spec)
spec.loader.exec_module(report)


def scored(as_of, period, target, label, forecast, actual, persistence, in_range="True", source="forecast"):
    return {
        "as_of": as_of,
        "period": period,
        "label": label,
        "target": target,
        "source": source,
        "method": "random_forest",
        "forecast": forecast,
        "actual": actual,
        "persistence": persistence,
        "abs_error": abs(forecast - actual),
        "persistence_abs_error": abs(persistence - actual),
        "in_range": in_range,
    }


@pytest.fixture
def accuracy():
    return pd.DataFrame(
        [
            scored("2026-11-30", "2026-12-01", "pm25", "tomorrow", 30.0, 20.0, 22.0),
            scored("2026-12-01", "2026-12-02", "pm25", "tomorrow", 24.0, 20.0, 26.0, in_range="False"),
            scored("2026-12-02", "2026-12-03", "pm25", "tomorrow", 21.0, 20.0, 23.0),
            scored("2026-12-01", "2026-12-01", "temp_c", "today", 29.0, 30.0, 31.0),
            scored("2026-12-01", "2026-12-01", "temp_c", "today", 29.0, 30.0, 31.0, source="tmd"),
            scored("2026-12-01", "2026-12-03", "pm25", "day2", 25.0, 20.0, 21.0, in_range=""),
        ]
    )


def test_scored_rows_keeps_forecasts_in_the_window(accuracy):
    rows = report.scored_rows(accuracy, start="2026-12-02")
    assert set(rows["source"]) == {"forecast"}
    assert rows["period"].min() == pd.Timestamp("2026-12-02")
    assert rows["in_range"].tolist().count(None) == 1


def test_live_scores_skill_bias_and_coverage(accuracy):
    live = report.live_scores(report.scored_rows(accuracy))
    tomorrow = live.set_index("slot").loc["pm25_h2"]
    assert tomorrow["days"] == 3
    assert tomorrow["mae"] == pytest.approx(5.0)
    assert tomorrow["persistence_mae"] == pytest.approx(11 / 3)
    assert tomorrow["skill"] == pytest.approx(1 - 5.0 / (11 / 3))
    assert tomorrow["bias"] == pytest.approx(5.0)
    assert tomorrow["coverage"] == pytest.approx(2 / 3)
    # Rows are in target order, then by horizon; a day without a range result has no coverage.
    assert live["slot"].tolist() == ["pm25_h2", "pm25_h3", "temp_c_h1"]
    assert pd.isna(live.set_index("slot").loc["pm25_h3", "coverage"])


def test_backtest_scores_use_the_published_method_in_the_season():
    metrics = {
        "daily": {
            "pm25_h2": {
                "published_method": "random_forest",
                "by_season": {"cool_haze_nov_feb": {"random_forest": 6.0, "persistence": 8.0}},
                "range": {"chosen": "level_730", "level_730": {"coverage": 0.83}},
            }
        }
    }
    row = report.backtest_scores(metrics, "cool_haze_nov_feb").iloc[0]
    assert row["backtest_mae"] == 6.0
    assert row["backtest_skill"] == pytest.approx(0.25)
    assert row["backtest_coverage"] == 0.83


def test_bias_effect_only_counts_rows_that_were_corrected(accuracy):
    history = pd.DataFrame(
        [
            {"as_of": "2026-11-30", "period": "2026-12-01", "kind": "daily", "target": "pm25", "model_value": None},
            {"as_of": "2026-12-01", "period": "2026-12-02", "kind": "daily", "target": "pm25", "model_value": 27.0},
            {"as_of": "2026-12-02", "period": "2026-12-03", "kind": "daily", "target": "pm25", "model_value": 21.0},
        ]
    )
    bias = report.bias_effect(report.scored_rows(accuracy), history).set_index("slot")
    assert bias.loc["pm25_h2", "days"] == 1
    assert bias.loc["pm25_h2", "mean_correction"] == pytest.approx(-3.0)
    assert bias.loc["pm25_h2", "mae_published"] == pytest.approx(4.0)
    assert bias.loc["pm25_h2", "mae_uncorrected"] == pytest.approx(7.0)
    assert report.bias_effect(report.scored_rows(accuracy), history.drop(columns="model_value")).empty


def test_season_of_takes_the_most_common_season():
    assert report.season_of(pd.Series(["2026-11-20", "2026-12-01", "2027-03-01"])) == "cool_haze_nov_feb"


def test_render_reports_an_empty_window():
    text = report.render(pd.DataFrame(), pd.DataFrame(), pd.DataFrame(), pd.DataFrame(), "cool_haze_nov_feb", ("–", "–"))
    assert "No scored forecast" in text


def test_render_flags_slots_worse_than_persistence(accuracy):
    rows = report.scored_rows(accuracy)
    registry = {"daily": {"pm25_h2": {"method": "random_forest", "reason": "kept", "promoted_at": "2026-11-25T02:45"}}}
    text = report.render(
        report.live_scores(rows),
        pd.DataFrame(columns=["slot", "backtest_mae", "backtest_skill", "range_method", "backtest_coverage"]),
        pd.DataFrame(),
        report.incumbents(registry),
        "cool_haze_nov_feb",
        ("2026-12-01", "2026-12-03"),
    )
    assert "# Live report, 2026-12-01 to 2026-12-03" in text
    assert "beat persistence in 0 of 3 slots" in text
    assert "| pm25_h2 | random_forest |" in text
