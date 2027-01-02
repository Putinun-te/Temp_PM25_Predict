# Bangkok PM2.5 and PM10 forecast, 2027-01-02

Generated 2027-01-02T07:44:40+07:00 from station data up to 2027-01-01. Status: ok.

## Daily mean air quality (µg/m³)

| Day | Date | PM2.5 | PM2.5 range | PM2.5 method | PM10 | PM10 range | PM10 method |
|---|---|---|---|---|---|---|---|
| Today | 2027-01-02 | 48.3 | 39.0 to 52.7 | gradient boosting | 63.6 | 53.3 to 72.4 | random forest |
| Tomorrow | 2027-01-03 | 42.1 | 31.5 to 52.7 | random forest anchored | 56.8 | 43.7 to 69.9 | gradient boosting anchored |
| In 2 days | 2027-01-04 | 42.1 | 31.7 to 52.6 | gradient boosting anchored | 55.4 | 44.3 to 66.6 | gradient boosting anchored |
| In 3 days | 2027-01-05 | 37.7 | 26.0 to 49.3 | gradient boosting anchored | 54.4 | 40.9 to 67.9 | gradient boosting anchored |
| In 4 days | 2027-01-06 | 34.5 | 23.1 to 39.4 | random forest blend | 52.2 | 36.0 to 56.4 | random forest blend |
| In 5 days | 2027-01-07 | 33.8 | 22.0 to 36.8 | random forest blend | 51.0 | 32.7 to 58.3 | random forest blend |
| In 6 days | 2027-01-08 | 34.5 | 25.5 to 37.9 | random forest blend | 50.8 | 35.0 to 61.4 | random forest blend |

## Daily weather

Our forecast is trained on Open-Meteo history. TMD is the Thai Meteorological Department's own 3 km model, shown as an independent reference.

| Day | Date | Temperature °C | Range | Method | Humidity % | Range | Method | TMD temperature °C (min to max) | TMD humidity % |
|---|---|---|---|---|---|---|---|---|---|
| Today | 2027-01-02 | 29.7 | 28.6 to 30.7 | gradient boosting change | 49.8 | 44.9 to 57.4 | gradient boosting | 28.5 (23.6 to 33.5) | 49.6 |
| Tomorrow | 2027-01-03 | 28.8 | 27.7 to 29.9 | random forest | 55.8 | 48.1 to 66.1 | gradient boosting change | 28.8 (24.4 to 33.1) | 48.6 |
| In 2 days | 2027-01-04 | 29.0 | 27.7 to 30.3 | gradient boosting | 58.6 | 50.3 to 66.9 | random forest | n/a | n/a |
| In 3 days | 2027-01-05 | 28.4 | 27.1 to 29.7 | random forest | 58.3 | 48.4 to 68.3 | random forest | n/a | n/a |
| In 4 days | 2027-01-06 | 28.0 | 26.4 to 29.7 | gradient boosting | 57.0 | 47.3 to 66.6 | gradient boosting | n/a | n/a |
| In 5 days | 2027-01-07 | 27.2 | 25.5 to 28.6 | random forest | 56.9 | 48.6 to 65.1 | gradient boosting | n/a | n/a |
| In 6 days | 2027-01-08 | 26.3 | 24.5 to 28.1 | gradient boosting | 52.5 | 43.3 to 61.8 | random forest | n/a | n/a |

## Monthly mean

| Month | PM2.5 µg/m³ | PM2.5 range | PM10 µg/m³ | PM10 range | Temperature °C | Humidity % | Method |
|---|---|---|---|---|---|---|---|
| 2027-02 | 29.7 | 24.7 to 34.8 | 44.9 | 36.9 to 53.0 | 28.8 | 69.5 | climatology |
| 2027-03 | 24.8 | 19.6 to 30.0 | 38.1 | 29.8 to 46.5 | 29.8 | 69.9 | climatology |
| 2027-04 | 25.8 | 21.4 to 30.3 | 39.4 | 30.8 to 48.0 | 30.7 | 69.9 | climatology |

## Out-of-sample check

Walk-forward results over all past folds. Skill is the share of persistence error removed.

| Forecast | Published method | Best model MAE | Persistence MAE | Skill | Decision |
|---|---|---|---|---|---|
| PM2.5 today | gradient boosting | 3.10 | 3.49 | 11% | promoted: beats every baseline and the previous model (random_forest_change had the lower MAE over all folds but failed the gate) |
| PM2.5 tomorrow | random forest anchored | 4.24 | 5.33 | 20% | kept: only 7 days are unseen by the current model |
| PM2.5 in 2 days | gradient boosting anchored | 4.51 | 6.10 | 26% | kept: only 7 days are unseen by the current model |
| PM2.5 in 3 days | gradient boosting anchored | 4.56 | 6.39 | 29% | kept: only 7 days are unseen by the current model |
| PM2.5 in 4 days | random forest blend | 4.97 | 6.51 | 24% | promoted: beats every baseline (dropped the published random_forest_blend: MAE 4.55 against 4.32 for seasonal7 on 14 days it never trained on) (random_forest had the lower MAE over all folds but failed the gate) |
| PM2.5 in 5 days | random forest blend | 5.09 | 6.57 | 23% | promoted: beats every baseline and the previous model |
| PM2.5 in 6 days | random forest blend | 5.07 | 6.66 | 24% | promoted: beats every baseline (dropped the published random_forest_blend: MAE 4.73 against 4.32 for persistence on 14 days it never trained on) (random_forest had the lower MAE over all folds but failed the gate) |
| PM10 today | random forest | 4.68 | 4.91 | 5% | promoted: beats every baseline and the previous model (random_forest_change had the lower MAE over all folds but failed the gate) |
| PM10 tomorrow | gradient boosting anchored | 6.09 | 7.47 | 18% | kept: only 7 days are unseen by the current model |
| PM10 in 2 days | gradient boosting anchored | 6.59 | 8.52 | 23% | kept: only 7 days are unseen by the current model |
| PM10 in 3 days | gradient boosting anchored | 6.72 | 9.03 | 26% | kept: only 7 days are unseen by the current model |
| PM10 in 4 days | random forest blend | 7.20 | 9.20 | 22% | kept: candidate does not beat the previous model |
| PM10 in 5 days | random forest blend | 7.32 | 9.19 | 20% | promoted: beats every baseline (dropped the published random_forest_blend: MAE 5.04 against 4.71 for seasonal7 on 14 days it never trained on) |
| PM10 in 6 days | random forest blend | 7.42 | 9.36 | 21% | promoted: beats every baseline and the previous model (gradient_boosting_blend had the lower MAE over all folds but failed the gate) |
| Temperature today | gradient boosting change | 0.48 | 0.60 | 19% | promoted: beats every baseline and the previous model |
| Temperature tomorrow | random forest | 0.63 | 0.87 | 27% | promoted: beats every baseline and the previous model (gradient_boosting had the lower MAE over all folds but failed the gate) |
| Temperature in 2 days | gradient boosting | 0.72 | 1.00 | 28% | promoted: beats every baseline and the previous model (gradient_boosting_change had the lower MAE over all folds but failed the gate) |
| Temperature in 3 days | random forest | 0.76 | 1.07 | 28% | kept: candidate does not beat the previous model |
| Temperature in 4 days | gradient boosting | 0.80 | 1.12 | 28% | kept: candidate does not beat the previous model |
| Temperature in 5 days | random forest | 0.80 | 1.15 | 30% | kept: candidate does not beat the previous model |
| Temperature in 6 days | gradient boosting | 0.84 | 1.17 | 28% | kept: only 7 days are unseen by the current model |
| Humidity today | gradient boosting | 2.86 | 3.46 | 17% | promoted: beats every baseline and the previous model (gradient_boosting_change had the lower MAE over all folds but failed the gate) |
| Humidity tomorrow | gradient boosting change | 3.52 | 4.91 | 28% | promoted: beats every baseline and the previous model |
| Humidity in 2 days | random forest | 3.95 | 5.66 | 30% | promoted: beats every baseline and the previous model |
| Humidity in 3 days | random forest | 4.18 | 6.03 | 31% | promoted: beats every baseline and the previous model |
| Humidity in 4 days | gradient boosting | 4.53 | 6.35 | 29% | promoted: beats every baseline and the previous model (random_forest had the lower MAE over all folds but failed the gate) |
| Humidity in 5 days | gradient boosting | 4.71 | 6.50 | 28% | promoted: beats every baseline and the previous model (random_forest had the lower MAE over all folds but failed the gate) |
| Humidity in 6 days | random forest | 4.80 | 6.66 | 28% | kept: only 7 days are unseen by the current model |

Ranges cover 80 % of past out-of-sample errors. Data: OpenAQ (Air4Thai reference stations), Open-Meteo and TMD.
