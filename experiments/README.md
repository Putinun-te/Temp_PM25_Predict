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

## Against CAMS (started 2026-12-02, too few days to judge)

Does the model beat CAMS, the European global air quality forecast, for Bangkok? The daily run has archived each morning's CAMS PM2.5 forecast for today and tomorrow since 14 November 2026. Both forecasts are issued in the morning and scored against the same measured city daily median. CAMS is also scored with its own mean error removed, using only days measured before each forecast was issued, which a CAMS user could have done.

```bash
python experiments/compare_cams.py --out out/cams_days.csv
```

First look, 17 days (14 November to 1 December 2026), µg/m³:

| Day | Our MAE | CAMS MAE | CAMS mean error | Persistence MAE | Days ours was closer |
|---|---|---|---|---|---|
| Today | 2.65 | 5.43 | −1.85 | 3.77 | 71 % |
| Tomorrow | 5.42 | 5.24 | −1.46 | 4.81 | 47 % |

On the 9 to 10 days where CAMS could be corrected for its bias, ours had 1.97 against 4.13 today and 4.18 against 4.65 tomorrow. Today is a clear lead: the model knows yesterday's measured value, and CAMS runs low on average yet swings wide on single days (33.5 forecast against 16.7 measured on 18 November). Tomorrow is level, and in this window the model ran high for about a week (20 to 26 November), which the live accuracy page also shows. Seventeen days of one season say little. Rerun once about 60 days have both forecasts, around the end of January 2027, before deciding whether CAMS goes in as a feature (planned for February).

**A plain mix, fixed on 21 December 2026.** Second look, 36 days to 20 December: today 3.48 for ours against 4.70 for CAMS, tomorrow 6.12 against 5.62. On the days where CAMS could be corrected, the average of our forecast and the corrected CAMS one did better than either:

| Day | Days | Half and half | Ours | Corrected CAMS | Persistence | Days the mix was closer than ours |
|---|---|---|---|---|---|---|
| Today | 29 | 3.11 | 3.45 | 4.18 | 4.23 | 48 % |
| Tomorrow | 28 | 4.55 | 5.92 | 5.56 | 5.99 | 71 % |

These are the days the idea came from, four weeks around one turn of the season, so they do not count as a test. The 50 % share is now fixed in `compare_cams.py`, which scores days from 23 December separately, the first whose forecasts were all issued afterwards. Nothing published uses the mix. The model it is compared with also changed on 21 December (PM2.5 tomorrow is now anchored to the last measured value), so the gain may be smaller. Decide at the end of January 2027 from the new days alone.


## PM bias correction (2026-12-07, adopted per slot)

Would the temperature rule (add half the mean error of the last 30 scored days) fix PM forecasts that run high for weeks in a cleaner season? `pm_bias_correction.py` makes the walk-forward forecasts of every PM2.5 and PM10 candidate and baseline at every horizon, applies five variants (none, half or full of 30 days, half of 14 or 60 days), each origin using only errors measured by then, and prints MAE over all folds, the newest year, the burning seasons, each year, and 15 November to 4 December 2026.

    PM25_DATA_DIR=data python experiments/pm_bias_correction.py --cache out/pm_bias_predictions.csv

Half of 30 days lowered MAE over all folds for all 40 models of the level or the change and raised it for the blends; most models lost in 2022 and 2023 and gained from 2024. Pipeline: a PM slot is corrected when its published method gains over all folds and over the newest year (see the README, "PM bias correction, per slot").

## PM bias correction when the season turns (2026-12-14, current rule kept)

November 2026 was the cleanest on record, so the corrected PM slots learned to lower their forecasts. From 7 December the air turned dirty within days (PM2.5 36 µg/m³ on 10 and 11 December), the forecasts ran low, and the correction pushed them lower. From 7 to 13 December, PM2.5 two days after today: published MAE 13.0, the same forecasts without the correction 9.9, persistence 9.6; PM10 two days after today 16.9, 13.5 and 11.1. Two to six scored days per slot. The health check flagged these slots against persistence.

The errors of models replaced at a retrain were not the cause: the current models' own walk-forward correction over the same days was −1.8 to −3.0 µg/m³, as large as the published one. `pm_bias_lag.py` scores the published method of each PM slot (registry of 14 December) with the current rule and five others: none, half of 14 or 7 days, the current rule only when the 30-day and 7-day means agree in sign (`guard`), and half the smaller of the two when they agree (`min_agree`).

    PM25_DATA_DIR=<copy>/data python experiments/pm_bias_correction.py --cache out/pm_bias_predictions.csv
    python experiments/pm_bias_lag.py --cache out/pm_bias_predictions.csv --registry <copy>/models/registry.json

Median change in MAE against the current rule over the 14 PM slots, data to 13 December 2026:

| variant | all folds | newest year | 15 Nov–15 Jan | from 7 Dec 2026 |
|---|---|---|---|---|
| none | +0.1 % | +3.1 % | −1.6 % | −6.4 % |
| half of 14 days | +2.1 % | +2.8 % | +2.5 % | −1.7 % |
| half of 7 days | +4.3 % | +5.5 % | +5.1 % | −1.4 % |
| guard | +0.3 % | +1.0 % | −0.2 % | −0.4 % |
| min_agree | −0.0 % | +1.2 % | −0.6 % | −1.1 % |

No variant beat the current rule over all folds and the newest year together, which is what the pipeline asks before it corrects a slot. Shorter windows were worse everywhere but the last week. Turning the correction off helps the start of the season mostly through the blends, which are not corrected anyway; in the 7 corrected slots the correction helped or tied there in earlier years (PM2.5 today 4.23 against 4.38, PM10 tomorrow 8.78 against 9.23). A correction that follows past errors cannot see a season turn coming, and a sharp turn right after the cleanest month on record is the worst case for it. It fades as the dirty days fill the 30-day window: the published correction for PM2.5 two days after today went from −3.3 on 7 December to −1.7 on 14 December. Not changed.

## Season anomaly (2026-12-08, rejected)

The bias correction only starts once 15 days of errors are in. Would the models do better if they were told up front how this season compares with earlier ones? `season_anomaly.py` adds, for PM2.5 and PM10, the usual level on the target day (the mean of the same ±15 days of the year in seasons at least 180 days back) and the last 30 days minus the usual level of those days, then makes the walk-forward forecasts of every PM candidate at every horizon with and without them (`anomaly`), and with the 30-day gap alone (`anomaly_only`). Each is scored raw and with the published bias correction on top.

    PM25_DATA_DIR=<copy of the data branch>/data python experiments/season_anomaly.py --as-of 2026-12-07 --cache out/season_anomaly.csv

On 7 December the gap was clear (PM2.5 −5.4 µg/m³ on 15 November), but the models did not use it well. Over all folds both variants raised MAE for nearly every model (median +1.9 % and +1.4 %; better in 1 and 3 of 56), on the newest year (+2.6 %, +2.3 %) and over 15 November to 4 December (+4.4 %, +5.1 %). With the bias correction on top they still lost (median +0.8 %, +0.6 %). Four seasons are likely too few to learn how a gap in one month carries into the next, and gaps in the station record leave the 30-day mean missing on some of the days that matter (1 December 2024 and 2025). Not in the code.

## Quantile ranges (2026-12-08, adopted per slot)

The published ranges are the forecast ± a width from past errors (per season, per band of forecast level, or from the last 90 days), the same on an easy day as on a hard one. `quantile_ranges.py` rebuilds each daily slot's published forecast walk-forward (bias correction included) and fits gradient boosting models of the 10 % and 90 % quantiles, walk-forward too, in two ways: of the value itself (`direct`) and of the published forecast's error, added back to it (`residual`). Each is also tried widened by the 80 % quantile of how far outside the band the outcomes of the last 365 days fell, using only outcomes known at each origin (`+ conformal`). All are scored on the newest year beside every method the pipeline tries, and against the method the pipeline would have chosen a year earlier.

    PM25_DATA_DIR=<copy of the data branch>/data python experiments/quantile_ranges.py \
        --registry <copy>/models/registry.json --as-of 2026-12-07 --cache out/quantile_ranges.csv

Raw quantile models under-covered (direct 56 to 71 %, residual about 70 %). `residual + conformal` held 77 to 85 % in all 28 slots and lowered the interval score in 18 of them plus PM10 today (median −2.3 %): about −7 % for PM, whose ranges held 86 to 90 %, near zero for the weather, and worse for PM2.5 in 2 to 4 days (+3 to +8 %). `direct + conformal`: median −1.4 %, better in 15. Pipeline: `quantile` is one more method in the per-slot choice (see the README, "Quantile ranges, per slot"), so PM2.5 in 2 to 4 days keeps level bands.

## Heat map between stations (2026-12-09, adopted on the dashboard)

The station map colours the space between the 20 stations. `heat_map.py` asks how good an estimate is at a place with no monitor: each day, each station is left out in turn and its daily PM2.5 mean is estimated from the others. Distance methods are tuned on the days before the newest year and scored on the newest year (6,591 station-days to 6 December 2026).

    PM25_DATA_DIR=<copy of the data branch>/data python experiments/heat_map.py --as-of 2026-12-07 --forecasts

| Estimate at a left-out station | MAE (µg/m³) | RMSE | Same colour band |
|---|---|---|---|
| Inverse distance, power 2 | 3.42 | 4.70 | 71.9 % |
| Kriging, 5 km range, nugget 0.3 (tuned) | 3.46 | 4.72 | 71.7 % |
| One city mean everywhere | 3.63 | 4.97 | 70.5 % |
| Nearest station | 4.35 | 5.83 | 64.7 % |

Filling in by distance beats a flat city value by about 6 % in both seasons (December to April 4.30 against 4.54) but not by much: most of the day-to-day spread is shared across the city, and some stations sit apart from their neighbours (Seacon Square 8.3, Sukhothai Thammathirat 6.6). Kriging does no better than inverse distance, so the dashboard uses inverse distance, power 2, fading out from 6 to 10 km from the nearest station (most stations have another within 5 km). With station forecasts (three weeks so far), a station's own forecast beat the estimate from its neighbours' forecasts on every horizon, so the map keeps each station's own value on its marker.

## Chiang Mai (2026-12-09, paused: multi-city support not built)

Would the same pipeline forecast Chiang Mai? `chiang_mai.py` runs it unchanged on Open-Meteo at the old city centre and the city's Air4Thai monitors. Only two have PM2.5 since 2021 (Yupparaj Wittayalai School, City Hall; correlation 0.97); their PM10 stopped in 2022 and 2023, and the other monitors nearby are low-cost AirGradient sensors. Both stations drop out together, so the city has a value on 1,305 of 2,049 days (2023 is missing 276 days, including most of February and March). The burning season is far worse than in Bangkok: April averages 67 µg/m³, the worst day was 227.

    python experiments/chiang_mai.py --data-dir out/cm/data --models-dir out/cm/models --fetch   # FIRMS too when FIRMS_MAP_KEY is set
    python experiments/chiang_mai.py --data-dir out/cm/data --models-dir out/cm/models --as-of 2026-12-09 \
        --targets pm25 --compare <Bangkok models>/metrics.json

FIRMS fire counts come from `FIRE_AREA` (northern Thailand, Myanmar and Laos), from April 2021; March and April bring about 100,000 fire points a month. Both runs below use the same data, with and without the FIRMS file. Walk-forward MAE of the best model:

| Slot | Persistence | Without fires | With fires | With fires vs persistence | Bangkok |
|---|---|---|---|---|---|
| PM2.5 today | 3.79 | 3.69 | 3.61 | −5 % | −15 % |
| PM2.5 tomorrow | 5.75 | 5.36 | 5.25 | −9 % | −18 % |
| PM2.5 in 2 days | 7.21 | 6.51 | 6.36 | −12 % | −26 % |
| PM2.5 in 4 days | 8.49 | 7.46 | 7.51 | −12 % | −25 % |
| PM2.5 in 6 days | 8.96 | 7.86 | 8.03 | −10 % | −24 % |

March to May only (without fires / with fires / persistence): today 7.38 / 7.15 / 7.37, tomorrow 10.95 / 10.66 / 11.44, in 2 days 13.64 / 13.23 / 15.04, in 4 days 16.30 / 16.55 / 18.41, in 6 days 17.59 / 18.22 / 19.65.

- Fire counts help by 2–3 % up to 2 days ahead and not at all after. They are not what Chiang Mai is missing. The likelier limits are the data: two stations that drop out together, and 2023 lost most of its burning season.
- With fires, the best models beat persistence in March to May by 3–12 % in every slot. What the pipeline publishes does not: its selection rule, tuned on Bangkok, keeps the 7-day mean in 2 days (MAE 7.83, worse than persistence) in both runs, and without fires in 3 and 4 days as well. A Chiang Mai profile would need its own rule.
- Temperature and humidity are as good as in Bangkok (temperature tomorrow 0.61 °C, humidity 3.4 %).

Decision (2026-12-10): paused. A city profile, per-city data and models, a workflow matrix and a city switch in the API and dashboard cost more than a PM2.5 forecast this close to persistence is worth. Worth reopening with more Chiang Mai stations or a selection rule tuned per city.

## Anchoring PM to the last measured value (2026-12-21, adopted as candidates)

Over the 30 days to 19 December 2026, PM2.5 and PM10 forecasts for one to three days after today lost to repeating the last measured value, by 9 to 30 %. Would a share of that value help the models? `anchor_to_last.py` makes the walk-forward forecasts of every candidate in those six slots, mixes in 0, 25 or 50 % of the last value, and then replays the pipeline's weekly choice over the newest two years, with and without the 25 % versions among the candidates, using only days measured by then.

```bash
python experiments/anchor_to_last.py --cache out/anchor
```

MAE of the weekly choice (µg/m³), with the 95 % range of the change from 14-day blocks:

| Slot | Without | With | Change | 95 % range | Newest year | Last 30 days |
|---|---|---|---|---|---|---|
| PM2.5 tomorrow | 4.48 | 4.15 | −7.3 % | −12.3 to −2.5 | −7.4 % | −19.4 % |
| PM2.5 in 2 days | 4.81 | 4.74 | −1.5 % | −3.3 to +0.4 | −2.3 % | −8.1 % |
| PM2.5 in 3 days | 4.52 | 4.50 | −0.4 % | −0.5 to +0.2 | −0.6 % | −5.5 % |
| PM10 tomorrow | 5.90 | 5.56 | −5.8 % | −13.4 to +3.1 | +2.2 % | −16.2 % |
| PM10 in 2 days | 6.49 | 6.26 | −3.5 % | −8.2 to +1.3 | −2.1 % | −10.1 % |
| PM10 in 3 days | 6.33 | 6.04 | −4.5 % | −9.3 to −0.5 | −6.0 % | −13.6 % |

Better in all six slots, though only two ranges leave out zero. A quarter beats half over all folds for most models; half would have been better in the last 30 days, which is the month the question came from, so it was not chosen. The 25 % itself was set after looking at the whole history, so expect a little less than the table. Three of the six slots (PM2.5 in 2 and 3 days, PM10 in 3 days) would still have lost to the last value over those 30 days.

The replay leaves out two parts of the pipeline: the rule that keeps a published model, and the bias correction. Running the real training step on the data of 21 December published an anchored model in all six slots.

## A per-slot test for the temperature correction (2026-12-21, rejected)

Temperature is always corrected; a PM slot is corrected only when that lowers MAE over all folds and over the newest year. In the training run of 21 December 2026 temperature tomorrow and two days after today would have failed that test (newest year 0.612 → 0.616 and 0.777 → 0.781 °C), and live the correction had raised the MAE for tomorrow from 0.71 to 0.85 °C over 22 scored days. Should temperature pass the same test? `temp_bias_gate.py` repeats the test every week from the third year on, with only the errors measured by then.

```bash
python experiments/temp_bias_gate.py --cache out/temp_bias
```

Mean MAE over seven horizons and two models (°C, 959 to 965 days each): never corrected 0.778, always 0.734, gated 0.737. The gate was worse than always correcting in 12 of 14 cases and better in one, by a small margin (95 % range of the difference from 14-day blocks −0.0001 to +0.0057). Always correcting beat never correcting in all 14. A likely reason is that the test switches the correction off after a bad stretch, when it is about to pay again. So temperature stays always corrected. The live loss came from another fault, a new model corrected for the errors of the one it replaced, which the saved `bias_errors` address.

## First-month live report (script ready 2026-12-11, run after the 12–13 December retrain)

How did the published daily city forecasts do live, against what the backtest promised? `live_report.py` reads the live scores, the published history, the training metrics and the registry, and writes one Markdown report: live MAE and skill over persistence next to the backtest in the same season, live and backtest coverage of the 80 % ranges, what the bias correction changed on rows that publish the uncorrected value, and the model in service per slot with the newest retrain's decision.

```bash
git worktree add ../pm25-data data   # or any checkout of the data branch
PM25_DATA_DIR=../pm25-data/data PM25_MODELS_DIR=../pm25-data/models \
    python experiments/live_report.py --out out/live_report.md
python experiments/live_skill_chart.py out/live_report.md docs/media/live-skill.png   # the figure in docs/case-study.md
```

A dry run on the data up to 9 December: live forecasts beat persistence in 18 of 28 slots; PM2.5 and PM10 two and three days ahead are worse (the bias correction only started on 7 December), and the temperature range for tomorrow held 54 %. On the 11 days that publish both values, the temperature correction for tomorrow raised the MAE from 0.63 to 0.85 °C; too few days to act on, but worth checking in the real report.

## Burning season summary (script ready 2026-12-04, run after April 2027)

How well did the live forecasts warn of days over the PM2.5 standard (37.5 µg/m³) during the 2026–27 season, and what were the worst forecasts leaning on? The script reads the published history and the measured city daily values and prints three tables:

- for each lead (0 = same day, 1 = tomorrow, up to 6 days ahead): days over the standard, how many were warned of, misses, false alarms and the MAE. A forecast warns when its published chance of exceeding the standard is at least 50 %; rows from before that chance was recorded (until late November 2026) warn when the forecast itself is over the standard;
- for each day over the standard, the longest lead from which every forecast for that day warned (`warned_from`, −1 when even the same-day forecast missed);
- the worst forecasts for tomorrow with their published drivers, and the mean part of each group in those misses against every forecast with drivers (drivers were published from 3 December 2026).

```bash
python experiments/season_summary.py --start 2026-11-01 --end 2027-04-30 --out out/season_days.csv
```

`--target pm10` scores PM10 against 120 µg/m³. As of 3 December no day had been over the standard, so the tables are empty for now; the season peaks from January to March.
