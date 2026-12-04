import importlib.util
import json
from pathlib import Path

import pandas as pd
import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "experiments" / "season_summary.py"
spec = importlib.util.spec_from_file_location("season_summary", SCRIPT)
season = importlib.util.module_from_spec(spec)
spec.loader.exec_module(season)


def forecast(as_of, period, value, chance=None, drivers=None):
    return {
        "as_of": as_of,
        "kind": "daily",
        "period": period,
        "target": "pm25",
        "method": "random_forest",
        "value": value,
        "p_above_standard": chance,
        "drivers": json.dumps({"typical": 30.0, "parts": drivers}) if drivers else None,
    }


@pytest.fixture
def rows():
    history = pd.DataFrame(
        [
            # 10 Jan is over the standard; warned 2 days ahead, missed 3 days ahead.
            forecast("2027-01-07", "2027-01-10", 30.0, 0.2),
            forecast("2027-01-08", "2027-01-10", 41.0, 0.6),
            forecast("2027-01-09", "2027-01-10", 44.0, 0.7, {"wind": 6.0, "fires": 2.0}),
            forecast("2027-01-10", "2027-01-10", 50.0, 0.9),
            # 11 Jan stays under; the forecast for it is a false alarm, decided by value (no chance recorded).
            forecast("2027-01-10", "2027-01-11", 40.0, None, {"wind": -1.0, "fires": 9.0}),
            # Outside the season and an hourly row are ignored.
            forecast("2026-10-01", "2026-10-02", 60.0, 0.9),
            {**forecast("2027-01-10", "2027-01-10", 99.0, 0.9), "kind": "hourly"},
        ]
    )
    measured = pd.Series({pd.Timestamp("2027-01-10"): 52.0, pd.Timestamp("2027-01-11"): 30.0, pd.Timestamp("2026-10-02"): 70.0})
    return season.scored_forecasts(history, measured, "pm25", "2026-11-01", "2027-04-30")


def test_only_season_daily_forecasts_are_scored(rows):
    assert len(rows) == 5 and rows["lead"].tolist() == [0, 1, 2, 3, 1]


def test_each_lead_counts_hits_and_false_alarms(rows):
    table = season.by_lead(rows).set_index("lead")
    assert table.loc[1, "caught"] == 1 and table.loc[1, "false_alarms"] == 1
    assert table.loc[1, "warnings_right"] == pytest.approx(0.5)
    assert table.loc[3, "missed"] == 1 and table.loc[3, "hit_rate"] == 0


def test_a_warning_counts_from_the_longest_unbroken_lead(rows):
    days = season.exceedance_days(rows)
    assert days.to_dict("records") == [
        {"date": pd.Timestamp("2027-01-10").date(), "actual": 52.0, "warned_from": 2, "leads_warned": "012", "leads_published": 4}
    ]


def test_misses_carry_their_published_parts(rows):
    misses = season.biggest_misses(rows, 5)
    assert misses["error"].tolist() == [10.0, -8.0]
    assert misses.loc[0, "fires"] == 9.0 and misses.loc[1, "wind"] == 6.0
    table = season.mean_parts(misses.iloc[:1], misses)
    assert table.loc["too_high", "fires"] == 9.0 and table.loc["all", "wind"] == pytest.approx(2.5)
    assert table["forecasts"].tolist() == [1, 2]
