"""Do ventilation features (ERA5 boundary layer height and wind) help the PM forecasts?

Walk-forward MAE for PM2.5 and PM10 one, two, four and six days ahead, three ways:

- base: the production feature set
- lag: ventilation on the issue day and its three-day mean (known when forecasting)
- target: ventilation *on the target day*, taken from reanalysis. No forecast is this
  good, so this is an upper bound: if it does not help, a forecast of it will not.

Each walk-forward frame is saved, so a rerun only computes what is missing. The base
frames also feed adaptive_ranges.py. Result (2026-11-30): within ±1.6 % of base in
every slot, and worse on the newest year in several; see the README model card.

    PM25_DATA_DIR=state/data PM25_MODELS_DIR=state/models \\
        python experiments/ventilation.py out/era5_vent.csv out/frames --as-of 2026-11-30
"""

import argparse
import os
from pathlib import Path

import pandas as pd
from joblib import Parallel, delayed

from pm25.__main__ import _load_inputs
from pm25.config import Config
from pm25.evaluate import walk_forward_predict
from pm25.features import build_features, build_labels, features_for, with_weather_targets
from pm25.train import make_candidate

COLUMNS = ["blh_max", "blh_night", "vent_day"]
MODELS = ("gradient_boosting", "random_forest")


def features(targets, exogenous, vent, target, horizon, variant):
    frame = features_for(build_features(targets, exogenous, horizon), target)
    if variant == "lag":
        for column in COLUMNS:
            frame[f"era5_{column}_lag0"] = vent[column]
            frame[f"era5_{column}_mean3"] = vent[column].rolling(3, min_periods=2).mean()
    if variant == "target":
        ahead = vent.shift(-horizon)
        for column in COLUMNS:
            frame[f"era5_{column}_target"] = ahead[column]
    return frame


def run(inputs, frames: Path, target, horizon, variant, model):
    out = frames / f"{target}_h{horizon}_{variant}_{model}.csv"
    if out.exists():
        return
    targets, exogenous, vent = inputs
    labels = build_labels(targets, horizon)[target]
    predicted = walk_forward_predict(
        features(targets, exogenous, vent, target, horizon, variant),
        labels,
        lambda: make_candidate(model, target),
        horizon,
    )
    pd.DataFrame({"actual": labels, "predicted": predicted}).dropna().to_csv(out)
    print("done", target, horizon, variant, model, flush=True)


def report(frames: Path) -> pd.DataFrame:
    rows = []
    for path in sorted(frames.glob("pm*_h*_*_*.csv")):
        target, horizon, variant, model = path.stem.split("_", 3)
        paired = pd.read_csv(path, index_col=0, parse_dates=True)
        error = (paired["actual"] - paired["predicted"]).abs()
        newest = error[error.index > error.index.max() - pd.Timedelta(days=365)]
        rows.append(dict(target=target, horizon=horizon, variant=variant, model=model, mae=error.mean(), mae_365=newest.mean()))
    table = pd.DataFrame(rows)
    best = table.loc[table.groupby(["target", "horizon", "variant"])["mae"].idxmin()]
    wide = best.pivot_table(index=["target", "horizon"], columns="variant", values=["mae", "mae_365"])
    for period in ("mae", "mae_365"):
        for variant in ("lag", "target"):
            if (period, variant) in wide:
                wide[(period, f"{variant}_vs_base_%")] = 100 * (wide[(period, variant)] / wide[(period, "base")] - 1)
    return wide.round(3)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("ventilation", type=Path, help="CSV from fetch_era5_ventilation.py")
    parser.add_argument("frames", type=Path, help="folder for the walk-forward frames")
    parser.add_argument("--as-of", required=True, type=pd.Timestamp)
    parser.add_argument("--jobs", type=int, default=max(2, (os.cpu_count() or 4) - 2))
    args = parser.parse_args()
    args.frames.mkdir(parents=True, exist_ok=True)

    targets, exogenous = _load_inputs(Config.from_env(), args.as_of)
    targets = with_weather_targets(targets, exogenous)
    vent = pd.read_csv(args.ventilation, index_col=0, parse_dates=True).reindex(targets.index)
    inputs = (targets, exogenous, vent)

    jobs = [(t, h, v, m) for t in ("pm25", "pm10") for h in (1, 2, 4, 6) for v in ("base", "lag", "target") for m in MODELS]
    # Weather base frames are only for adaptive_ranges.py.
    jobs += [(t, h, "base", "gradient_boosting") for t in ("temp_c", "rh_pct") for h in (1, 2, 4)]
    Parallel(n_jobs=args.jobs)(delayed(run)(inputs, args.frames, *job) for job in jobs)
    print(report(args.frames).to_string())


if __name__ == "__main__":
    main()
