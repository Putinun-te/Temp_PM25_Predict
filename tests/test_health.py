from datetime import date, datetime, timedelta, timezone

from pm25.health import SIGNATURE_PREFIX, check_health, compare_reports, render, signature

TODAY = date(2026, 11, 13)
DAYS = ("today", "tomorrow", "day2", "day3", "day4", "day5", "day6")
FORECAST = {
    "as_of": "2026-11-13",
    "latest_data_date": "2026-11-12",
    "station_forecasts": [{"location_id": 1, **{day: {"pm25": 20.0} for day in DAYS}}],
}
QUALITY = {"passed": True, "checks": []}
HOURLY = {"as_of": "2026-11-13", "inputs_through": "2026-11-13T03:00", "hours": [{"time": "2026-11-13T10:00", "pm25": 18.0, "pm10": 30.0}]}


def test_fresh_outputs_are_healthy():
    assert check_health(FORECAST, QUALITY, {"alerts": []}, TODAY, HOURLY) == []
    assert render([], TODAY) == "Pipeline healthy on 2026-11-13."


def test_missing_daily_run_is_reported():
    problems = check_health({**FORECAST, "as_of": "2026-11-12"}, QUALITY, None, TODAY, HOURLY)
    assert len(problems) == 1 and "No forecast was published today" in problems[0]


def test_data_older_than_two_days_is_reported():
    assert check_health({**FORECAST, "latest_data_date": "2026-11-10"}, QUALITY, None, TODAY, HOURLY) == []
    problems = check_health({**FORECAST, "latest_data_date": "2026-11-09"}, QUALITY, None, TODAY, HOURLY)
    assert problems == [
        "Station data is 3 days old (newest complete day 2026-11-09). OpenAQ or Air4Thai may be delayed."
    ]


def test_failed_quality_gate_and_accuracy_alerts_are_reported():
    quality = {
        "passed": False,
        "checks": [
            {"name": "OpenAQ has no duplicate rows", "passed": False, "severity": "error"},
            {"name": "a warning", "passed": False, "severity": "warning"},
        ],
    }
    problems = check_health(None, quality, {"alerts": ["pm25 tomorrow: worse"]}, TODAY)
    assert problems[0].startswith("No forecast has been published")
    assert problems[1] == "Data quality checks failed: OpenAQ has no duplicate rows."
    assert problems[2] == "Live accuracy: pm25 tomorrow: worse."
    assert render(problems, TODAY).startswith("Pipeline health check found 3 problem(s)")


def test_missing_station_days_are_reported():
    assert check_health({**FORECAST, "station_forecasts": []}, QUALITY, None, TODAY, HOURLY) == [
        "The forecast has no station forecasts, so the map has nothing to show."
    ]
    short = [{"location_id": 1, "today": {"pm25": 20.0}, "tomorrow": {"pm25": 21.0}}]
    problems = check_health({**FORECAST, "station_forecasts": short}, QUALITY, None, TODAY, HOURLY)
    assert problems == ["No station has a forecast for day2, day3, day4, day5, day6."]


def test_missing_or_stale_hourly_forecast_is_reported():
    assert check_health(FORECAST, QUALITY, None, TODAY, None) == [
        "No hourly forecast has been published today (gold/hourly_forecast.json is missing)."
    ]
    assert check_health(FORECAST, QUALITY, None, TODAY, {**HOURLY, "as_of": "2026-11-12"}) == [
        "The hourly forecast is for 2026-11-12, not today."
    ]
    assert check_health(FORECAST, QUALITY, None, TODAY, {**HOURLY, "hours": []}) == ["The hourly forecast has no hours."]
    no_pm10 = {**HOURLY, "hours": [{"time": "2026-11-13T10:00", "pm25": 18.0}]}
    assert check_health(FORECAST, QUALITY, None, TODAY, no_pm10) == ["The hourly forecast has no PM10 values."]


def test_azure_sql_load_must_hold_today_runs():
    fresh = {
        "loaded_at": "2026-11-13T07:50:00+07:00",
        "newest_as_of": {"gold.forecast_history": "2026-11-13", "gold.hourly_forecast_history": "2026-11-13"},
    }
    assert check_health(FORECAST, QUALITY, None, TODAY, HOURLY, fresh) == []
    old = {**fresh, "loaded_at": "2026-11-12T07:50:00+07:00"}
    assert check_health(FORECAST, QUALITY, None, TODAY, HOURLY, old) == [
        "Azure SQL was last loaded on 2026-11-12, so Power BI shows old data. Check the load step of the daily run."
    ]
    missing = {**fresh, "newest_as_of": {"gold.forecast_history": "2026-11-13", "gold.hourly_forecast_history": None}}
    assert check_health(FORECAST, QUALITY, None, TODAY, HOURLY, missing) == [
        "Azure SQL does not have today's run in gold.hourly_forecast_history (empty)."
    ]


def test_each_hourly_run_must_publish_by_its_deadline():
    morning = check_health(FORECAST, QUALITY, None, TODAY, HOURLY, now=datetime(2026, 11, 13, 10, 37))
    assert morning == []
    afternoon = check_health(FORECAST, QUALITY, None, TODAY, HOURLY, now=datetime(2026, 11, 13, 14, 37))
    assert afternoon == [
        "The hourly forecast uses measurements through 2026-11-13T03:00, but the afternoon run "
        "should have used them through 09:00. Check the hourly update run."
    ]
    evening = {**HOURLY, "inputs_through": "2026-11-13T16:00"}
    assert check_health(FORECAST, QUALITY, None, TODAY, evening, now=datetime(2026, 11, 13, 20, 37)) == []
    late = {**HOURLY, "inputs_through": "2026-11-13T09:00"}
    assert "evening run" in check_health(FORECAST, QUALITY, None, TODAY, late, now=datetime(2026, 11, 13, 20, 37))[0]


def test_models_on_an_older_feature_list_are_reported():
    new = {"method": "random_forest", "train_end": "2026-11-19", "promoted_at": "2026-11-20T17:00", "features": ["a", "nwp"]}
    registry = {
        "daily": {
            "pm25_h1": new,
            "pm25_h2": {**new, "promoted_at": "2026-11-11T06:00", "features": None},
            "temp_c_h1": new,
            "temp_c_h2": {**new, "promoted_at": "2026-11-13T06:00", "features": ["a"]},
            # Judged by the newest retrain and kept: it reads its own list.
            "temp_c_h3": {**new, "promoted_at": "2026-11-13T06:00", "features": ["a"], "reason": "kept: candidate does not beat baseline mean7"},
            # Another target may use another list.
            "pm10_h1": {**new, "promoted_at": "2026-11-13T06:00", "features": ["a"]},
            "pm10_h5": {"method": "mean7", "reason": "baseline used"},
        }
    }
    problems = check_health(FORECAST, QUALITY, None, TODAY, HOURLY, registry=registry)
    assert len(problems) == 1 and "pm25_h2, temp_c_h2." in problems[0]
    registry["daily"] = {"pm25_h1": new, "pm25_h2": {**new, "promoted_at": "2026-11-12T06:00"}}
    assert check_health(FORECAST, QUALITY, None, TODAY, HOURLY, registry=registry) == []


def test_failed_openapi_check_is_reported():
    assert check_health(FORECAST, QUALITY, None, TODAY, HOURLY, contract="success") == []
    assert check_health(FORECAST, QUALITY, None, TODAY, HOURLY, contract="skipped") == []
    problems = check_health(FORECAST, QUALITY, None, TODAY, HOURLY, contract="failure")
    assert len(problems) == 1 and "OpenAPI description" in problems[0]


def test_signature_ignores_numbers_but_not_names():
    def coverage(held, days):
        return f"Live accuracy: temp_c tomorrow: the 80 % range held only {held}% of outcomes over the last 30 days ({days} days scored, chance p=0.00{days % 9})."

    assert signature([coverage(44, 16)]) == signature([coverage(47, 17)])
    assert signature([coverage(44, 16)]) != signature([coverage(44, 16), "The hourly forecast has no hours."])
    old = "No forecast was published today. The newest forecast is for 2026-11-12, so the daily workflow probably failed."
    assert signature([old]) == signature([old.replace("2026-11-12", "2026-11-13")])
    stale = "These daily models were trained on a different feature list from the newest one and are still published: {}."
    assert signature([stale.format("pm25_h2")]) != signature([stale.format("pm25_h3")])
    assert signature(["a", "b"]) == signature(["b", "a"])


def test_render_carries_the_signature():
    problems = ["The hourly forecast has no hours."]
    assert render(problems, TODAY).rstrip().endswith(f"{SIGNATURE_PREFIX}{signature(problems)} -->")
    assert SIGNATURE_PREFIX not in render([], TODAY)


def test_a_file_near_githubs_size_limit_is_reported():
    from pm25.health import _size_problems

    problems = _size_problems({"data/bronze/openaq_hourly.csv": 46_200_000, "models/temp_c_h4.joblib": 7_700_000})
    assert len(problems) == 1
    assert problems[0].startswith("data/bronze/openaq_hourly.csv is 46 MB.")
    # The size is a number, so a growing file does not count as a new problem.
    assert signature(problems) == signature(_size_problems({"data/bronze/openaq_hourly.csv": 48_900_000}))


def test_file_sizes_are_named_from_the_branch_root(tmp_path):
    from pm25.__main__ import _file_sizes

    (tmp_path / "data" / "bronze").mkdir(parents=True)
    (tmp_path / "data" / "bronze" / "a.csv").write_text("12345")
    assert _file_sizes(tmp_path / "data", tmp_path / "missing") == {"data/bronze/a.csv": 5}


NOW = datetime(2026, 12, 19, 3, 40, tzinfo=timezone.utc)
PM = "Live accuracy: pm25 tomorrow: the 80 % range held only {}% of outcomes over the last 30 days."
TEMP = "Live accuracy: temp_c day5: the 80 % range held only 64% of outcomes over the last 30 days."
PIPELINE = "The hourly forecast has no hours."


def _report(days_ago, problems, login="github-actions"):
    created = (NOW - timedelta(days=days_ago)).strftime("%Y-%m-%dT%H:%M:%SZ")
    return {"author": {"login": login}, "createdAt": created, "body": render(problems, TODAY)}


def _issue(*reports):
    return {**reports[0], "comments": list(reports[1:])}


def test_pipeline_problems_without_an_open_issue_are_new():
    assert compare_reports([PIPELINE], None) == "new"
    assert compare_reports([PIPELINE, TEMP], None) == "new"


def test_accuracy_alerts_never_fail_the_run():
    assert compare_reports([TEMP], None) == "changed"
    issue = _issue(_report(9, [PM.format(63)]))
    assert compare_reports([PM.format(63), TEMP], issue) == "changed"
    assert compare_reports([TEMP], _issue(_report(1, [PIPELINE]))) == "changed"


def test_the_accuracy_alerts_of_check_health_are_recognised():
    alert = "pm25 tomorrow: the 80 % range held only 63% of outcomes over the last 30 days"
    problems = check_health(FORECAST, QUALITY, {"alerts": [alert]}, TODAY, HOURLY)
    assert len(problems) == 1 and compare_reports(problems, None) == "changed"
    stale = check_health({**FORECAST, "as_of": "2026-11-12"}, QUALITY, {"alerts": [alert]}, TODAY, HOURLY)
    assert compare_reports(stale, None) == "new"


def test_a_cleared_problem_is_a_change_but_not_new():
    issue = _issue(_report(1, [PM.format(63), TEMP]))
    assert compare_reports([PM.format(60), TEMP], issue) == "same"
    assert compare_reports([PM.format(60)], issue) == "changed"


def test_a_returning_pipeline_problem_is_always_new():
    issue = _issue(_report(2, [PM.format(63), PIPELINE]), _report(1, [PM.format(63)]))
    assert compare_reports([PM.format(63), PIPELINE], issue) == "new"
    assert compare_reports([PM.format(63), PIPELINE], _issue(_report(1, [PIPELINE, PM.format(1)]))) == "same"


def test_comments_by_other_people_are_ignored():
    issue = _issue(_report(2, [PM.format(63)], "app/github-actions"), _report(1, [PM.format(63), PIPELINE], "someone"))
    assert compare_reports([PM.format(63), PIPELINE], issue) == "new"
    assert compare_reports([PM.format(63)], issue) == "same"
