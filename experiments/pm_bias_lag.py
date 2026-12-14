"""Would a faster or guarded PM bias correction cope better when the season turns?

November 2026 ran cleaner than any season on record, so the corrected PM slots
learned to lower their forecasts. From 7 December the air turned dirty within
days, and the correction, half the mean error of the last 30 scored days, kept
pushing the forecasts down while they were already too low. This scores the
published method of each PM slot with the current rule and with five others,
each origin using only errors measured by then:

    none       no correction
    half_30    the current rule
    half_14    half the mean error of the last 14 days
    half_7     half the mean error of the last 7 days
    guard      the current rule, but nothing when the 30-day and 7-day means disagree in sign
    min_agree  half the smaller of the 30-day and 7-day means when they agree in sign, else nothing

MAE is reported over all folds, the newest year, the start of the burning
season (target days 15 November to 15 January) and forecasts made from
7 December 2026, with each variant's median change against the current rule.

    python experiments/pm_bias_lag.py --cache out/pm_bias_predictions.csv \
        --registry <copy of the data branch>/models/registry.json

The cache is the walk-forward forecasts written by pm_bias_correction.py; run
that first with the same --cache on data up to the day to judge.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from pm25.predict import DAILY_LABELS
from pm_bias_correction import correction

TURN = "2026-12-07"
VARIANTS = ["none", "half_30", "half_14", "half_7", "guard", "min_agree"]


def variant_correction(actual: pd.Series, predicted: pd.Series, horizon: int, variant: str) -> pd.Series:
    def mean(days: int) -> pd.Series:
        return correction(actual, predicted, horizon, days, 1.0)

    if variant == "none":
        return pd.Series(0.0, index=predicted.index)
    if variant.startswith("half_"):
        return 0.5 * mean(int(variant.removeprefix("half_")))
    long, short = mean(30), mean(7)
    agree = np.sign(long) == np.sign(short)
    if variant == "guard":
        return 0.5 * long.where(agree, 0.0)
    if variant == "min_agree":
        smaller = long.where(long.abs() < short.abs(), short)
        return 0.5 * smaller.where(agree, 0.0)
    raise ValueError(variant)


def score(cache: pd.DataFrame, registry: dict) -> pd.DataFrame:
    rows = []
    for slot, entry in registry.items():
        target, horizon = slot.rsplit("_h", 1)
        horizon = int(horizon)
        if target not in ("pm25", "pm10"):
            continue
        frame = cache[(cache.target == target) & (cache.horizon == horizon)].set_index("origin").sort_index()
        method = entry["method"]
        if method not in frame:
            continue
        frame = frame[["actual", method]].dropna()
        actual, predicted = frame["actual"], frame[method]
        target_day = frame.index + pd.Timedelta(days=horizon)
        parts = {
            "all": np.ones(len(frame), bool),
            "newest_year": frame.index > frame.index.max() - pd.Timedelta(days=365),
            "onset": ((target_day.month == 11) & (target_day.day >= 15))
            | (target_day.month == 12)
            | ((target_day.month == 1) & (target_day.day <= 15)),
            "since_turn": frame.index >= pd.Timestamp(TURN),
        }
        for variant in VARIANTS:
            error = (actual - predicted - variant_correction(actual, predicted, horizon, variant)).abs()
            row = {"slot": f"{target} {DAILY_LABELS[horizon]}", "method": method,
                   "corrected": bool(entry.get("bias_correction")), "variant": variant}
            row.update({name: error[mask].mean() for name, mask in parts.items()})
            row["n_since_turn"] = int(parts["since_turn"].sum())
            rows.append(row)
    return pd.DataFrame(rows)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--cache", type=Path, default=Path("out/pm_bias_predictions.csv"))
    parser.add_argument("--registry", type=Path, required=True)
    args = parser.parse_args()

    cache = pd.read_csv(args.cache, parse_dates=["origin"])
    registry = json.loads(args.registry.read_text())["daily"]
    rows = score(cache, registry)
    columns = ["all", "newest_year", "onset", "since_turn"]
    current = rows[rows.variant == "half_30"].set_index("slot")[columns]
    change = rows.set_index("slot")[columns].div(current).sub(1).mul(100)
    change["variant"] = rows["variant"].values

    pd.set_option("display.width", 200)
    print(rows.round(2).to_string(index=False))
    others = change[change.variant != "half_30"]
    print(f"\nMedian % change in MAE against the current rule, {len(current)} PM slots:")
    print(others.groupby("variant")[columns].median().round(1).to_string())
    print("\nSlots where the variant beats the current rule:")
    print(others.groupby("variant")[columns].agg(lambda s: int((s < 0).sum())).to_string())


if __name__ == "__main__":
    main()
