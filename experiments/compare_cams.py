"""Our published PM2.5 forecasts for today and tomorrow against CAMS for the same days.

CAMS is the European global air quality forecast; Open-Meteo serves it for
Bangkok, and the daily run has archived each morning's CAMS forecast since
14 November 2026 (pm25.cams). Both forecasts are issued in the morning and
scored against the same measured city daily median.

CAMS is a coarse global model, so it can be biased for Bangkok. Besides the raw
CAMS value, the table scores CAMS with its own mean error removed, using only
days already measured when that forecast was issued, which is what a user of
CAMS could have done. One caution in CAMS's favour: today's CAMS mean includes
the hours from midnight to 07:00, which it saw as a short forecast or analysis.

The `mix` is the plain average of our forecast and the corrected CAMS one. It was
fixed on 21 December 2026 after a look at the days to 20 December, so only later
days are a fair test: the last table starts at MIX_FIXED.

    python experiments/compare_cams.py [--out out/cams_days.csv]

Reads PM25_DATA_DIR (default data/). Wait for about 60 days with both
forecasts and a measurement before drawing conclusions.
"""

from __future__ import annotations

import argparse
import os
from pathlib import Path

import pandas as pd

from pm25.cams import load_archive
from pm25.features import TIMEZONE
from pm25.layers import BRONZE, DAILY_FILENAME, GOLD, SILVER

LABELS = {1: "today", 2: "tomorrow"}
MIX_SHARE = 0.5
# First day whose forecasts were all issued after the mix was chosen.
MIX_FIXED = pd.Timestamp("2026-12-23")


def matched_days(archive: pd.DataFrame, history: pd.DataFrame, measured: pd.Series) -> pd.DataFrame:
    """One row per target day and label with both forecasts, a measurement and persistence."""
    cams = archive.assign(
        date=archive["time"].dt.tz_convert(TIMEZONE).dt.tz_localize(None).dt.normalize(),
        label=archive["horizon_days"].map(LABELS),
    ).dropna(subset=["label"])
    ours = history[(history["kind"] == "daily") & (history["target"] == "pm25") & history["label"].isin(LABELS.values())]
    # The last row for a day is the one the live scores use.
    ours = ours.assign(date=pd.to_datetime(ours["period"])).drop_duplicates(["date", "label"], keep="last")
    rows = cams[["date", "label", "horizon_days", "cams_pm25"]].merge(
        ours[["date", "label", "value", "method"]].rename(columns={"value": "ours"}), on=["date", "label"]
    )
    rows["actual"] = rows["date"].map(measured)
    rows["persistence"] = [measured.get(day - pd.Timedelta(days=h)) for day, h in zip(rows["date"], rows["horizon_days"])]
    rows = rows.dropna(subset=["ours", "cams_pm25", "actual"]).sort_values(["label", "date"]).reset_index(drop=True)
    # CAMS's mean error over the days measured before this forecast was issued (the
    # issue day is `horizon_days - 1` before the target day, its data ends the day before).
    debiased = []
    for _, row in rows.iterrows():
        issued = row["date"] - pd.Timedelta(days=int(row["horizon_days"]) - 1)
        known = rows[(rows["label"] == row["label"]) & (rows["date"] < issued)]
        bias = (known["cams_pm25"] - known["actual"]).mean() if len(known) >= 7 else float("nan")
        debiased.append(row["cams_pm25"] - bias)
    rows["cams_debiased"] = debiased
    rows["mix"] = (1 - MIX_SHARE) * rows["ours"] + MIX_SHARE * rows["cams_debiased"]
    return rows


def summary(rows: pd.DataFrame) -> pd.DataFrame:
    table = []
    for label, group in rows.groupby("label", sort=False):
        error = {name: (group[name] - group["actual"]).abs() for name in ("ours", "cams_pm25", "cams_debiased", "persistence")}
        both = group["cams_debiased"].notna()
        table.append(
            {
                "label": label,
                "days": len(group),
                "ours_mae": error["ours"].mean(),
                "cams_mae": error["cams_pm25"].mean(),
                "cams_bias": (group["cams_pm25"] - group["actual"]).mean(),
                "debiased_days": int(both.sum()),
                "ours_mae_same_days": error["ours"][both].mean(),
                "cams_debiased_mae": error["cams_debiased"][both].mean(),
                "persistence_mae": error["persistence"].mean(),
                "ours_closer_share": (error["ours"] < error["cams_pm25"]).mean(),
            }
        )
    return pd.DataFrame(table)


def mix_summary(rows: pd.DataFrame) -> pd.DataFrame:
    """MAE of the mix and what it has to beat, on the days that have all of them."""
    table = []
    for label, group in rows.dropna(subset=["mix", "persistence"]).groupby("label", sort=False):
        error = {name: (group[name] - group["actual"]).abs() for name in ("mix", "ours", "cams_debiased", "persistence")}
        table.append(
            {"label": label, "days": len(group)}
            | {f"{name}_mae": values.mean() for name, values in error.items()}
            | {"mix_closer_share": (error["mix"] < error["ours"]).mean()}
        )
    return pd.DataFrame(table)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", type=Path, help="Also write the matched days to this CSV")
    args = parser.parse_args()
    data = Path(os.environ.get("PM25_DATA_DIR", "data"))
    silver = pd.read_csv(data / SILVER / DAILY_FILENAME, parse_dates=["date"]).set_index("date")["pm25"].dropna()
    history = pd.read_csv(data / GOLD / "forecast_history.csv")
    rows = matched_days(load_archive(data / BRONZE), history, silver)
    if args.out:
        rows.to_csv(args.out, index=False)
    if rows.empty:
        print("No day has both forecasts and a measurement yet.")
        return
    print(f"Days {rows['date'].min().date()} to {rows['date'].max().date()}, PM2.5 in µg/m³\n")
    print(summary(rows).round(2).to_string(index=False))
    for title, part in (
        ("before the mix was fixed (it was chosen on these days)", rows[rows["date"] < MIX_FIXED]),
        ("since the mix was fixed (the fair test)", rows[rows["date"] >= MIX_FIXED]),
    ):
        table = mix_summary(part)
        print(f"\nHalf ours, half corrected CAMS, {title}:")
        print("No scored day yet." if table.empty else table.round(2).to_string(index=False))


if __name__ == "__main__":
    main()
