"""Would the same pipeline forecast Chiang Mai well?

Runs the Bangkok pipeline unchanged on Chiang Mai: Open-Meteo weather, air
quality and previous model runs at the city centre, and the city's Air4Thai
reference monitors on OpenAQ. Only two have PM2.5 since 2021 (Yupparaj
Wittayalai School and City Hall); their PM10 stopped in 2022 and 2023, so
PM10 is not forecast. With two stations the city value is their mean, and a
day with one station counts (Bangkok needs 5 of 10).

FIRMS fire counts are fetched over northern Thailand, Myanmar and Laos when
FIRMS_MAP_KEY is set; without it the models have no fire inputs.

    python experiments/chiang_mai.py --data-dir out/cm/data --models-dir out/cm/models --fetch
    python experiments/chiang_mai.py --data-dir out/cm/data --models-dir out/cm/models \\
        --as-of 2026-12-09 [--targets pm25 temp_c rh_pct] [--compare <bangkok models>/metrics.json]

Training writes the usual registry.json and metrics.json to --models-dir.
The summary sets each slot's walk-forward MAE beside persistence and, with
--compare, beside the same slot in Bangkok.
"""

from __future__ import annotations

import argparse
import json
import logging
import os
from pathlib import Path

import pandas as pd

import pm25.features as features
import pm25.firms as firms
import pm25.train as train
from pm25.config import Config
from pm25.features import daily_exogenous, daily_targets
from pm25.firms import backfill_firms, load_daily_fires
from pm25.ingest import AIR_QUALITY, WEATHER, OpenAQSensor, backfill_open_meteo, backfill_openaq, load_openaq, load_series
from pm25.layers import BRONZE, layer
from pm25.nwp import backfill_nwp, daily_nwp, load_nwp

# Tha Phae Gate, the centre of the old city.
LATITUDE, LONGITUDE = 18.7883, 98.9930
SENSORS = (
    OpenAQSensor(1304368, "pm25", 225579),  # Yupparaj Wittayalai School
    OpenAQSensor(1304220, "pm25", 225669),  # City Hall
)
# west,south,east,north: northern Thailand, eastern Myanmar and western Laos,
# where the dry-season burning around Chiang Mai happens.
FIRE_AREA = "96.5,16.5,102.5,22.0"


def fetch(data_dir: Path, config: Config) -> None:
    bronze = layer(data_dir, BRONZE)
    end = pd.Timestamp.now(tz="UTC").floor("h")
    for source, start in ((AIR_QUALITY, config.reference_start), (WEATHER, config.weather_start)):
        print(source.filename, backfill_open_meteo(source, bronze, LATITUDE, LONGITUDE, start, end))
    print("nwp", backfill_nwp(bronze, LATITUDE, LONGITUDE, config.weather_start, pd.Timestamp.now(tz="UTC")))
    print("openaq", backfill_openaq(bronze, config.openaq_api_key, config.openaq_start, end, sensors=SENSORS))
    if config.firms_map_key:
        firms.AREA = FIRE_AREA
        print("firms", backfill_firms(bronze, config.firms_map_key, config.firms_start, pd.Timestamp.now(tz="UTC")))
    else:
        print("FIRMS_MAP_KEY is not set: no fire inputs")


def inputs(data_dir: Path, as_of: pd.Timestamp) -> tuple[pd.DataFrame, pd.DataFrame]:
    bronze = layer(data_dir, BRONZE)
    features.MIN_STATIONS = {"pm25": 1, "pm10": 1}
    targets = daily_targets(load_openaq(bronze), as_of)
    fires = load_daily_fires(bronze)
    exogenous = daily_exogenous(
        load_series(bronze / AIR_QUALITY.filename),
        load_series(bronze / WEATHER.filename),
        as_of,
        fires if not fires.empty else None,
        daily_nwp(load_nwp(bronze), as_of),
    )
    return targets, exogenous


def summary(report: dict, compare: dict | None) -> None:
    rows = []
    for slot, item in report["daily"].items():
        overall = item["overall"]
        published = item["published_method"]
        row = {
            "slot": slot,
            "method": published,
            "n": overall[published]["n"],
            "mae": overall[published]["mae"],
            "persistence": overall["persistence"]["mae"],
            "skill": item["skill_vs_persistence"],
            "r2": overall[published]["r2"],
            "coverage": (item.get("range") or {}).get("coverage"),
        }
        if compare and slot in compare["daily"]:
            other = compare["daily"][slot]
            row["bkk_mae"] = other["overall"][other["published_method"]]["mae"]
            row["bkk_skill"] = other["skill_vs_persistence"]
        rows.append(row)
    print(pd.DataFrame(rows).round(3).to_string(index=False))
    for slot, item in report["daily"].items():
        if slot.startswith("pm25"):
            seasons = {
                name: round(values[item["published_method"]] / values["persistence"] - 1, 3)
                for name, values in item["by_season"].items()
                if values.get("persistence")
            }
            print(slot, "MAE vs persistence by season:", seasons)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data-dir", type=Path, required=True)
    parser.add_argument("--models-dir", type=Path, required=True)
    parser.add_argument("--fetch", action="store_true")
    parser.add_argument("--as-of", default=None)
    parser.add_argument("--targets", nargs="+", default=["pm25", "temp_c", "rh_pct"])
    parser.add_argument("--compare", type=Path)
    args = parser.parse_args()
    logging.basicConfig(level=logging.WARNING)

    config = Config.from_env()
    if args.fetch:
        if not config.openaq_api_key:
            raise SystemExit("OPENAQ_API_KEY is not set")
        fetch(args.data_dir, config)
        return

    as_of = pd.Timestamp(args.as_of) if args.as_of else pd.Timestamp.now(tz=features.TIMEZONE).normalize().tz_localize(None)
    targets, exogenous = inputs(args.data_dir, as_of)
    pm25 = targets["pm25"]
    print(f"PM2.5 days: {int(pm25.notna().sum())} of {len(pm25)} from {pm25.first_valid_index().date()}")
    train.ALL_TARGETS = tuple(args.targets)
    if "pm25" not in args.targets:
        train._save_plot = lambda *_: None  # The plot is of PM2.5 in 2 days.
    report = train.run_training(
        targets, exogenous, args.models_dir, pd.Timestamp.now(tz="UTC").isoformat(timespec="seconds"), as_of
    )
    compare = json.loads(args.compare.read_text()) if args.compare else None
    summary(report, compare)


if __name__ == "__main__":
    os.environ.setdefault("PYTHONHASHSEED", "0")
    main()
