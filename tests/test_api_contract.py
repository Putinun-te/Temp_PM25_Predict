"""The pipeline's JSON outputs match the API's OpenAPI description.

api/openapi.json is a copy of the description the API serves (its TypeScript
tests keep the copy in step). Checking the outputs here catches a change that
would break API clients in the pull request, before the data branch changes.
"""

import json
from pathlib import Path

import pandas as pd
import pytest
from jsonschema import Draft202012Validator

from pm25.features import EXOGENOUS_COLUMNS, TARGETS
from pm25.hourly import forecast_hourly
from pm25.hourly import merge_pm10 as merge_hourly_pm10
from pm25.ingest import OpenAQSensor
from pm25.monitor import summarize
from pm25.predict import build_forecast
from pm25.station_model import forecast_stations, merge_pm10
from pm25.stations import station_days

SPEC = json.loads((Path(__file__).parents[1] / "api" / "openapi.json").read_text(encoding="utf-8"))
AS_OF = pd.Timestamp("2026-11-13")
NOW = "2026-11-13T07:17:00+07:00"


def errors(schema: str, document: object) -> list[str]:
    validator = Draft202012Validator(
        {"$ref": f"#/components/schemas/{schema}", "components": SPEC["components"]}
    )
    return [f"{'/'.join(map(str, error.absolute_path))}: {error.message}" for error in validator.iter_errors(document)]


def city_inputs():
    index = pd.date_range("2024-01-01", AS_OF - pd.Timedelta(days=1), freq="D", name="date")
    targets = pd.DataFrame({"pm25": 20.0, "pm10": 30.0}, index=index)
    exogenous = pd.DataFrame({name: 1.0 for name in EXOGENOUS_COLUMNS}, index=index)
    return targets, exogenous


def registry():
    return {
        "daily": {f"{t}_h{h}": {"method": "persistence", "residual_q80": 5.0} for t in TARGETS for h in range(1, 8)},
        "monthly": {f"{t}_m{m}": {"method": "climatology", "residual_q80": 4.0} for t in TARGETS for m in (2, 3, 4)},
    }


def station_forecast(target: str, locations: list[int]):
    targets, exogenous = city_inputs()
    stations = pd.DataFrame({location: 20.0 + i for i, location in enumerate(locations)}, index=targets.index)
    entries = {f"{target}_h{h}": {"method": "persistence", "residual_q80": 5.0} for h in range(1, 8)}
    return forecast_stations(stations, targets, exogenous, entries, Path("unused"), AS_OF, {}, target)


def test_forecast_document_matches_the_description(tmp_path):
    targets, exogenous = city_inputs()
    forecast = build_forecast(targets, exogenous, registry(), tmp_path, AS_OF, NOW)
    forecast["station_forecasts"] = merge_pm10(station_forecast("pm25", [701, 906]), station_forecast("pm10", [906]))
    assert errors("Forecast", forecast) == []
    assert "pm10" in forecast["station_forecasts"][1]["today"]


def test_a_forecast_with_drivers_matches_the_description():
    day = {"date": "2026-11-13", "label": "today", "horizon_days": 1, "pm25": 30.1,
           "pm25_drivers": {"typical": 27.5, "typical_days": 60, "parts": {"recent": 1.0, "wind": -0.3, "rain": 1.9}}}
    document = {"as_of": "2026-11-13", "latest_data_date": "2026-11-12", "daily": [day], "monthly": [], "station_forecasts": []}
    assert errors("Forecast", document) == []
    day["pm25_drivers"] = {"typical": 27.5, "parts": {"recent": "high"}}
    assert errors("Forecast", document) != []


def test_a_station_with_pm10_but_no_pm25_day_still_matches():
    # merge_pm10 can add a day the PM2.5 forecast lacks.
    merged = merge_pm10([{"location_id": 906}], [{"location_id": 906, "today": {"pm10": 44.0}}])
    assert errors("Forecast", {
        "as_of": "2026-11-13", "latest_data_date": "2026-11-12", "daily": [], "monthly": [], "station_forecasts": merged,
    }) == []


def hourly_entry(with_chances: bool) -> dict:
    # A baseline entry needs no saved model; the document has the same shape either way.
    entry = {"method": "same_hour", "residual_q80": {"today": 5.0, "tomorrow": 6.0}}
    if with_chances:
        spec = {"thresholds": [25.0, 37.5], "edges": [20.0], "quantiles": [[-2.0, 0.0, 2.0], [-10.0, 0.0, 10.0]]}
        entry["exceedance"] = {"today": spec}
    return entry


def test_hourly_document_matches_the_description(tmp_path):
    index = pd.date_range("2026-11-01", AS_OF + pd.Timedelta(hours=3), freq="h")
    pm25 = pd.Series(20.0, index=index, name="pm25")
    document = forecast_hourly(pm25, pd.DataFrame(), hourly_entry(True), tmp_path, AS_OF, NOW)
    pm10 = forecast_hourly(pm25 * 1.5, pd.DataFrame(), hourly_entry(False), tmp_path, AS_OF, NOW, target="pm10")
    merged = merge_hourly_pm10(document, pm10)
    assert errors("Hourly", merged) == []
    # Both kinds of hour are checked: with chances (today) and without (tomorrow).
    assert merged["hours"][0]["p_above"] and merged["hours"][-1]["p_above"] is None
    assert merged["hours"][0]["pm10"] is not None and merged["measured"][0]["pm10"] is not None


def test_accuracy_summary_matches_the_description():
    days = pd.date_range("2026-10-01", periods=40, freq="D")
    scored = pd.DataFrame(
        {
            "as_of": [(d - pd.Timedelta(days=1)).date().isoformat() for d in days],
            "period": [d.date().isoformat() for d in days],
            "label": "tomorrow",
            "target": "pm25",
            "source": "forecast",
            "method": "random_forest",
            "forecast": 20.0,
            "low": 15.0,
            "high": 25.0,
            "actual": 21.0,
            "persistence": 22.0,
            "abs_error": 1.0,
            "persistence_abs_error": 1.0,
            "in_range": True,
        }
    )
    assert errors("Accuracy", summarize(scored, NOW)) == []


def test_station_days_match_the_description():
    start = pd.Timestamp("2026-11-12", tz="Asia/Bangkok").tz_convert("UTC")
    openaq = pd.DataFrame(
        {"time": pd.date_range(start, periods=24, freq="h"), "sensor_id": 1, "parameter": "pm25", "value": 20.0}
    )
    stations = station_days(openaq, AS_OF, NOW, (OpenAQSensor(1, "pm25", 5545),), days=2)
    assert errors("Stations", stations) == []


@pytest.mark.parametrize(
    ("schema", "document"),
    [
        ("Forecast", {"as_of": "2026-11-13"}),
        ("Stations", {"dates": ["13 Nov"], "stations": []}),
        ("Hourly", {"as_of": "2026-11-13", "inputs_through": "2026-11-13T03:00", "hours": [{"time": "2026-11-13T04:00"}]}),
    ],
)
def test_a_broken_document_is_caught(schema, document):
    assert errors(schema, document) != []
