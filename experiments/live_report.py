"""How the published daily city forecasts did live, against what the backtest promised.

Reads the live scores the daily run keeps (data/gold/live_accuracy.csv), the
published history (data/gold/forecast_history.csv) and the newest training
metrics and registry (models/metrics.json, models/registry.json), and writes a
Markdown report with four parts:

1. Live MAE and skill over persistence for every slot, next to the backtest
   MAE and skill of the published method in the same season. The backtest
   numbers are walk-forward over several years and before bias correction,
   so they are the promise, not a forecast of one month.
2. How often the published 80 % range held the measured value, live and in
   the backtest, with the chance of a shortfall that large if the range
   really held 80 % (the health check alerts below 0.05).
3. What the bias correction did: on rows that publish the uncorrected value
   (`model_value`, from 7 December 2026), the MAE of what was published
   against the MAE the uncorrected model would have had.
4. The incumbent rule: per slot, the method in service, when it was trained
   and why the newest retrain kept or replaced it.

    python experiments/live_report.py [--start 2026-11-11] [--end 2026-12-15] [--out out/live_report.md]

Reads PM25_DATA_DIR (default data/) and PM25_MODELS_DIR (default models/).
Run it after a retrain, from a checkout of the data branch or with those
variables pointing at one.
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
from typing import Any

import pandas as pd

from pm25.evaluate import SEASONS
from pm25.layers import GOLD
from pm25.monitor import ACCURACY_FILENAME, coverage_shortfall_p, worse_than_persistence_p
from pm25.predict import DAILY_LABELS

TARGETS = ("pm25", "pm10", "temp_c", "rh_pct")
TARGET_NAMES = {"pm25": "PM2.5", "pm10": "PM10", "temp_c": "Temperature", "rh_pct": "Humidity"}
HORIZONS = {label: horizon for horizon, label in DAILY_LABELS.items()}
RANGE_LEVEL = 0.8


def slot(target: str, label: str) -> str:
    return f"{target}_h{HORIZONS[label]}"


def _ordered(table: pd.DataFrame) -> pd.DataFrame:
    """Rows in target order, then by horizon."""
    if table.empty:
        return table
    parts = table["slot"].str.extract(r"^(.*)_h(\d+)$")
    order = parts[0].map({t: i for i, t in enumerate(TARGETS)}) * 100 + parts[1].astype(int)
    return table.assign(_order=order).sort_values("_order").drop(columns="_order").reset_index(drop=True)


def season_of(periods: pd.Series) -> str:
    """The season most of the scored days fall in."""
    months = pd.to_datetime(periods).dt.month
    counts = {name: int(months.isin(list(members)).sum()) for name, members in SEASONS.items()}
    return max(counts, key=counts.get)


def _in_range(values: pd.Series) -> pd.Series:
    return values.map(lambda v: v if isinstance(v, bool) else {"true": True, "false": False}.get(str(v).lower()))


def scored_rows(accuracy: pd.DataFrame, start: str | None = None, end: str | None = None) -> pd.DataFrame:
    """Live scored daily city forecasts in the window, one row per forecast."""
    rows = accuracy[accuracy["source"] == "forecast"].copy() if "source" in accuracy else accuracy.copy()
    rows["as_of"] = pd.to_datetime(rows["as_of"])
    rows["period"] = pd.to_datetime(rows["period"])
    if start:
        rows = rows[rows["period"] >= pd.Timestamp(start)]
    if end:
        rows = rows[rows["period"] <= pd.Timestamp(end)]
    rows = rows[rows["target"].isin(TARGETS) & rows["label"].isin(list(HORIZONS))]
    for column in ("forecast", "actual", "persistence", "abs_error", "persistence_abs_error"):
        rows[column] = pd.to_numeric(rows[column], errors="coerce")
    rows["in_range"] = _in_range(rows["in_range"]) if "in_range" in rows else None
    return rows.dropna(subset=["forecast", "actual"])


def live_scores(rows: pd.DataFrame) -> pd.DataFrame:
    """Per target and day label: days scored, MAE, persistence MAE, skill, bias, range coverage."""
    result = []
    for (target, label), group in rows.groupby(["target", "label"]):
        both = group.dropna(subset=["persistence_abs_error"])
        mae = group["abs_error"].mean()
        persistence = both["persistence_abs_error"].mean() if len(both) else float("nan")
        held = group["in_range"].dropna()
        coverage = float(held.astype(bool).mean()) if len(held) else float("nan")
        result.append(
            {
                "target": target,
                "label": label,
                "slot": slot(target, label),
                "days": len(group),
                "mae": mae,
                "persistence_mae": persistence,
                "skill": 1 - both["abs_error"].mean() / persistence if persistence else float("nan"),
                "worse_p": worse_than_persistence_p(both["abs_error"] - both["persistence_abs_error"]),
                "bias": (group["forecast"] - group["actual"]).mean(),
                "coverage": coverage,
                "coverage_p": coverage_shortfall_p(coverage, len(held)) if len(held) else float("nan"),
            }
        )
    return _ordered(pd.DataFrame(result))


def backtest_scores(metrics: dict[str, Any], season: str) -> pd.DataFrame:
    """Per daily slot: the published method's walk-forward MAE and skill in a season, and its range coverage."""
    result = []
    for name, entry in metrics.get("daily", {}).items():
        method = entry.get("published_method")
        seasonal = entry.get("by_season", {}).get(season, {})
        mae, persistence = seasonal.get(method), seasonal.get("persistence")
        ranges = entry.get("range", {})
        chosen = ranges.get("chosen")
        result.append(
            {
                "slot": name,
                "method": method,
                "backtest_mae": mae,
                "backtest_persistence_mae": persistence,
                "backtest_skill": 1 - mae / persistence if mae is not None and persistence else None,
                "range_method": chosen,
                "backtest_coverage": (ranges.get(chosen) or {}).get("coverage") if chosen else None,
            }
        )
    return pd.DataFrame(result)


def bias_effect(rows: pd.DataFrame, history: pd.DataFrame) -> pd.DataFrame:
    """On rows that publish the uncorrected value: MAE published against MAE uncorrected, per slot."""
    if "model_value" not in history:
        return pd.DataFrame()
    raw = history[history["kind"] == "daily"][["as_of", "period", "target", "model_value"]].copy()
    raw["as_of"] = pd.to_datetime(raw["as_of"])
    raw["period"] = pd.to_datetime(raw["period"])
    raw["model_value"] = pd.to_numeric(raw["model_value"], errors="coerce")
    raw = raw.dropna(subset=["model_value"]).drop_duplicates(["as_of", "period", "target"], keep="last")
    joined = rows.merge(raw, on=["as_of", "period", "target"], how="inner")
    joined = joined[(joined["model_value"] - joined["forecast"]).abs() > 1e-9]
    result = []
    for (target, label), group in joined.groupby(["target", "label"]):
        result.append(
            {
                "slot": slot(target, label),
                "target": target,
                "label": label,
                "days": len(group),
                "mean_correction": (group["forecast"] - group["model_value"]).mean(),
                "mae_published": group["abs_error"].mean(),
                "mae_uncorrected": (group["model_value"] - group["actual"]).abs().mean(),
            }
        )
    table = pd.DataFrame(result)
    if not table.empty:
        table["gain"] = 1 - table["mae_published"] / table["mae_uncorrected"]
    return _ordered(table)


def incumbents(registry: dict[str, Any]) -> pd.DataFrame:
    """Per daily slot: the method in service, its training end, when it was promoted and the newest decision."""
    result = [
        {
            "slot": name,
            "method": entry.get("method"),
            "train_end": entry.get("train_end"),
            "promoted_at": (entry.get("promoted_at") or "")[:10],
            "range_method": entry.get("range_method"),
            "bias_correction": bool(entry.get("bias_correction")),
            "reason": entry.get("reason"),
        }
        for name, entry in registry.get("daily", {}).items()
    ]
    return _ordered(pd.DataFrame(result))


def _number(value: Any, digits: int = 2) -> str:
    return "–" if value is None or pd.isna(value) else f"{value:.{digits}f}"


def _percent(value: Any) -> str:
    return "–" if value is None or pd.isna(value) else f"{value * 100:+.0f} %"


def _share(value: Any) -> str:
    return "–" if value is None or pd.isna(value) else f"{value * 100:.0f} %"


def _flag(p: Any) -> str:
    return " ⚠" if p is not None and not pd.isna(p) and p < 0.05 else ""


def render(
    live: pd.DataFrame,
    backtest: pd.DataFrame,
    bias: pd.DataFrame,
    service: pd.DataFrame,
    season: str,
    window: tuple[str, str],
) -> str:
    lines = [f"# Live report, {window[0]} to {window[1]}", ""]
    if live.empty:
        return "\n".join([*lines, "No scored forecast in this window yet.", ""])
    table = live.merge(backtest, on="slot", how="left")
    beat = int((table["skill"] > 0).sum())
    alerts = int((table["worse_p"] < 0.05).sum() + (table["coverage_p"] < 0.05).sum())
    lines += [
        f"Live forecasts beat persistence in {beat} of {len(table)} slots; {alerts} result(s) are flagged ⚠.",
        "",
        f"Backtest columns are the published method's walk-forward scores in the same season ({season}), "
        "before bias correction. ⚠ marks p < 0.05: worse than persistence, or a range holding too few days.",
        "",
        "## Accuracy",
        "",
        "| Slot | Days | Live MAE | Persistence | Live skill | Backtest MAE | Backtest skill | Live bias |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for row in table.itertuples():
        name = f"{TARGET_NAMES[row.target]} {row.label}"
        lines.append(
            f"| {name} | {row.days} | {_number(row.mae)} | {_number(row.persistence_mae)} | "
            f"{_percent(row.skill)}{_flag(row.worse_p)} | {_number(row.backtest_mae)} | "
            f"{_percent(row.backtest_skill)} | {_number(row.bias, 1)} |"
        )
    lines += [
        "",
        "## 80 % ranges",
        "",
        "| Slot | Range method | Live coverage | Backtest coverage |",
        "|---|---|---|---|",
    ]
    for row in table.itertuples():
        lines.append(
            f"| {TARGET_NAMES[row.target]} {row.label} | {row.range_method or '–'} | "
            f"{_share(row.coverage)}{_flag(row.coverage_p)} | {_share(row.backtest_coverage)} |"
        )
    lines += ["", "## Bias correction", ""]
    if bias.empty:
        lines.append("No scored forecast publishes an uncorrected value yet.")
    else:
        lines += [
            "| Slot | Days | Mean correction | MAE published | MAE uncorrected | Gain |",
            "|---|---|---|---|---|---|",
        ]
        for row in bias.itertuples():
            lines.append(
                f"| {TARGET_NAMES[row.target]} {row.label} | {row.days} | {_number(row.mean_correction, 1)} | "
                f"{_number(row.mae_published)} | {_number(row.mae_uncorrected)} | {_percent(row.gain)} |"
            )
    lines += ["", "## Models in service", ""]
    if service.empty:
        lines.append("No registry found.")
    else:
        lines += ["| Slot | Method | Trained to | Promoted | Range | Bias corr. | Newest decision |", "|---|---|---|---|---|---|---|"]
        for row in service.itertuples():
            lines.append(
                f"| {row.slot} | {row.method} | {row.train_end} | {row.promoted_at} | {row.range_method} | "
                f"{'yes' if row.bias_correction else 'no'} | {row.reason} |"
            )
    return "\n".join([*lines, ""])


def _json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text()) if path.exists() else {}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--start", help="First measured day to score (default: the first one)")
    parser.add_argument("--end", help="Last measured day to score (default: the newest one)")
    parser.add_argument("--out", type=Path, help="Also write the report to this file")
    args = parser.parse_args()

    data = Path(os.environ.get("PM25_DATA_DIR", "data"))
    models = Path(os.environ.get("PM25_MODELS_DIR", "models"))
    accuracy = pd.read_csv(data / GOLD / ACCURACY_FILENAME)
    history_path = data / GOLD / "forecast_history.csv"
    history = pd.read_csv(history_path) if history_path.exists() else pd.DataFrame()

    rows = scored_rows(accuracy, args.start, args.end)
    window = (
        (rows["period"].min().date().isoformat(), rows["period"].max().date().isoformat())
        if len(rows)
        else (args.start or "–", args.end or "–")
    )
    season = season_of(rows["period"]) if len(rows) else "cool_haze_nov_feb"
    report = render(
        live_scores(rows),
        backtest_scores(_json(models / "metrics.json"), season),
        bias_effect(rows, history),
        incumbents(_json(models / "registry.json")),
        season,
        window,
    )
    print(report)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(report)


if __name__ == "__main__":
    main()
