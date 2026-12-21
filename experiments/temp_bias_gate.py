"""Should the temperature correction have to pass the per-slot test PM slots do?

Every temperature forecast is moved by half its mean error of the last 30 days.
A PM slot is moved only when that lowers MAE over all folds and over the newest
year. On 21 December 2026 two temperature slots (tomorrow and two days after
today) would have failed the PM test. This replays the test weekly, each time
with only the errors measured by then, and compares the result with correcting
always and never.

    python experiments/temp_bias_gate.py [--horizons 1 2 3 4 5 6 7] [--cache out/temp_bias]

Reads PM25_DATA_DIR (default data/). The walk-forward forecasts are cached per
horizon, so horizons can be run in parallel first and scored together after.
"""

from __future__ import annotations

import argparse
from functools import partial
from pathlib import Path

import numpy as np
import pandas as pd

from pm25.config import Config
from pm25.evaluate import walk_forward_bias, walk_forward_predict
from pm25.features import build_features, build_labels, features_for, with_weather_targets
from pm25.predict import DAILY_LABELS
from pm25.train import make_candidate

METHODS = ("gradient_boosting", "random_forest")
WARM_UP_DAYS = 730  # The test needs a year of errors before "the newest year" means anything.
RETRAIN_DAYS = 7
BLOCK_DAYS = 14


def predictions(horizon: int) -> pd.DataFrame:
    from pm25.__main__ import _as_of, _load_inputs

    targets, exogenous = _load_inputs(Config.from_env(), _as_of())
    targets = with_weather_targets(targets, exogenous)
    features = features_for(build_features(targets, exogenous, horizon), "temp_c")
    labels = build_labels(targets, horizon)["temp_c"]
    out = {"actual": labels}
    for name in METHODS:
        out[name] = walk_forward_predict(features, labels, partial(make_candidate, name, "temp_c"), horizon)
    frame = pd.DataFrame(out).dropna()
    frame.index.name = "origin"
    return frame


def replay(frame: pd.DataFrame, method: str, horizon: int) -> pd.DataFrame:
    """Absolute errors per origin after the warm-up: never, always and gated correction."""
    error = frame["actual"] - frame[method]
    never = error.abs()
    always = (error - walk_forward_bias(frame["actual"], frame[method], horizon)).abs()
    change = always - never
    origins = frame.index[frame.index >= frame.index[0] + pd.Timedelta(days=WARM_UP_DAYS)]
    applied, on = [], True
    for i, origin in enumerate(origins):
        if i % RETRAIN_DAYS == 0:
            known = change[change.index <= origin - pd.Timedelta(days=horizon)]
            newest = known[known.index > known.index.max() - pd.Timedelta(days=365)]
            on = known.mean() < 0 and newest.mean() < 0
        applied.append(on)
    rows = pd.DataFrame({"never": never, "always": always}).loc[origins]
    rows["applied"] = applied
    rows["gated"] = rows["always"].where(rows["applied"], rows["never"])
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--horizons", nargs="+", type=int, default=list(DAILY_LABELS))
    parser.add_argument("--cache", type=Path, default=Path("out/temp_bias"))
    args = parser.parse_args()
    args.cache.mkdir(parents=True, exist_ok=True)
    table, pooled = [], []
    for horizon in args.horizons:
        path = args.cache / f"h{horizon}.csv"
        if not path.exists():
            predictions(horizon).to_csv(path)
        frame = pd.read_csv(path, parse_dates=["origin"]).set_index("origin").sort_index()
        for method in METHODS:
            rows = replay(frame, method, horizon)
            pooled.append(rows)
            table.append({"day": DAILY_LABELS[horizon], "method": method, "days": len(rows)} | rows.mean().to_dict())
    result = pd.DataFrame(table)
    print(result.round(3).to_string(index=False))
    worse = (result["gated"] > result["always"] + 1e-9).sum()
    better = (result["gated"] < result["always"] - 1e-9).sum()
    print(f"\nGated against always: better in {better}, worse in {worse} of {len(result)}")
    every = pd.concat(pooled)
    print("Mean MAE:", every[["never", "always", "gated"]].mean().round(4).to_dict())
    change = (every["gated"] - every["always"]).groupby(level=0).mean()
    blocks = change.groupby(np.arange(len(change)) // BLOCK_DAYS).mean().to_numpy()
    rng = np.random.default_rng(0)
    draws = [rng.choice(blocks, len(blocks)).mean() for _ in range(4000)]
    print("Gated minus always, 95 % range from 14-day blocks:", np.percentile(draws, [2.5, 97.5]).round(4))


if __name__ == "__main__":
    main()
