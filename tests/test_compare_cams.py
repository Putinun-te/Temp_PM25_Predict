import importlib.util
from pathlib import Path

import pandas as pd
import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "experiments" / "compare_cams.py"
spec = importlib.util.spec_from_file_location("compare_cams", SCRIPT)
cams = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cams)

DAYS = pd.date_range("2026-12-01", periods=12, freq="D")


@pytest.fixture
def rows():
    """CAMS always reads 4 too low for tomorrow and ours 2 too high; the air is always 20."""
    archive = pd.DataFrame(
        {
            "time": DAYS.tz_localize("Asia/Bangkok").tz_convert("UTC"),
            "horizon_days": 2,
            "cams_pm25": 16.0,
        }
    )
    history = pd.DataFrame(
        {
            "kind": "daily",
            "target": "pm25",
            "label": "tomorrow",
            "period": DAYS.strftime("%Y-%m-%d"),
            "value": 22.0,
            "method": "random_forest",
        }
    )
    measured = pd.Series(20.0, index=pd.date_range("2026-11-25", DAYS[-1], freq="D"))
    return cams.matched_days(archive, history, measured)


def test_mix_is_half_ours_and_half_corrected_cams(rows):
    # The forecast for a day is issued the day before, so CAMS is corrected from the ninth day on.
    assert rows["mix"].notna().tolist() == [False] * 8 + [True] * 4
    assert rows["cams_debiased"].dropna().unique() == pytest.approx([20.0])
    assert rows["mix"].dropna().unique() == pytest.approx([21.0])


def test_mix_summary_scores_every_method_on_the_same_days(rows):
    table = cams.mix_summary(rows).iloc[0]
    assert table["days"] == 4
    assert table["mix_mae"] == pytest.approx(1.0) and table["ours_mae"] == pytest.approx(2.0)
    assert table["mix_closer_share"] == pytest.approx(1.0)
    assert cams.mix_summary(rows[rows["date"] >= cams.MIX_FIXED]).empty
