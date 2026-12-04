"""Why a daily PM forecast is high or low: how much each group of inputs moved it.

A forecast is compared with the model's average over typical days: days
within a month of the same date in the year, from earlier years and up to a
month before the forecast, so the current spell of weather is not typical. Each group of inputs (recent dust,
wind, rain and so on) gets its exact Shapley value: its average effect when
switched from typical values to today's, over every order of switching the
groups. The parts add up to the forecast minus the typical value, for any
model, including the models of the change and the blends.

Groups that move together (dry, calm days with many fires) share the credit
between them, so a part says how much the forecast leaned on that group, not
what would happen if only that group changed.
"""

from __future__ import annotations

from itertools import product
from math import factorial
from typing import Any, Callable

import numpy as np
import pandas as pd

# Display order; a group with no inputs in a model is left out.
GROUPS = ("recent", "modelled", "wind", "rain", "temperature", "fires", "calendar", "other")
TYPICAL_WINDOW_DAYS = 30
# Every day in the window counts, up to this many. With 60 evenly spread days
# instead (until 5 December 2026), the typical value moved by up to 1.0 µg/m³
# and a part by up to 0.6 against using all of them; with all of them a day's
# explanation no longer depends on which days happened to be picked.
TYPICAL_DAYS = 400
MIN_TYPICAL_DAYS = 20


def group_of(column: str) -> str:
    """The group of a feature column."""
    if column.startswith(("pm25_", "pm10_")):
        return "recent"
    if column.startswith("om_"):
        return "modelled"
    if column.startswith("fire_"):
        return "fires"
    if column.startswith(("doy_", "dow_")):
        return "calendar"
    name = column.removeprefix("nwp_")
    if name.startswith("wind_"):
        return "wind"
    if name.startswith(("precip_mm", "rh_pct", "cloud_pct")):
        return "rain"
    if name.startswith(("temp_c", "pressure_hpa")):
        return "temperature"
    return "other"


def typical_days(features: pd.DataFrame, origin: pd.Timestamp, horizon: int, target: str) -> pd.DataFrame:
    """The rows for days within a month of the target day's date, evenly thinned past TYPICAL_DAYS.

    Only rows at least a month before the origin count. Without enough of
    them, the last year before that is used instead.
    """
    earlier = features[features.index <= origin - pd.Timedelta(days=TYPICAL_WINDOW_DAYS)]
    earlier = earlier[earlier[f"{target}_lag0"].notna()] if f"{target}_lag0" in earlier else earlier
    target_day = (origin + pd.Timedelta(days=horizon)).day_of_year
    days = (earlier.index + pd.Timedelta(days=horizon)).day_of_year
    apart = np.abs(days - target_day)
    rows = earlier[np.minimum(apart, 365 - apart) <= TYPICAL_WINDOW_DAYS]
    if len(rows) < MIN_TYPICAL_DAYS:
        rows = earlier.tail(365)
    picks = np.unique(np.linspace(0, len(rows) - 1, min(TYPICAL_DAYS, len(rows))).round().astype(int))
    return rows.iloc[picks]


def group_shapley(
    predict: Callable[[pd.DataFrame], np.ndarray],
    row: pd.DataFrame,
    typical: pd.DataFrame,
    groups: dict[str, list[str]],
) -> tuple[float, dict[str, float]]:
    """Return the typical value and each group's exact Shapley value.

    With n groups this predicts 2**n times the typical rows, in one call.
    """
    names = list(groups)
    masks = list(product((False, True), repeat=len(names)))
    blocks = []
    for mask in masks:
        block = typical.copy()
        for switched, name in zip(mask, names):
            if switched:
                block.loc[:, groups[name]] = np.repeat(row[groups[name]].to_numpy(), len(block), axis=0)
        blocks.append(block)
    predictions = np.asarray(predict(pd.concat(blocks, ignore_index=True)), dtype=float)
    value = dict(zip(masks, predictions.reshape(len(masks), len(typical)).mean(axis=1)))
    n = len(names)
    parts = {}
    for i, name in enumerate(names):
        total = 0.0
        for mask in masks:
            if mask[i]:
                continue
            size = sum(mask)
            weight = factorial(size) * factorial(n - size - 1) / factorial(n)
            total += weight * (value[mask[:i] + (True,) + mask[i + 1 :]] - value[mask])
        parts[name] = total
    return float(value[masks[0]]), parts


def drivers(
    model: Any, inputs: pd.DataFrame, features: pd.DataFrame, origin: pd.Timestamp, horizon: int, target: str
) -> dict[str, Any] | None:
    """The forecast's typical value and the part of each input group, rounded for publishing.

    `inputs` is the model's input row at the origin; `features` holds every
    origin, from which the typical days are taken.
    """
    groups: dict[str, list[str]] = {}
    for column in inputs.columns:
        groups.setdefault(group_of(column), []).append(column)
    groups = {name: groups[name] for name in GROUPS if name in groups}
    typical = typical_days(features.reindex(columns=inputs.columns), origin, horizon, target)
    if not groups or typical.empty:
        return None
    base, parts = group_shapley(model.predict, inputs, typical, groups)
    return {
        "typical": round(base, 1),
        "typical_days": len(typical),
        "parts": {name: round(part, 1) for name, part in parts.items()},
    }
