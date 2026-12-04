import joblib
import numpy as np
import pandas as pd
import pytest

from pm25.explain import group_of, group_shapley, typical_days
from pm25.features import EXOGENOUS_COLUMNS, build_features, model_inputs
from pm25.predict import build_forecast
from pm25.train import make_candidate, model_path


@pytest.mark.parametrize(
    ("column", "group"),
    [
        ("pm25_lag0", "recent"),
        ("pm10_mean14", "recent"),
        ("om_pm25_lag1", "modelled"),
        ("nwp_wind_u", "wind"),
        ("wind_kmh_mean3", "wind"),
        ("nwp_precip_mm", "rain"),
        ("rh_pct_lag0", "rain"),
        ("nwp_cloud_pct", "rain"),
        ("nwp_pressure_hpa", "temperature"),
        ("temp_c_lag1", "temperature"),
        ("fire_frp_mean3", "fires"),
        ("doy_sin", "calendar"),
        ("something_new", "other"),
    ],
)
def test_each_feature_has_a_group(column, group):
    assert group_of(column) == group


def frame(a, b):
    return pd.DataFrame({"a": a, "b": b}, dtype=float)


def test_parts_of_an_additive_model_are_its_terms():
    typical = frame([0.0, 2.0], [1.0, 3.0])
    row = frame([5.0], [4.0])
    base, parts = group_shapley(lambda x: 2 * x["a"] + 3 * x["b"] + 1, row, typical, {"x": ["a"], "y": ["b"]})
    assert base == pytest.approx(2 * 1.0 + 3 * 2.0 + 1)
    assert parts == pytest.approx({"x": 2 * (5 - 1), "y": 3 * (4 - 2)})


def test_parts_of_an_interaction_add_up_and_are_shared():
    typical = frame([0.0], [0.0])
    row = frame([2.0], [3.0])
    base, parts = group_shapley(lambda x: x["a"] * x["b"], row, typical, {"x": ["a"], "y": ["b"]})
    assert base == 0.0
    # Neither input matters alone, so the product is split evenly.
    assert parts == pytest.approx({"x": 3.0, "y": 3.0})


def test_typical_days_are_the_same_time_of_year_and_not_the_last_month():
    index = pd.date_range("2022-01-01", "2026-12-01", freq="D")
    features = pd.DataFrame({"pm25_lag0": 1.0}, index=index)
    rows = typical_days(features, pd.Timestamp("2026-12-01"), 1, "pm25")
    # Every origin from 1 November to about 31 December in 2022 to 2025 (61 or 62 days), and 1 November 2026.
    assert 4 * 61 < len(rows) <= 4 * 62 + 1
    assert rows.index.min().year == 2022 and rows.index.max() <= pd.Timestamp("2026-11-01")
    target_days = (rows.index + pd.Timedelta(days=1)).day_of_year
    assert all(min(abs(d - 336), 365 - abs(d - 336)) <= 30 for d in target_days)


def test_a_short_history_falls_back_to_the_last_year():
    index = pd.date_range("2026-03-01", "2026-12-01", freq="D")
    features = pd.DataFrame({"pm25_lag0": 1.0}, index=index)
    rows = typical_days(features, pd.Timestamp("2026-12-01"), 1, "pm25")
    assert len(rows) == 246 and rows.index.max() <= pd.Timestamp("2026-11-01")


def synthetic_inputs():
    index = pd.date_range("2022-01-01", "2024-11-10", freq="D", name="date")
    rng = np.random.default_rng(0)
    season = 10 * np.cos(2 * np.pi * index.day_of_year / 365.25)
    targets = pd.DataFrame({"pm25": 25 + season + rng.normal(0, 3, len(index))}, index=index)
    targets["pm10"] = targets["pm25"] * 1.5
    exogenous = pd.DataFrame({name: rng.normal(5, 1, len(index)) for name in EXOGENOUS_COLUMNS}, index=index)
    return targets, exogenous


def trained_registry(targets, exogenous, models_dir):
    features = build_features(targets, exogenous, 1)
    labels = targets["pm25"].shift(-1)
    known = labels.notna() & features["pm25_lag0"].notna()
    model = make_candidate("random_forest", "pm25").fit(features[known], labels[known])
    joblib.dump(model, model_path(models_dir, "pm25_h1"))
    entry = {"method": "random_forest", "residual_q80": 5.0, "features": list(features.columns)}
    return {"daily": {"pm25_h1": entry}, "monthly": {}}, model, entry


def test_a_model_forecast_carries_parts_that_add_up_to_it(tmp_path):
    targets, exogenous = synthetic_inputs()
    registry, model, entry = trained_registry(targets, exogenous, tmp_path)
    as_of = pd.Timestamp("2024-11-11")
    forecast = build_forecast(targets, exogenous, registry, tmp_path, as_of, "2024-11-11T07:17:00+07:00")
    today = forecast["daily"][0]
    drivers = today["pm25_drivers"]
    assert list(drivers["parts"]) == ["recent", "modelled", "wind", "rain", "temperature", "fires", "calendar"]
    assert drivers["typical_days"] > 60
    model_value = model.predict(model_inputs(build_features(targets, exogenous, 1).loc[[as_of - pd.Timedelta(days=1)]], entry))[0]
    assert drivers["typical"] + sum(drivers["parts"].values()) == pytest.approx(model_value, abs=0.5)
    # Baseline slots and weather targets carry no drivers.
    assert "pm10_drivers" not in today and "pm25_drivers" not in forecast["daily"][1]


def test_a_failed_explanation_still_publishes_the_forecast(tmp_path, monkeypatch, caplog):
    targets, exogenous = synthetic_inputs()
    registry, _, _ = trained_registry(targets, exogenous, tmp_path)

    def broken(*args, **kwargs):
        raise ValueError("boom")

    monkeypatch.setattr("pm25.predict.drivers", broken)
    forecast = build_forecast(targets, exogenous, registry, tmp_path, pd.Timestamp("2024-11-11"), "now")
    assert forecast["daily"][0]["pm25"] is not None and "pm25_drivers" not in forecast["daily"][0]
    assert "No drivers for pm25_h1" in caplog.text
