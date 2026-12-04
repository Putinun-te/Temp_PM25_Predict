"""How the published daily forecasts did over a burning season.

Bangkok's PM2.5 season runs from about November to April. This reads every
daily forecast the pipeline published (data/gold/forecast_history.csv) and
the measured city daily values, and answers three questions:

1. For each lead time (0 = forecast for the same day, 1 = for tomorrow, ...),
   how many days over the standard did a forecast warn of, and how many
   warnings were false alarms? A forecast warns when its published chance of
   exceeding the standard is at least 50 %; rows published before the chance
   was recorded warn when the forecast itself is over the standard.
2. For each day over the standard, how many days ahead did the warning start
   and hold? `warned_from` is the longest lead from which every forecast for
   that day, down to the same-day forecast, warned; -1 when the same-day
   forecast missed it.
3. Which forecasts for tomorrow missed most, and which groups of inputs they
   leaned on (the published drivers), split into forecasts that were too low
   and too high.

    python experiments/season_summary.py [--start 2026-11-01] [--end 2027-04-30]
        [--target pm25] [--misses 10] [--out out/season_days.csv]

Reads PM25_DATA_DIR (default data/). Run it after the season, around May 2027.
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

import pandas as pd

from pm25.evaluate import STANDARDS
from pm25.explain import GROUPS
from pm25.layers import DAILY_FILENAME, GOLD, SILVER

WARN_CHANCE = 0.5
MAX_LEAD = 6


def scored_forecasts(history: pd.DataFrame, measured: pd.Series, target: str, start, end) -> pd.DataFrame:
    """One row per published daily forecast for a measured day in the season, with its lead and outcome."""
    rows = history[(history["kind"] == "daily") & (history["target"] == target)].copy()
    rows["as_of"] = pd.to_datetime(rows["as_of"])
    rows["period"] = pd.to_datetime(rows["period"])
    rows = rows[(rows["period"] >= pd.Timestamp(start)) & (rows["period"] <= pd.Timestamp(end))]
    rows["lead"] = (rows["period"] - rows["as_of"]).dt.days
    rows = rows[rows["lead"].between(0, MAX_LEAD)]
    # A rerun of a day replaces its rows; keep the last one published.
    rows = rows.drop_duplicates(["as_of", "period"], keep="last")
    for column in ("value", "p_above_standard"):
        rows[column] = pd.to_numeric(rows.get(column), errors="coerce")
    rows["actual"] = rows["period"].map(measured)
    rows = rows.dropna(subset=["value", "actual"])
    standard = STANDARDS[target]
    chance = rows["p_above_standard"]
    rows["warned"] = (chance >= WARN_CHANCE).where(chance.notna(), rows["value"] > standard).astype(bool)
    rows["exceeded"] = rows["actual"] > standard
    rows["error"] = rows["value"] - rows["actual"]
    return rows.sort_values(["period", "lead"]).reset_index(drop=True)


def by_lead(rows: pd.DataFrame) -> pd.DataFrame:
    """Hits, misses and false alarms of the warning at each lead."""
    table = []
    for lead, group in rows.groupby("lead"):
        exceeded, warned = group["exceeded"], group["warned"]
        caught = int((exceeded & warned).sum())
        table.append(
            {
                "lead": int(lead),
                "days": len(group),
                "over_standard": int(exceeded.sum()),
                "caught": caught,
                "missed": int((exceeded & ~warned).sum()),
                "false_alarms": int((~exceeded & warned).sum()),
                "hit_rate": caught / exceeded.sum() if exceeded.any() else float("nan"),
                "warnings_right": caught / warned.sum() if warned.any() else float("nan"),
                "mae": group["error"].abs().mean(),
            }
        )
    return pd.DataFrame(table)


def exceedance_days(rows: pd.DataFrame) -> pd.DataFrame:
    """Each day over the standard and the longest lead from which every forecast for it warned."""
    table = []
    for period, group in rows[rows["exceeded"]].groupby("period"):
        warned = dict(zip(group["lead"], group["warned"]))
        warned_from = -1
        for lead in range(MAX_LEAD + 1):
            if not warned.get(lead, False):
                break
            warned_from = lead
        table.append(
            {
                "date": period.date(),
                "actual": group["actual"].iloc[0],
                "warned_from": warned_from,
                "leads_warned": "".join(str(lead) for lead in sorted(warned) if warned[lead]),
                "leads_published": len(warned),
            }
        )
    return pd.DataFrame(table, columns=["date", "actual", "warned_from", "leads_warned", "leads_published"])


def parts_of(drivers) -> dict[str, float]:
    if not isinstance(drivers, str) or not drivers.strip():
        return {}
    return json.loads(drivers).get("parts", {})


def biggest_misses(rows: pd.DataFrame, count: int, lead: int = 1) -> pd.DataFrame:
    """The forecasts at this lead furthest from what was measured, with the parts they published."""
    misses = rows[rows["lead"] == lead].copy()
    misses = misses.loc[misses["error"].abs().sort_values(ascending=False).index[:count]]
    parts = pd.DataFrame([parts_of(d) for d in misses.get("drivers", pd.Series([None] * len(misses)))], index=misses.index)
    parts = parts.reindex(columns=[name for name in GROUPS if name in parts.columns])
    out = misses.reindex(columns=["period", "value", "actual", "error", "method"]).rename(columns={"period": "date"})
    out["date"] = out["date"].dt.date
    return pd.concat([out, parts], axis=1).reset_index(drop=True)


def mean_parts(misses: pd.DataFrame, every: pd.DataFrame) -> pd.DataFrame:
    """Average part of each group over the misses that were too low, too high, and over every forecast.

    Only forecasts that published drivers count. Comparing a row with `all`
    shows which groups the bad forecasts leaned on more than usual.
    """
    groups = [name for name in GROUPS if name in every.columns]
    if not groups:
        return pd.DataFrame()
    misses = misses.reindex(columns=["error", *groups]).dropna(subset=groups, how="all")
    every = every.reindex(columns=["error", *groups]).dropna(subset=groups, how="all")
    side = misses["error"].map(lambda e: "too_low" if e < 0 else "too_high")
    table = pd.concat([misses.groupby(side)[groups].mean(), every[groups].mean().to_frame("all").T])
    table.insert(0, "forecasts", [*side.value_counts().reindex(table.index[:-1]), len(every)])
    return table


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--start", default="2026-11-01")
    parser.add_argument("--end", default="2027-04-30")
    parser.add_argument("--target", choices=sorted(STANDARDS), default="pm25")
    parser.add_argument("--misses", type=int, default=10, help="How many of the worst forecasts for tomorrow to list")
    parser.add_argument("--out", type=Path, help="Also write every scored forecast to this CSV")
    args = parser.parse_args()
    data = Path(os.environ.get("PM25_DATA_DIR", "data"))
    daily = pd.read_csv(data / SILVER / DAILY_FILENAME, parse_dates=["date"]).set_index("date")
    history = pd.read_csv(data / GOLD / "forecast_history.csv")
    rows = scored_forecasts(history, daily[args.target].dropna(), args.target, args.start, args.end)
    if args.out:
        rows.to_csv(args.out, index=False)
    if rows.empty:
        print("No published forecast for a measured day in this season yet.")
        return
    standard = STANDARDS[args.target]
    print(f"{args.target} forecasts for {rows['period'].min().date()} to {rows['period'].max().date()}, standard {standard} µg/m³")
    print(f"A forecast warns when its chance of exceeding the standard is at least {WARN_CHANCE:.0%}.\n")
    print(by_lead(rows).round(2).to_string(index=False))
    days = exceedance_days(rows)
    print(f"\nDays over the standard: {len(days)}")
    if not days.empty:
        print(days.to_string(index=False))
        held = days["warned_from"]
        print(f"\nWarned on the day: {(held >= 0).sum()}, a day ahead or more: {(held >= 1).sum()}, 3 days ahead or more: {(held >= 3).sum()}")
    misses = biggest_misses(rows, args.misses)
    print(f"\nWorst {len(misses)} forecasts for tomorrow, with the parts they published:")
    print(misses.round(1).to_string(index=False))
    summary = mean_parts(misses, biggest_misses(rows, len(rows)))
    if not summary.empty:
        print("\nMean part of each group (µg/m³) in those misses, against every forecast for tomorrow with drivers:")
        print(summary.round(2).to_string())


if __name__ == "__main__":
    main()
