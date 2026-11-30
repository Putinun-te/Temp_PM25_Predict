"""Adaptive conformal ranges (ACI) against the range methods the pipeline uses.

ACI moves the quantile of past errors up after a miss and down after a hit, aiming
to keep coverage near 80 % when errors drift. It is scored on the newest year of the
walk-forward frames from ventilation.py (the base variant, best model per slot)
against the season, level and newest-90-day ranges.

Result (2026-11-30): refitted daily, ACI with gamma 0.02 held 79 % on average, close
to target, but the PM level ranges had the better interval score, and its worst
30-day coverage (53 %) was no better. With the weekly refit the pipeline uses, the
real range selection (compare_ranges) chose it in no slot. Not adopted.

    python experiments/adaptive_ranges.py out/frames
"""

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from pm25.evaluate import RANGE_HOLDOUT_DAYS, _fit_spec, _widths, _window, interval_score, recent_widths

ALPHA = 0.2
SLOTS = [(t, h) for t in ("pm25", "pm10") for h in (1, 2, 4, 6)] + [(t, h) for t in ("temp_c", "rh_pct") for h in (1, 2, 4)]


def aci_widths(paired: pd.DataFrame, horizon: int, gamma: float, window: int = 365) -> pd.Series:
    """Width per day from the errors known by then, with alpha adapted on outcomes that have arrived."""
    error = (paired["actual"] - paired["predicted"]).abs()
    alpha = ALPHA
    widths = pd.Series(np.nan, index=paired.index)
    pending: list[tuple[pd.Timestamp, float]] = []
    lag = pd.Timedelta(days=horizon)
    for day in paired.index:
        known = error[(error.index + lag <= day) & (error.index > day - pd.Timedelta(days=window) - lag)]
        waiting = []
        for issued, width in pending:
            if issued + lag <= day:
                alpha += gamma * (ALPHA - float(error[issued] > width))
            else:
                waiting.append((issued, width))
        pending = waiting
        alpha = min(max(alpha, 0.01), 0.6)
        if len(known) >= 45:
            widths[day] = np.quantile(known, 1 - alpha)
            pending.append((day, widths[day]))
    return widths


def score(newer: pd.DataFrame, width: pd.Series) -> dict[str, float]:
    low = (newer["predicted"] - width).clip(lower=0)
    high = newer["predicted"] + width
    inside = ((newer["actual"] >= low) & (newer["actual"] <= high)).astype(float)
    rolling = inside.rolling(30, min_periods=30).mean().dropna()
    return dict(
        coverage=inside.mean(),
        worst_30d=rolling.min(),
        share_30d_below_65=(rolling < 0.65).mean(),
        width=(high - low).mean(),
        interval_score=interval_score(newer["actual"], low, high),
    )


def best_frame(frames: Path, target: str, horizon: int) -> pd.DataFrame:
    candidates = sorted(frames.glob(f"{target}_h{horizon}_base_*.csv"))
    if not candidates:
        raise SystemExit(f"No base frames for {target} h{horizon} in {frames}; run ventilation.py first.")
    mae = lambda path: (lambda f: (f["actual"] - f["predicted"]).abs().mean())(pd.read_csv(path))  # noqa: E731
    return pd.read_csv(min(candidates, key=mae), index_col=0, parse_dates=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("frames", type=Path, help="walk-forward frames from ventilation.py")
    args = parser.parse_args()

    rows = []
    for target, horizon in SLOTS:
        paired = best_frame(args.frames, target, horizon)
        split = paired.index.max() - pd.Timedelta(days=RANGE_HOLDOUT_DAYS)
        older, newer = paired[paired.index <= split], paired[paired.index > split]
        methods = {"season": _widths("season", _fit_spec("season", _window(older, None), horizon), newer, horizon)}
        level = _fit_spec("level", _window(older, None), horizon)
        if level:
            methods["level"] = _widths("level", level, newer, horizon)
        methods["recent90"] = recent_widths(paired, horizon).reindex(newer.index)
        for gamma in (0.005, 0.01, 0.02):
            methods[f"aci_{gamma}"] = aci_widths(paired, horizon, gamma).reindex(newer.index)
        for name, width in methods.items():
            if not width.isna().any():
                rows.append(dict(slot=f"{target}_h{horizon}", method=name, **score(newer, width)))
    table = pd.DataFrame(rows).round(3)
    print(table.to_string(index=False))
    print("\nMean over slots:")
    print(table.drop(columns="slot").groupby("method").mean().round(3))


if __name__ == "__main__":
    main()
