"""Would the temperature bias correction help PM2.5 and PM10?

From 15 November to 4 December 2026 every published PM2.5 forecast for two
days after today was too high (mean +6.7 µg/m³): the models lean on the usual
level for the time of year, and this season ran cleaner than 2023 to 2025.
Temperature forecasts are already moved by part of their recent mean error
(pm25.evaluate.recent_bias). This repeats that rule on the walk-forward
forecasts of every PM candidate and baseline, each origin using only errors
measured by then, for a few windows and shares, and reports MAE over all
folds, per year, over the burning seasons (November to April) and over the
live period that started the question.

    python experiments/pm_bias_correction.py [--targets pm25 pm10] [--horizons 1 2 3 4 5 6 7]
        [--cache out/pm_bias_predictions.csv]

Reads PM25_DATA_DIR (default data/). The walk-forward predictions take a while,
so they are cached; a second run with the same --cache only redoes the scoring.
"""

from __future__ import annotations

import argparse
import os
from functools import partial
from pathlib import Path

import numpy as np
import pandas as pd

from pm25.config import Config
from pm25.evaluate import walk_forward_predict
from pm25.features import build_features, build_labels, daily_baselines, features_for, with_weather_targets
from pm25.predict import DAILY_LABELS
from pm25.train import BLEND_SUFFIX, candidates_for, make_candidate
from pm25.transform import blend_with_week_mean

VARIANTS = {"none": (None, 0.0), "half_30": (30, 0.5), "full_30": (30, 1.0), "half_14": (14, 0.5), "half_60": (60, 0.5)}
MIN_DAYS = 15
LIVE = ("2026-11-15", "2026-12-04")


def correction(actual: pd.Series, predicted: pd.Series, horizon: int, days: int | None, share: float) -> pd.Series:
    """The correction each origin would have had: `share` of the mean error measured in the last `days`."""
    if days is None:
        return pd.Series(0.0, index=predicted.index)
    error = (actual - predicted).dropna().sort_index()
    error.index = error.index + pd.Timedelta(days=horizon)
    mean = error.rolling(f"{days}D", min_periods=min(MIN_DAYS, days // 2)).mean()
    mean = mean[~mean.index.duplicated(keep="last")]
    mean = mean.reindex(mean.index.union(predicted.index)).ffill().reindex(predicted.index)
    return (share * mean).fillna(0.0)


def predictions(targets: pd.DataFrame, exogenous: pd.DataFrame, target: str, horizon: int) -> pd.DataFrame:
    features = features_for(build_features(targets, exogenous, horizon), target)
    labels = build_labels(targets, horizon)[target]
    out = {"actual": labels}
    for name in candidates_for(horizon, target):
        base = name.removesuffix(BLEND_SUFFIX)
        if name != base and base in out:
            out[name] = pd.Series(blend_with_week_mean(out[base], features, target), index=features.index).where(out[base].notna())
        else:
            out[name] = walk_forward_predict(features, labels, partial(make_candidate, name, target), horizon)
    out.update(daily_baselines(targets[target], horizon))
    frame = pd.DataFrame(out).dropna()
    frame.index.name = "origin"
    return frame


def score(frame: pd.DataFrame, horizon: int) -> pd.DataFrame:
    rows = []
    target_day = frame.index + pd.Timedelta(days=horizon)
    newest = frame.index > frame.index.max() - pd.Timedelta(days=365)
    season = np.isin(target_day.month, [11, 12, 1, 2, 3, 4])
    live = (target_day >= pd.Timestamp(LIVE[0])) & (target_day <= pd.Timestamp(LIVE[1]))
    for method in frame.columns.drop("actual"):
        for variant, (days, share) in VARIANTS.items():
            value = frame[method] + correction(frame["actual"], frame[method], horizon, days, share)
            error = value - frame["actual"]
            row = {
                "method": method,
                "variant": variant,
                "all": error.abs().mean(),
                "newest_year": error[newest].abs().mean(),
                "seasons": error[season].abs().mean(),
                "live": error[live].abs().mean(),
                "live_bias": error[live].mean(),
            }
            for year, part in error.groupby(target_day.year):
                row[str(year)] = part.abs().mean()
            rows.append(row)
    return pd.DataFrame(rows)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--targets", nargs="+", default=["pm25", "pm10"])
    parser.add_argument("--horizons", nargs="+", type=int, default=list(DAILY_LABELS))
    parser.add_argument("--cache", type=Path, default=Path("out/pm_bias_predictions.csv"))
    args = parser.parse_args()
    from pm25.__main__ import _as_of, _load_inputs

    config = Config.from_env()
    cached = pd.read_csv(args.cache, parse_dates=["origin"]) if args.cache.exists() else pd.DataFrame()
    frames, tables = [], []
    inputs = None
    for target in args.targets:
        for horizon in args.horizons:
            part = cached[(cached["target"] == target) & (cached["horizon"] == horizon)] if not cached.empty else cached
            if part.empty:
                if inputs is None:
                    raw_targets, exogenous = _load_inputs(config, _as_of())
                    inputs = (with_weather_targets(raw_targets, exogenous), exogenous)
                frame = predictions(*inputs, target, horizon)
                part = frame.reset_index().assign(target=target, horizon=horizon)
                print(f"{target} {DAILY_LABELS[horizon]}: {len(frame)} walk-forward rows", flush=True)
            frames.append(part)
            frame = part.drop(columns=["target", "horizon"]).set_index("origin").dropna(axis=1, how="all")
            tables.append(score(frame, horizon).assign(target=target, label=DAILY_LABELS[horizon]))
            args.cache.parent.mkdir(parents=True, exist_ok=True)
            pd.concat([cached, *frames]).drop_duplicates(["target", "horizon", "origin"], keep="last").to_csv(args.cache, index=False)
    table = pd.concat(tables)
    pd.set_option("display.width", 200)
    columns = ["target", "label", "method", "variant", "all", "newest_year", "seasons", "live", "live_bias"]
    print(table[columns].round(2).to_string(index=False))
    years = [c for c in table.columns if c.isdigit()]
    print("\nPer target year:")
    print(table[["target", "label", "method", "variant", *years]].round(2).to_string(index=False))


if __name__ == "__main__":
    os.environ.setdefault("PM25_DATA_DIR", "data")
    main()
