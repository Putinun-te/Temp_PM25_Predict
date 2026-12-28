"""Check that the published outputs are fresh and trustworthy.

Runs after the daily forecast, on the saved data branch. A failed daily run,
stale station data, a failed quality gate, a model that has fallen behind
persistence, a missing hourly forecast, missing station forecasts or an Azure
SQL load that did not bring in today's runs each produce a problem, as does
published data that no longer matches the API's OpenAPI description. The
workflow turns problems into a GitHub issue, which emails the repository owner.
It comments again only when the set of problems changes, and fails the run only
when a problem is new (see `compare_reports`), so a known problem that lasts for
weeks, or one that clears, does not send a failed-run email.
"""

from __future__ import annotations

import hashlib
import re
from datetime import date, datetime, time, timedelta
from typing import Any

MAX_DATA_AGE_DAYS = 2
LARGE_FILE_BYTES = 45_000_000  # Below GitHub's 50 MB warning, so there is time to act (docs/data-size.md)
# Each hourly run should have published by these Bangkok times, with the last
# measured hour it uses. GitHub can start a run 40 minutes late and station
# hours can arrive late, so the deadlines leave about an hour and a half.
HOURLY_DEADLINES = ((time(20, 30), 16, "evening"), (time(14, 30), 9, "afternoon"))
MORNING_KNOWN_HOUR = 3
STATION_DAYS = ("today", "tomorrow", "day2", "day3", "day4", "day5", "day6")
# Numbers, dates and times that are not part of a name such as pm25_h2.
_NUMBER = re.compile(r"(?<![A-Za-z_\d])\d+(?:[.:\-T]\d+)*%?")
SIGNATURE_PREFIX = "<!-- health-signature: "
ACCURACY_PREFIX = "Live accuracy: "
REPORT_AUTHOR = "github-actions"  # The repository is public, so comments by anyone else are ignored
# Accuracy alerts sit near their thresholds and come and go from day to day, so one
# that was reported this recently is not new when it returns.
ACCURACY_MEMORY = timedelta(days=7)


def _size_problems(file_sizes: dict[str, int]) -> list[str]:
    """Files close to GitHub's limits: it warns above 50 MB and refuses a push with a file over 100 MB."""
    return [
        f"{name} is {size / 1e6:.0f} MB. GitHub warns above 50 MB and refuses a push with a file over "
        "100 MB, which would stop every run; split or shrink it (see docs/data-size.md)."
        for name, size in sorted(file_sizes.items())
        if size > LARGE_FILE_BYTES
    ]


def check_health(
    forecast: dict[str, Any] | None,
    quality: dict[str, Any] | None,
    accuracy: dict[str, Any] | None,
    today: date,
    hourly: dict[str, Any] | None = None,
    sql_load: dict[str, Any] | None = None,
    now: datetime | None = None,
    registry: dict[str, Any] | None = None,
    contract: str | None = None,
    file_sizes: dict[str, int] | None = None,
) -> list[str]:
    """Return a list of problems in plain English. An empty list means healthy.

    `now` is the Bangkok time of the check, which sets the hourly run that
    should have published by then. Without it only the morning run is expected.
    `contract` is the outcome of the OpenAPI check of the published data
    ("success", "failure" or None when it did not run). `file_sizes` maps each
    file on the data branch to its size in bytes.
    """
    problems: list[str] = []
    if forecast is None:
        problems.append("No forecast has been published (gold/forecast.json is missing).")
    else:
        issued = date.fromisoformat(forecast["as_of"])
        if issued < today:
            problems.append(
                f"No forecast was published today. The newest forecast is for {issued}, "
                "so the daily workflow probably failed."
            )
        latest = date.fromisoformat(forecast["latest_data_date"])
        # Yesterday is the newest day that can be complete.
        age = (today - latest).days - 1
        if age > MAX_DATA_AGE_DAYS:
            problems.append(
                f"Station data is {age} days old (newest complete day {latest}). "
                "OpenAQ or Air4Thai may be delayed."
            )
        problems.extend(_station_problems(forecast.get("station_forecasts") or []))
        problems.extend(_hourly_problems(hourly, today, now))
    problems.extend(_sql_problems(sql_load, today))
    problems.extend(_model_problems(registry))
    problems.extend(_size_problems(file_sizes or {}))
    if quality is None:
        problems.append("No data quality report found (silver/quality_report.json is missing).")
    elif not quality.get("passed", False):
        failed = [c["name"] for c in quality.get("checks", []) if not c["passed"] and c["severity"] == "error"]
        problems.append("Data quality checks failed: " + "; ".join(failed or ["see the report"]) + ".")
    if accuracy:
        problems.extend(f"{ACCURACY_PREFIX}{alert}." for alert in accuracy.get("alerts", []))
    if contract == "failure":
        problems.append(
            "The published data could not be downloaded, or no longer matches the OpenAPI description "
            "(/api/openapi.json), so clients built from it may break. See the OpenAPI step of the health check run."
        )
    return problems


def signature(problems: list[str]) -> str:
    """Return a short key for the kinds of problems, ignoring the numbers in them.

    A coverage that moves from 44 % to 47 % keeps the key; a new problem, a
    resolved one or another model name changes it.
    """
    return hashlib.sha256("\n".join(sorted(_kinds(problems))).encode()).hexdigest()[:12]


def _kinds(problems: list[str]) -> set[str]:
    return {_NUMBER.sub("#", problem) for problem in problems}


def compare_reports(problems: list[str], issue: dict[str, Any] | None, now: datetime) -> str:
    """Compare today's problems with the reports on the open issue: "same", "changed" or "new".

    `issue` is `gh issue view --json author,body,createdAt,comments`, or None when
    no issue is open. "new" fails the run. A pipeline problem is new when the last
    report did not have it; an accuracy problem also counts as known when any
    report of the last week had it. "changed" means the list differs from the last
    report without a new problem, such as when one clears.
    """
    entries = [issue, *issue.get("comments", [])] if issue else []
    reports = [
        (datetime.fromisoformat(entry["createdAt"]), _kinds(re.findall(r"^- (.+?)\s*$", entry["body"], re.MULTILINE)))
        for entry in entries
        if SIGNATURE_PREFIX in entry["body"]
        and (entry.get("author") or {}).get("login", "").removeprefix("app/") == REPORT_AUTHOR
    ]
    if not reports:
        return "new"
    reports.sort(key=lambda report: report[0])
    last = reports[-1][1]
    recent = set().union(*(kinds for reported, kinds in reports if now - reported <= ACCURACY_MEMORY))
    current = _kinds(problems)
    if any(kind not in recent or not kind.startswith(ACCURACY_PREFIX) for kind in current - last):
        return "new"
    return "same" if current == last else "changed"


def _station_problems(stations: list[dict[str, Any]]) -> list[str]:
    if not stations:
        return ["The forecast has no station forecasts, so the map has nothing to show."]
    missing = [day for day in STATION_DAYS if not any(day in station for station in stations)]
    if missing:
        return ["No station has a forecast for " + ", ".join(missing) + "."]
    return []


def expected_hourly_run(now: datetime | None) -> tuple[int, str]:
    """Return the last measured hour and name of the newest hourly run due by `now`."""
    if now is not None:
        for deadline, known_hour, name in HOURLY_DEADLINES:
            if now.time() >= deadline:
                return known_hour, name
    return MORNING_KNOWN_HOUR, "morning"


def _hourly_problems(hourly: dict[str, Any] | None, today: date, now: datetime | None = None) -> list[str]:
    if hourly is None:
        return ["No hourly forecast has been published today (gold/hourly_forecast.json is missing)."]
    issued = date.fromisoformat(hourly["as_of"])
    if issued < today:
        return [f"The hourly forecast is for {issued}, not today."]
    hours = hourly.get("hours") or []
    if not hours:
        return ["The hourly forecast has no hours."]
    if not any(hour.get("pm10") is not None for hour in hours):
        return ["The hourly forecast has no PM10 values."]
    known_hour, name = expected_hourly_run(now)
    through = datetime.fromisoformat(hourly["inputs_through"])
    if through.date() < today or through.hour < known_hour:
        return [
            f"The hourly forecast uses measurements through {hourly['inputs_through']}, but the {name} run "
            f"should have used them through {known_hour:02d}:00. Check the hourly update run."
        ]
    return []


def _model_problems(registry: dict[str, Any] | None) -> list[str]:
    """Daily models whose inputs differ from the newest promoted model of the same target.

    Every slot of one target is built from the same feature list (targets differ:
    only temperature and humidity get the weather-forecast error columns), so a
    model on another list was saved before a feature was added or removed. A
    retrain that judged it and kept it anyway ("kept: ...") already decided it
    still serves best; it reads its own list, so only unjudged models are reported.
    """
    by_target: dict[str, dict[str, dict]] = {}
    for slot, entry in (registry or {}).get("daily", {}).items():
        if "train_end" in entry:
            by_target.setdefault(slot.rsplit("_h", 1)[0], {})[slot] = entry
    stale = []
    for models in by_target.values():
        newest = max(models.values(), key=lambda entry: entry.get("promoted_at") or "")
        stale += [
            slot
            for slot, entry in models.items()
            if entry.get("features") != newest.get("features")
            and not str(entry.get("reason", "")).startswith("kept:")
        ]
    stale.sort()
    if not stale:
        return []
    return [
        "These daily models were trained on a different feature list from the newest one and are still "
        "published: " + ", ".join(stale) + ". Retrain them (run the daily forecast with retrain)."
    ]


def _sql_problems(sql_load: dict[str, Any] | None, today: date) -> list[str]:
    # No record means Azure SQL is not configured, which is allowed.
    if sql_load is None:
        return []
    loaded = date.fromisoformat(sql_load["loaded_at"][:10])
    if loaded < today:
        return [f"Azure SQL was last loaded on {loaded}, so Power BI shows old data. Check the load step of the daily run."]
    stale = [
        f"{table} ({newest or 'empty'})"
        for table, newest in sql_load.get("newest_as_of", {}).items()
        if newest is None or date.fromisoformat(newest) < today
    ]
    if stale:
        return ["Azure SQL does not have today's run in " + ", ".join(stale) + "."]
    return []


def render(problems: list[str], today: date) -> str:
    """Return a Markdown body for the alert issue or the job summary."""
    if not problems:
        return f"Pipeline healthy on {today}."
    lines = [f"Pipeline health check found {len(problems)} problem(s) on {today}:", ""]
    lines += [f"- {problem}" for problem in problems]
    lines += ["", f"{SIGNATURE_PREFIX}{signature(problems)} -->"]
    return "\n".join(lines) + "\n"
