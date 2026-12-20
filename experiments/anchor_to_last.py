"""Does moving a PM forecast part of the way to the last measured value help?

In the 30 days to 19 December 2026, PM2.5 and PM10 forecasts for one to three
days after today mostly lost to repeating the last measured value. This makes the
walk-forward forecasts of every candidate in those six slots and prints:

1. the MAE of each model with 0, 25 and 50 % of the last value mixed in, over
   all folds, the newest year, the burning seasons and the last 30 days;
2. a replay of the choice itself. Once a week, using only days measured by
   then, the pipeline's rule picks a method (lowest MAE over all folds that also
   passes the gate there and on the newest 90 days, else the best baseline), once
   without and once with the anchored candidates. This is the fair test: the
   first table is read with hindsight, the replay is not. It leaves out the
   rules about keeping a published model and the bias correction.

    python experiments/anchor_to_last.py --cache out/anchor [--slots pm25_h2 pm10_h4 ...]

Reads PM25_DATA_DIR. Each slot has its own cache file, so slots can be made in
parallel; a second run with the same --cache only redoes the scoring.
"""

from __future__ import annotations

import argparse
import os
from pathlib import Path

import numpy as np
import pandas as pd

from pm25.config import Config
from pm25.evaluate import promotion_gate
from pm25.features import build_features, build_labels, daily_baselines, features_for, with_weather_targets
from pm25.train import ANCHOR_HORIZONS, ANCHOR_SUFFIX, ANCHOR_TARGETS, candidate_predictions, candidates_for

SLOTS = [f"{target}_h{horizon}" for target in ANCHOR_TARGETS for horizon in ANCHOR_HORIZONS]
BASELINES = ("persistence", "seasonal7", "mean7")
SHARES = (0.0, 0.25, 0.5)
REPLAY_DAYS = 730
GATE_DAYS = 90


def make(slot: str) -> pd.DataFrame:
    from pm25.__main__ import _as_of, _load_inputs

    target, horizon = slot.split("_h")
    horizon = int(horizon)
    raw, exogenous = _load_inputs(Config.from_env(), _as_of())
    targets = with_weather_targets(raw, exogenous)
    features = features_for(build_features(targets, exogenous, horizon), target)
    labels = build_labels(targets, horizon)[target]
    predictions = candidate_predictions(candidates_for(horizon, target), features, labels, target, horizon)
    frame = pd.DataFrame({"actual": labels, **predictions, **daily_baselines(targets[target], horizon)}).dropna()
    frame.index.name = "origin"
    return frame


def windows(frame: pd.DataFrame, horizon: int) -> dict[str, np.ndarray]:
    day = frame.index + pd.Timedelta(days=horizon)
    return {
        "all": np.ones(len(frame), bool),
        "newest_year": day > day.max() - pd.Timedelta(days=365),
        "seasons": np.isin(day.month, [11, 12, 1, 2, 3, 4]),
        "last_30": day > day.max() - pd.Timedelta(days=30),
    }


def share_table(slot: str, frame: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for name in candidates_for(int(slot[-1]), slot.split("_h")[0]):
        if name.endswith(ANCHOR_SUFFIX):
            continue
        for share in SHARES:
            error = ((1 - share) * frame[name] + share * frame["persistence"] - frame["actual"]).abs()
            rows.append({"slot": slot, "model": name, "share": share,
                         **{key: error[mask].mean() for key, mask in windows(frame, int(slot[-1])).items()}})
    return pd.DataFrame(rows)


def pick(known: pd.DataFrame, names: list[str], baselines: list[str]) -> str:
    overall = (known[[*names, *baselines]].sub(known["actual"], axis=0)).abs()
    latest = overall[overall.index > overall.index.max() - pd.Timedelta(days=GATE_DAYS)].mean()
    overall = overall.mean()
    for name in sorted(names, key=overall.get):
        if all(promotion_gate(mae[name], {b: mae[b] for b in baselines})[0] for mae in (latest, overall)):
            return name
    return min(baselines, key=latest.get)


def replay(slot: str, frame: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    target, horizon = slot.split("_h")
    horizon = int(horizon)
    baselines = [name for name in BASELINES if name in frame]
    names = candidates_for(horizon, target)
    sets = {"without": [n for n in names if not n.endswith(ANCHOR_SUFFIX)], "with": names}
    out = {key: pd.Series(np.nan, index=frame.index) for key in sets}
    picked = []
    for start in pd.date_range(frame.index.max() - pd.Timedelta(days=REPLAY_DAYS), frame.index.max(), freq="7D"):
        known = frame[frame.index + pd.Timedelta(days=horizon) < start]
        week = frame.index[(frame.index >= start) & (frame.index < start + pd.Timedelta(days=7))]
        for key, options in sets.items():
            method = pick(known, options, baselines)
            out[key][week] = frame.loc[week, method]
            picked.append({"slot": slot, "set": key, "method": method})
    result = pd.DataFrame({"actual": frame["actual"], **out, "persistence": frame["persistence"]}).dropna()
    error = result[["without", "with", "persistence"]].sub(result["actual"], axis=0).abs()
    rows = [{"slot": slot, "window": key, "n": int(mask.sum()), **error[mask].mean()}
            for key, mask in windows(result, horizon).items()]
    # 14-day blocks, because errors come in runs.
    change = (error["with"] - error["without"]).to_numpy()
    blocks = change[: len(change) // 14 * 14].reshape(-1, 14).mean(axis=1)
    draws = blocks[np.random.default_rng(0).integers(0, len(blocks), (4000, len(blocks)))].mean(axis=1)
    table = pd.DataFrame(rows)
    table["change_%"] = (table["with"] / table["without"] - 1) * 100
    low, high = np.percentile(draws, [2.5, 97.5]) / error["without"].mean() * 100
    table.loc[0, "95_%_range"] = f"{low:+.1f} to {high:+.1f}"
    return table, pd.DataFrame(picked)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--slots", nargs="+", default=SLOTS, choices=SLOTS)
    parser.add_argument("--cache", type=Path, default=Path("out/anchor"))
    args = parser.parse_args()
    args.cache.mkdir(parents=True, exist_ok=True)
    shares, replays, picks = [], [], []
    for slot in args.slots:
        path = args.cache / f"{slot}.csv"
        if not path.exists():
            make(slot).to_csv(path)
        frame = pd.read_csv(path, parse_dates=["origin"], index_col="origin")
        shares.append(share_table(slot, frame))
        table, picked = replay(slot, frame)
        replays.append(table)
        picks.append(picked)
    pd.set_option("display.width", 200)
    print(pd.concat(shares).round(2).to_string(index=False))
    print("\nWeekly replay of the choice, newest two years:")
    print(pd.concat(replays).round(2).fillna("").to_string(index=False))
    print("\nWeeks each method was picked:")
    print(pd.concat(picks).value_counts().sort_index().to_string())


if __name__ == "__main__":
    os.environ.setdefault("PM25_DATA_DIR", "data")
    main()
