"""Does telling the PM models how this season compares with earlier years help?

From 15 November to 4 December 2026 the PM forecasts ran high for weeks: the
season was cleaner than 2023 to 2025, and the models lean on the usual level for
the time of year. The bias correction (pm_bias_correction.py) fixes part of that
after the fact, once 15 days of errors are in. This tries giving the models the
difference up front, as two inputs per PM target:

- <t>_normal_target: the usual level on the target day, the mean of the same
  ±15 days of the year in earlier years (only days at least 180 days before it,
  so nothing from the current season)
- <t>_anom30: the mean of the last 30 days minus the usual level of those days

"anomaly" adds both, "anomaly_only" only the second, in case the usual level
pulls the forecasts further towards the time of year.

Walk-forward MAE of every PM candidate with and without them, raw and with the
published bias correction on top, over all folds, the newest year, the burning
seasons (November to April), each year, and the live period that started it.

    PM25_DATA_DIR=<copy of the data branch>/data python experiments/season_anomaly.py \\
        [--targets pm25 pm10] [--horizons 1 2 3 4 5 6 7] [--cache out/season_anomaly.csv] [--as-of 2026-12-07]

The walk-forward predictions are cached; a second run only redoes the scoring.
"""

from __future__ import annotations

import argparse
import os
from functools import partial
from pathlib import Path

import numpy as np
import pandas as pd
from joblib import Parallel, delayed

from pm25.config import Config
from pm25.evaluate import walk_forward_bias, walk_forward_predict
from pm25.features import TARGETS, build_features, build_labels, daily_baselines, features_for, with_weather_targets
from pm25.predict import DAILY_LABELS
from pm25.train import BLEND_SUFFIX, candidates_for, make_candidate
from pm25.transform import blend_with_week_mean

WINDOW_DAYS = 15  # Half-width of the "same time of year" window
MIN_GAP_DAYS = 180  # Only days this far back count towards the usual level: earlier seasons, never this one
ANOMALY_DAYS = 30
LIVE = ("2026-11-15", "2026-12-04")
VARIANTS = ("base", "anomaly", "anomaly_only")


def usual_level(series: pd.Series) -> pd.Series:
    """For each day, the mean of the same ±WINDOW_DAYS of the year in earlier seasons."""
    values = series.dropna()
    days = values.index.to_numpy()
    day_of_year = values.index.day_of_year.to_numpy()
    out = pd.Series(np.nan, index=series.index)
    for day in series.index:
        distance = np.abs(day_of_year - day.day_of_year)
        same_time = np.minimum(distance, 365 - distance) <= WINDOW_DAYS
        earlier = days <= np.datetime64(day - pd.Timedelta(days=MIN_GAP_DAYS))
        chosen = values.to_numpy()[same_time & earlier]
        if len(chosen) >= WINDOW_DAYS:
            out[day] = chosen.mean()
    return out


def with_anomaly(features: pd.DataFrame, targets: pd.DataFrame, horizon: int, normal: bool = True) -> pd.DataFrame:
    frame = features.copy()
    for name in TARGETS:
        usual = usual_level(targets[name])
        if normal:
            target_days = frame.index + pd.Timedelta(days=horizon)
            frame[f"{name}_normal_target"] = usual.reindex(target_days).to_numpy()
        gap = (targets[name] - usual).rolling(ANOMALY_DAYS, min_periods=ANOMALY_DAYS // 2).mean()
        frame[f"{name}_anom30"] = gap.reindex(frame.index)
    return frame


def predictions(targets: pd.DataFrame, exogenous: pd.DataFrame, target: str, horizon: int, variant: str) -> pd.DataFrame:
    features = features_for(build_features(targets, exogenous, horizon), target)
    if variant != "base":
        features = with_anomaly(features, targets, horizon, normal=variant == "anomaly")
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
    return frame.reset_index().assign(target=target, horizon=horizon, variant=variant)


def score(frame: pd.DataFrame, horizon: int) -> list[dict[str, object]]:
    rows = []
    target_day = frame.index + pd.Timedelta(days=horizon)
    newest = frame.index > frame.index.max() - pd.Timedelta(days=365)
    season = np.isin(target_day.month, [11, 12, 1, 2, 3, 4])
    live = (target_day >= pd.Timestamp(LIVE[0])) & (target_day <= pd.Timestamp(LIVE[1]))
    for method in frame.columns.drop("actual"):
        for corrected in (False, True):
            value = frame[method] + (walk_forward_bias(frame["actual"], frame[method], horizon) if corrected else 0.0)
            error = value - frame["actual"]
            row = {
                "method": method,
                "corrected": corrected,
                "all": error.abs().mean(),
                "newest_year": error[newest].abs().mean(),
                "seasons": error[season].abs().mean(),
                "live": error[live].abs().mean(),
                "live_bias": error[live].mean(),
            }
            for year, part in error.groupby(target_day.year):
                row[str(year)] = part.abs().mean()
            rows.append(row)
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--targets", nargs="+", default=list(TARGETS))
    parser.add_argument("--horizons", nargs="+", type=int, default=list(DAILY_LABELS))
    parser.add_argument("--cache", type=Path, default=Path("out/season_anomaly.csv"))
    parser.add_argument("--as-of", type=pd.Timestamp, default=None)
    parser.add_argument("--jobs", type=int, default=4)
    args = parser.parse_args()
    from pm25.__main__ import _as_of, _load_inputs

    cached = pd.read_csv(args.cache, parse_dates=["origin"]) if args.cache.exists() else pd.DataFrame()
    wanted = [(t, h, v) for t in args.targets for h in args.horizons for v in VARIANTS]
    done = set() if cached.empty else set(cached[["target", "horizon", "variant"]].itertuples(index=False, name=None))
    todo = [key for key in wanted if key not in done]
    if todo:
        raw_targets, exogenous = _load_inputs(Config.from_env(), args.as_of or _as_of())
        targets = with_weather_targets(raw_targets, exogenous)
        new = Parallel(n_jobs=args.jobs, verbose=5)(delayed(predictions)(targets, exogenous, *key) for key in todo)
        cached = pd.concat([cached, *new], ignore_index=True)
        args.cache.parent.mkdir(parents=True, exist_ok=True)
        cached.to_csv(args.cache, index=False)

    rows = []
    for target, horizon, variant in wanted:
        part = cached[(cached["target"] == target) & (cached["horizon"] == horizon) & (cached["variant"] == variant)]
        frame = part.drop(columns=["target", "horizon", "variant"]).set_index("origin").dropna(axis=1, how="all")
        for row in score(frame, horizon):
            rows.append({"target": target, "label": DAILY_LABELS[horizon], "variant": variant, **row})
    table = pd.DataFrame(rows)
    pd.set_option("display.width", 220)
    columns = ["target", "label", "method", "corrected", "variant", "all", "newest_year", "seasons", "live", "live_bias"]
    print(table[columns].round(2).to_string(index=False))
    years = [c for c in table.columns if c.isdigit()]
    print("\nPer target year:")
    print(table[["target", "label", "method", "corrected", "variant", *years]].round(2).to_string(index=False))


if __name__ == "__main__":
    os.environ.setdefault("PM25_DATA_DIR", "data")
    main()
