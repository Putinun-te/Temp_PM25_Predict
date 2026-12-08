"""Can the space between stations be filled in well enough for a heat map?

The station map shows 20 monitors. A heat map colours the space between them,
so every pixel is an estimate made from stations around it. This checks how
good such an estimate is at a place with no monitor: each day, each station is
left out in turn and its daily mean is estimated from the others.

- city mean: the mean of the other stations, the same value everywhere
- nearest: the nearest other station
- idw p: inverse distance weighting, weights 1 / distance^p
- kriging: simple kriging of each station's difference from the city mean,
  with an exponential covariance (range in km, nugget as a share of the sill)

Distance-based methods are tuned on the days before the newest year and scored
on the newest year. Each estimate is scored on its error and on whether it
lands in the same colour band as the station measured.

    PM25_DATA_DIR=<copy of the data branch>/data python experiments/heat_map.py \\
        [--as-of 2026-12-07] [--forecasts]

With --forecasts it also scores the station forecasts the same way: the left-out
station's measured mean against the estimate made from the other stations'
forecasts, beside the station's own forecast.
"""

from __future__ import annotations

import argparse
import os
from pathlib import Path

import numpy as np
import pandas as pd

from pm25.features import MIN_HOURS_PER_DAY, TIMEZONE
from pm25.ingest import OPENAQ_SENSORS, PARAMETER, SENSOR, TIME, VALUE, load_openaq
from pm25.stations import LOCATIONS

PM25_EDGES = (15, 25, 37.5, 75)
MIN_STATIONS = 8
POWERS = (1.0, 2.0, 3.0)
RANGES_KM = (5.0, 10.0, 20.0, 40.0, 80.0)
NUGGETS = (0.0, 0.1, 0.3, 0.5)


def distances_km(lat: np.ndarray, lon: np.ndarray) -> np.ndarray:
    lat_r, lon_r = np.radians(lat), np.radians(lon)
    dlat = lat_r[:, None] - lat_r[None, :]
    dlon = lon_r[:, None] - lon_r[None, :]
    a = np.sin(dlat / 2) ** 2 + np.cos(lat_r[:, None]) * np.cos(lat_r[None, :]) * np.sin(dlon / 2) ** 2
    return 6371.0 * 2 * np.arcsin(np.sqrt(a))


def daily_stations(openaq: pd.DataFrame, parameter: str) -> pd.DataFrame:
    """Daily means per station (columns), Bangkok dates (rows), full days only."""
    sensors = {s.sensor_id: s.location_id for s in OPENAQ_SENSORS if s.parameter == parameter}
    frame = openaq[(openaq[PARAMETER] == parameter) & openaq[SENSOR].isin(sensors)]
    frame = frame.assign(
        date=frame[TIME].dt.tz_convert(TIMEZONE).dt.tz_localize(None).dt.normalize(),
        location=frame[SENSOR].map(sensors),
    )
    daily = frame.groupby(["date", "location"])[VALUE].agg(["mean", "count"])
    daily = daily[daily["count"] >= MIN_HOURS_PER_DAY]["mean"].unstack()
    return daily


def leave_one_out(values: np.ndarray, dist: np.ndarray, method: str, **params: float) -> np.ndarray:
    """Estimate each present station from the other present stations; NaN where absent."""
    out = np.full(values.shape, np.nan)
    present = ~np.isnan(values)
    for i in np.flatnonzero(present):
        others = present.copy()
        others[i] = False
        v = values[others]
        d = dist[i, others]
        if method == "mean":
            out[i] = v.mean()
        elif method == "nearest":
            out[i] = v[np.argmin(d)]
        elif method == "idw":
            w = 1.0 / np.maximum(d, 0.1) ** params["power"]
            out[i] = np.sum(w * v) / np.sum(w)
        elif method == "kriging":
            mean = v.mean()
            cov = np.exp(-dist[np.ix_(others, others)] / params["range_km"])
            cov = (1 - params["nugget"]) * cov + params["nugget"] * np.eye(len(v))
            k = (1 - params["nugget"]) * np.exp(-d / params["range_km"])
            out[i] = mean + k @ np.linalg.solve(cov, v - mean)
        else:
            raise ValueError(method)
    return out


def estimates(daily: pd.DataFrame, dist: np.ndarray, method: str, **params: float) -> pd.DataFrame:
    rows = [leave_one_out(row, dist, method, **params) for row in daily.to_numpy()]
    return pd.DataFrame(rows, index=daily.index, columns=daily.columns)


def score(actual: pd.DataFrame, estimate: pd.DataFrame) -> dict[str, float]:
    a = actual.to_numpy().ravel()
    e = estimate.to_numpy().ravel()
    keep = ~np.isnan(a) & ~np.isnan(e)
    a, e = a[keep], e[keep]
    band_a = np.digitize(np.round(a, 1), PM25_EDGES, right=True)
    band_e = np.digitize(np.round(e, 1), PM25_EDGES, right=True)
    return {
        "n": int(keep.sum()),
        "mae": float(np.mean(np.abs(e - a))),
        "rmse": float(np.sqrt(np.mean((e - a) ** 2))),
        "bias": float(np.mean(e - a)),
        "band_hit": float(np.mean(band_a == band_e)),
    }


def candidates() -> list[tuple[str, dict[str, float]]]:
    out: list[tuple[str, dict[str, float]]] = [("mean", {}), ("nearest", {})]
    out += [("idw", {"power": p}) for p in POWERS]
    out += [("kriging", {"range_km": r, "nugget": n}) for r in RANGES_KM for n in NUGGETS]
    return out


def label(method: str, params: dict[str, float]) -> str:
    if method == "idw":
        return f"idw p={params['power']:g}"
    if method == "kriging":
        return f"kriging {params['range_km']:g} km, nugget {params['nugget']:g}"
    return {"mean": "city mean", "nearest": "nearest"}[method]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--as-of", default=None, help="first date not scored (default: newest date + 1)")
    parser.add_argument("--forecasts", action="store_true")
    args = parser.parse_args()

    data = Path(os.environ.get("PM25_DATA_DIR", "data"))
    daily = daily_stations(load_openaq(data / "bronze"), "pm25")
    daily = daily[daily.notna().sum(axis=1) >= MIN_STATIONS]
    end = pd.Timestamp(args.as_of) if args.as_of else daily.index.max() + pd.Timedelta(days=1)
    daily = daily[daily.index < end]
    split = end - pd.Timedelta(days=365)
    lat = np.array([LOCATIONS[c][2] for c in daily.columns])
    lon = np.array([LOCATIONS[c][3] for c in daily.columns])
    dist = distances_km(lat, lon)
    off = dist[~np.eye(len(dist), dtype=bool)]
    print(f"{len(daily.columns)} stations, {len(daily)} days with >= {MIN_STATIONS}; "
          f"station spacing {off.min():.1f}-{off.max():.1f} km, nearest-neighbour median "
          f"{np.median(np.where(np.eye(len(dist), dtype=bool), np.inf, dist).min(axis=1)):.1f} km")

    tune, test = daily[daily.index < split], daily[daily.index >= split]
    results = []
    for method, params in candidates():
        results.append({
            "method": label(method, params),
            "kind": method,
            **{f"tune_{k}": v for k, v in score(tune, estimates(tune, dist, method, **params)).items()},
            **{f"test_{k}": v for k, v in score(test, estimates(test, dist, method, **params)).items()},
            "params": params,
        })
    table = pd.DataFrame(results)
    best = table.loc[table.groupby("kind")["tune_mae"].idxmin()]
    print(f"\nTuned on {tune.index.min().date()}..{tune.index.max().date()}, "
          f"scored on {test.index.min().date()}..{test.index.max().date()}")
    cols = ["method", "tune_mae", "test_n", "test_mae", "test_rmse", "test_bias", "test_band_hit"]
    print(best[cols].sort_values("test_mae").round(3).to_string(index=False))

    # Seasonal split of the winner and the city mean on the test year.
    winner = best.sort_values("tune_mae").iloc[0]
    est = estimates(test, dist, winner["kind"], **winner["params"])
    base = estimates(test, dist, "mean")
    burning = test.index.month.isin([12, 1, 2, 3, 4])
    print(f"\nTest year by season, {winner['method']} vs city mean:")
    for name, mask in (("Dec-Apr", burning), ("May-Nov", ~burning)):
        s, b = score(test[mask], est[mask]), score(test[mask], base[mask])
        print(f"  {name}: MAE {s['mae']:.2f} vs {b['mae']:.2f}, band hit {s['band_hit']:.3f} vs {b['band_hit']:.3f}")
    print("\nPer station (test year), MAE winner / city mean:")
    per = pd.DataFrame({
        "name": [LOCATIONS[c][0][:32] for c in test.columns],
        "winner": (est - test).abs().mean().to_numpy(),
        "city_mean": (base - test).abs().mean().to_numpy(),
    }, index=test.columns)
    print(per.round(2).sort_values("winner").to_string())

    if args.forecasts:
        history = pd.read_csv(data / "gold" / "station_forecast_history.csv")
        history = history[history["target"] == "pm25"]
        all_daily = daily_stations(load_openaq(data / "bronze"), "pm25")
        print("\nStation forecasts (from station_forecast_history.csv), by label:")
        for lab, group in history.groupby("label", sort=False):
            fc = group.pivot_table(index="period", columns="location_id", values="forecast")
            fc.index = pd.to_datetime(fc.index)
            fc = fc.reindex(columns=daily.columns)
            measured = all_daily.reindex(index=fc.index, columns=daily.columns)
            fc = fc[measured.notna().sum(axis=1) >= MIN_STATIONS]
            measured = measured.loc[fc.index]
            if fc.empty:
                continue
            own = score(measured, fc)
            interp = score(measured, estimates(fc, dist, winner["kind"], **winner["params"]))
            mean = score(measured, estimates(fc, dist, "mean"))
            print(f"  {lab}: {len(fc)} days; own forecast MAE {own['mae']:.2f}, "
                  f"{winner['method']} of others {interp['mae']:.2f}, city mean of others {mean['mae']:.2f}; "
                  f"band hit {own['band_hit']:.3f} / {interp['band_hit']:.3f} / {mean['band_hit']:.3f}")


if __name__ == "__main__":
    main()
