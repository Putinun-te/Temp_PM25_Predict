"""Would ranges from quantile models beat the published ranges?

The published 80 % range is the forecast ± a width taken from past errors: one
width per season, per band of forecast level, or from the last 90 days
(pm25.evaluate.compare_ranges picks one per slot). It is as wide on a windy day
as on a still one. Here the range comes from gradient boosting models of the
10 % and 90 % quantiles, trained on the same inputs, so it can widen when the
weather makes the day hard to call, and lean up or down.

- direct: quantile models of the value itself
- residual: quantile models of the published forecast's error, added to it,
  so the range stays around the forecast (bias correction included)
- each also "+ conformal": widened or narrowed by the 80 % quantile of how far
  outside the range the last 365 days' outcomes fell (conformalized quantile
  regression), using only outcomes known by each origin

All are walk-forward, refitted every 30 days like the models. Scored on the
newest year beside every method compare_ranges tries, fitted on the years
before it, with the method it would have chosen a year earlier ("honest").

    PM25_DATA_DIR=<copy of the data branch>/data python experiments/quantile_ranges.py \\
        --registry <copy>/models/registry.json --as-of 2026-12-07 [--targets ...] [--horizons ...] [--cache out/quantile_ranges.csv]
"""

from __future__ import annotations

import argparse
import json
import os
from functools import partial
from pathlib import Path

import numpy as np
import pandas as pd
from joblib import Parallel, delayed
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.pipeline import make_pipeline

from pm25.config import Config
from pm25.evaluate import (
    RANGE_HOLDOUT_DAYS,
    RANGE_TARGET_COVERAGE,
    RECENT_RANGE_TARGETS,
    compare_ranges,
    interval_score,
    walk_forward_bias,
    walk_forward_predict,
)
from pm25.features import ALL_TARGETS, build_features, build_labels, daily_baselines, features_for, with_weather_targets
from pm25.predict import DAILY_LABELS
from pm25.train import BLEND_SUFFIX, make_candidate
from pm25.transform import DropEmptyColumns, blend_with_week_mean

LOW, HIGH = 0.1, 0.9
CONFORMAL_DAYS = 365
CONFORMAL_MIN_ROWS = 60


def quantile_model(quantile: float):
    return make_pipeline(
        DropEmptyColumns(),
        HistGradientBoostingRegressor(
            loss="quantile",
            quantile=quantile,
            max_iter=200,
            learning_rate=0.05,
            max_leaf_nodes=15,
            min_samples_leaf=20,
            l2_regularization=1.0,
            random_state=0,
        ),
    )


def published_forecast(features, labels, targets, target, horizon, entry) -> pd.Series:
    """The slot's published method, walk-forward, with the bias correction when the slot has one."""
    method = entry["method"]
    baselines = daily_baselines(targets[target], horizon)
    if method in baselines:
        value = baselines[method]
    else:
        base = method.removesuffix(BLEND_SUFFIX)
        value = walk_forward_predict(features, labels, partial(make_candidate, base, target), horizon)
        if base != method:
            value = pd.Series(blend_with_week_mean(value, features, target), index=features.index).where(value.notna())
    if entry.get("bias_correction"):
        value = value + walk_forward_bias(labels, value, horizon)
    return value


def conformal(actual: pd.Series, low: pd.Series, high: pd.Series, horizon: int) -> pd.Series:
    """How much to widen (or, when negative, narrow) each origin's range, from outcomes known by then."""
    score = np.maximum(low - actual, actual - high).dropna().sort_index()
    score.index = score.index + pd.Timedelta(days=horizon)
    shift = score.rolling(f"{CONFORMAL_DAYS}D", min_periods=CONFORMAL_MIN_ROWS).quantile(RANGE_TARGET_COVERAGE)
    shift = shift[~shift.index.duplicated(keep="last")]
    return shift.reindex(shift.index.union(actual.index)).ffill().reindex(actual.index)


def slot_frame(targets, exogenous, target: str, horizon: int, entry: dict) -> pd.DataFrame:
    features = features_for(build_features(targets, exogenous, horizon), target)
    labels = build_labels(targets, horizon)[target]
    published = published_forecast(features, labels, targets, target, horizon, entry)
    residual = (labels - published).where(published.notna())
    out = {"actual": labels, "published": published}
    for name, series in (("direct", labels), ("residual", residual)):
        for side, quantile in (("low", LOW), ("high", HIGH)):
            value = walk_forward_predict(features, series, partial(quantile_model, quantile), horizon)
            out[f"{name}_{side}"] = value + (published if name == "residual" else 0.0)
    frame = pd.DataFrame(out).dropna(subset=["actual", "published"])
    frame.index.name = "origin"
    return frame.reset_index().assign(target=target, horizon=horizon)


def score_slot(frame: pd.DataFrame, target: str, horizon: int) -> list[dict[str, object]]:
    frame = frame.set_index("origin")
    split = frame.index.max() - pd.Timedelta(days=RANGE_HOLDOUT_DAYS)
    kinds = ("season", "level", "recent") if target in RECENT_RANGE_TARGETS else ("season", "level")
    comparison = compare_ranges(frame["actual"], frame["published"], horizon, kinds)
    rows = []
    for name, value in comparison.items():
        if isinstance(value, dict) and "coverage" in value and name != "honest":
            rows.append({"method": name, **{k: value[k] for k in ("coverage", "mean_width", "interval_score")}})
    for row in rows:
        row["rows"] = comparison.get("holdout_days")
    honest = comparison.get("honest")
    if honest:
        rows.append({
            "method": f"current ({honest['chosen_a_year_earlier']})",
            **{k: honest[k] for k in ("coverage", "mean_width", "interval_score")},
            "rows": comparison.get("holdout_days"),
        })
    for name in ("direct", "residual"):
        low, high = frame[f"{name}_low"], frame[f"{name}_high"]
        # Quantile models can cross; keep the range the right way round.
        low, high = np.minimum(low, high), np.maximum(low, high)
        for label, widen in ((name, 0.0), (f"{name} + conformal", conformal(frame["actual"], low, high, horizon))):
            lo = (low - widen).clip(lower=0) if target in ("pm25", "pm10") else low - widen
            hi = high + widen
            newer = (frame.index > split) & lo.notna() & hi.notna()
            actual = frame["actual"][newer]
            inside = (actual >= lo[newer]) & (actual <= hi[newer])
            rows.append({
                "method": label,
                "coverage": float(inside.mean()),
                "mean_width": float((hi[newer] - lo[newer]).mean()),
                "interval_score": interval_score(actual, lo[newer], hi[newer]),
                "rows": int(newer.sum()),
            })
    return [{"target": target, "label": DAILY_LABELS[horizon], **row} for row in rows]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--registry", type=Path, required=True)
    parser.add_argument("--targets", nargs="+", default=list(ALL_TARGETS))
    parser.add_argument("--horizons", nargs="+", type=int, default=list(DAILY_LABELS))
    parser.add_argument("--cache", type=Path, default=Path("out/quantile_ranges.csv"))
    parser.add_argument("--as-of", type=pd.Timestamp, default=None)
    parser.add_argument("--jobs", type=int, default=5)
    args = parser.parse_args()
    from pm25.__main__ import _as_of, _load_inputs

    registry = json.loads(args.registry.read_text())["daily"]
    cached = pd.read_csv(args.cache, parse_dates=["origin"]) if args.cache.exists() else pd.DataFrame()
    wanted = [(t, h) for t in args.targets for h in args.horizons]
    done = set() if cached.empty else set(cached[["target", "horizon"]].itertuples(index=False, name=None))
    todo = [key for key in wanted if key not in done]
    if todo:
        raw_targets, exogenous = _load_inputs(Config.from_env(), args.as_of or _as_of())
        targets = with_weather_targets(raw_targets, exogenous)
        new = Parallel(n_jobs=args.jobs, verbose=5)(
            delayed(slot_frame)(targets, exogenous, t, h, registry[f"{t}_h{h}"]) for t, h in todo
        )
        cached = pd.concat([cached, *new], ignore_index=True)
        args.cache.parent.mkdir(parents=True, exist_ok=True)
        cached.to_csv(args.cache, index=False)

    rows = []
    for target, horizon in wanted:
        part = cached[(cached["target"] == target) & (cached["horizon"] == horizon)].drop(columns=["target", "horizon"])
        rows.extend(score_slot(part, target, horizon))
    table = pd.DataFrame(rows)
    pd.set_option("display.width", 200)
    print(table.round(3).to_string(index=False))


if __name__ == "__main__":
    os.environ.setdefault("PM25_DATA_DIR", "data")
    main()
