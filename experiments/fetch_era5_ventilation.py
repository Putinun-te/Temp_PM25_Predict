"""Download ERA5 boundary layer height and wind for Bangkok and save daily ventilation values.

Open-Meteo keeps no archive of boundary layer height *forecasts* (Previous Runs and
Historical Forecast return nulls for every model), so these are reanalysis values:
what the atmosphere actually did. Using them as features gives an upper bound on
what a forecast of ventilation could add.

    python experiments/fetch_era5_ventilation.py out/era5_vent.csv --end 2026-11-28
"""

import argparse
import time

import pandas as pd
import requests

URL = "https://archive-api.open-meteo.com/v1/archive"
BANGKOK = {"latitude": 13.7563, "longitude": 100.5018}


def fetch_year(year: int, end: str) -> pd.DataFrame:
    last = min(f"{year}-12-31", end)
    params = {
        **BANGKOK,
        "hourly": "boundary_layer_height,wind_speed_10m",
        "wind_speed_unit": "ms",
        "start_date": f"{year}-01-01",
        "end_date": last,
        "timezone": "Asia/Bangkok",
    }
    for attempt in range(4):
        response = requests.get(URL, params=params, timeout=180)
        if response.ok:
            break
        time.sleep(30 * (attempt + 1))
    response.raise_for_status()
    return pd.DataFrame(response.json()["hourly"])


def daily_ventilation(hourly: pd.DataFrame) -> pd.DataFrame:
    hourly = hourly.assign(time=pd.to_datetime(hourly["time"]))
    hourly["vent"] = hourly["boundary_layer_height"] * hourly["wind_speed_10m"]
    hourly["date"] = hourly["time"].dt.floor("D")
    hour = hourly["time"].dt.hour
    return pd.DataFrame(
        {
            "blh_max": hourly.groupby("date")["boundary_layer_height"].max(),
            "blh_night": hourly[~hour.between(7, 19)].groupby("date")["boundary_layer_height"].mean(),
            "vent_day": hourly[hour.between(9, 17)].groupby("date")["vent"].mean(),
            "vent_mean": hourly.groupby("date")["vent"].mean(),
        }
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("output")
    parser.add_argument("--start-year", type=int, default=2021)
    parser.add_argument("--end", required=True, help="last date, YYYY-MM-DD")
    args = parser.parse_args()
    years = range(args.start_year, int(args.end[:4]) + 1)
    daily = daily_ventilation(pd.concat([fetch_year(year, args.end) for year in years]))
    daily.to_csv(args.output)
    print(daily.describe().round(0))


if __name__ == "__main__":
    main()
