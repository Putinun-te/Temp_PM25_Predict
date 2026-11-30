# Experiments

Scripts behind the experiments recorded in the main [README](../README.md) model card, kept so a result can be checked or rerun when the data has grown. They import the `pm25` package but are not part of the pipeline: nothing here runs in GitHub Actions, and the tests do not cover them.

Experiments from before November 2026 (wind-weighted fire power, CAMS dust, the weather forecast features and others) were run as one-off notebooks and survive only as their recorded results.

## Setup

Use the published data, not a local copy that may be stale:

```bash
git worktree add --detach state origin/data
export PM25_DATA_DIR=state/data PM25_MODELS_DIR=state/models
mkdir -p out
```

`out/` and `state/` are not committed.

## Ventilation (2026-11-30, rejected)

Does a lower boundary layer or weaker wind, which trap dust near the ground, add anything the features do not already capture?

```bash
python experiments/fetch_era5_ventilation.py out/era5_vent.csv --end 2026-11-28
python experiments/ventilation.py out/era5_vent.csv out/frames --as-of 2026-11-30
```

The walk-forward run takes about an hour on eight cores. Frames are saved per slot, so an interrupted run resumes. Best of the two models per slot, change in MAE against the production features:

| Slot | All folds, lag | All folds, target day | Newest year, lag | Newest year, target day |
|---|---|---|---|---|
| PM2.5 today | +0.3 % | 0.0 % | −3.8 % | −2.7 % |
| PM2.5 tomorrow | +0.1 % | −0.1 % | +3.5 % | +0.3 % |
| PM2.5 in 3 days | +1.6 % | −0.1 % | +3.2 % | −1.0 % |
| PM2.5 in 5 days | −0.9 % | −1.5 % | +0.6 % | −1.0 % |
| PM10 today | −0.3 % | +1.3 % | −3.5 % | +4.5 % |
| PM10 tomorrow | −0.1 % | +0.3 % | +0.7 % | +7.8 % |
| PM10 in 3 days | +0.3 % | +0.4 % | +2.8 % | +1.9 % |
| PM10 in 5 days | +0.2 % | +0.8 % | +1.6 % | +4.5 % |

"Target day" uses the reanalysis value for the day being forecast, which no forecast could know. Even that changes nothing beyond noise, so the features were not added. Open-Meteo has no archive of past boundary layer height forecasts, so a realistic version could not be tested anyway.

## Adaptive ranges (2026-11-30, rejected)

Needs the frames from the ventilation run.

```bash
python experiments/adaptive_ranges.py out/frames
```

Mean over 14 slots (PM2.5 and PM10 at four horizons, temperature and humidity at three), newest year:

| Method | Coverage | Worst 30 days | Share of 30-day windows under 65 % | Interval score |
|---|---|---|---|---|
| ACI, gamma 0.02 | 0.79 | 0.53 | 0.15 | 17.7 |
| By forecast level | 0.82 | 0.60 | 0.09 | 17.0 |
| By season | 0.82 | 0.56 | 0.15 | 17.8 |
| Newest 90 days | 0.77 | 0.43 | 0.21 | 18.6 |

ACI aims closest to 80 % but loses to the level ranges on interval score and does not stop coverage dropping for a month at a time. Added to the real range selection with the weekly refit the pipeline uses, it won no slot. Lower interval score is better.
