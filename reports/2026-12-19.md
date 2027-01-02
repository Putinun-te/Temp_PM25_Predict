# Bangkok PM2.5 and PM10 forecast, 2026-12-19

Generated 2026-12-19T07:52:28+07:00 from station data up to 2026-12-18. Status: ok.

## Daily mean air quality (µg/m³)

| Day | Date | PM2.5 | PM2.5 range | PM2.5 method | PM10 | PM10 range | PM10 method |
|---|---|---|---|---|---|---|---|
| Today | 2026-12-19 | 31.2 | 27.3 to 36.1 | gradient boosting | 48.1 | 38.5 to 57.7 | gradient boosting |
| Tomorrow | 2026-12-20 | 23.2 | 16.7 to 29.7 | gradient boosting change | 35.9 | 25.9 to 45.8 | gradient boosting |
| In 2 days | 2026-12-21 | 21.4 | 15.0 to 27.8 | gradient boosting | 43.4 | 30.1 to 56.7 | random forest change |
| In 3 days | 2026-12-22 | 24.9 | 17.2 to 32.6 | gradient boosting | 45.8 | 32.8 to 54.6 | random forest blend |
| In 4 days | 2026-12-23 | 29.1 | 19.8 to 33.9 | random forest blend | 47.3 | 33.9 to 51.9 | random forest blend |
| In 5 days | 2026-12-24 | 29.3 | 22.0 to 33.6 | random forest blend | 45.8 | 35.8 to 57.3 | random forest blend |
| In 6 days | 2026-12-25 | 29.5 | 21.4 to 34.4 | random forest blend | 45.6 | 36.6 to 55.8 | gradient boosting blend |

## Daily weather

Our forecast is trained on Open-Meteo history. TMD is the Thai Meteorological Department's own 3 km model, shown as an independent reference.

| Day | Date | Temperature °C | Range | Method | Humidity % | Range | Method | TMD temperature °C (min to max) | TMD humidity % |
|---|---|---|---|---|---|---|---|---|---|
| Today | 2026-12-19 | 29.7 | 28.8 to 30.9 | random forest | 70.6 | 64.0 to 75.9 | gradient boosting change | 30.7 (27.1 to 36.2) | 59.6 |
| Tomorrow | 2026-12-20 | 28.4 | 27.4 to 29.5 | gradient boosting | 72.7 | 63.1 to 82.9 | random forest | 29.7 (26.5 to 33.4) | 58.5 |
| In 2 days | 2026-12-21 | 27.8 | 26.5 to 29.1 | gradient boosting | 67.5 | 56.1 to 72.9 | random forest change | n/a | n/a |
| In 3 days | 2026-12-22 | 27.5 | 26.2 to 29.2 | random forest | 63.9 | 54.3 to 73.5 | random forest | n/a | n/a |
| In 4 days | 2026-12-23 | 28.3 | 27.3 to 30.0 | gradient boosting | 64.6 | 55.0 to 74.2 | random forest | n/a | n/a |
| In 5 days | 2026-12-24 | 29.2 | 28.3 to 30.6 | random forest | 66.0 | 58.2 to 74.3 | random forest | n/a | n/a |
| In 6 days | 2026-12-25 | 29.1 | 28.1 to 30.7 | random forest | 63.1 | 53.2 to 73.1 | random forest | n/a | n/a |

## Monthly mean

| Month | PM2.5 µg/m³ | PM2.5 range | PM10 µg/m³ | PM10 range | Temperature °C | Humidity % | Method |
|---|---|---|---|---|---|---|---|
| 2027-01 | 33.5 | 28.3 to 38.6 | 53.4 | 45.0 to 61.7 | 27.7 | 55.8 | climatology |
| 2027-02 | 29.7 | 24.4 to 35.0 | 44.9 | 36.3 to 53.5 | 28.5 | 68.8 | climatology |
| 2027-03 | 24.8 | 20.0 to 29.6 | 38.1 | 29.3 to 47.0 | 29.5 | 69.9 | climatology |

## Out-of-sample check

Walk-forward results over all past folds. Skill is the share of persistence error removed.

| Forecast | Published method | Best model MAE | Persistence MAE | Skill | Decision |
|---|---|---|---|---|---|
| PM2.5 today | gradient boosting | 3.09 | 3.47 | 11% | promoted: beats every baseline and the previous model (random_forest_change had the lower MAE over all folds but failed the gate) |
| PM2.5 tomorrow | gradient boosting change | 4.33 | 5.30 | 18% | kept: candidate does not beat baseline seasonal7 |
| PM2.5 in 2 days | gradient boosting | 4.52 | 6.07 | 26% | kept: only 9 days are unseen by the current model |
| PM2.5 in 3 days | gradient boosting | 4.79 | 6.37 | 25% | promoted: beats every baseline (dropped the published random_forest: MAE 5.11 against 4.31 for persistence on 19 days it never trained on) (random_forest had the lower MAE over all folds but failed the gate) |
| PM2.5 in 4 days | random forest blend | 4.97 | 6.51 | 24% | promoted: beats every baseline (dropped the published random_forest: MAE 5.15 against 4.82 for mean7 on 19 days it never trained on) (random_forest had the lower MAE over all folds but failed the gate) |
| PM2.5 in 5 days | random forest blend | 5.09 | 6.59 | 23% | kept: candidate does not beat the previous model |
| PM2.5 in 6 days | random forest blend | 5.07 | 6.69 | 24% | promoted: beats every baseline and the previous model (random_forest had the lower MAE over all folds but failed the gate) |
| PM10 today | gradient boosting | 4.61 | 4.91 | 6% | promoted: beats every baseline and the previous model (random_forest_change had the lower MAE over all folds but failed the gate) |
| PM10 tomorrow | gradient boosting | 6.47 | 7.46 | 13% | promoted: beats every baseline and the previous model (random_forest_change had the lower MAE over all folds but failed the gate) |
| PM10 in 2 days | random forest change | 6.68 | 8.52 | 22% | kept: candidate does not beat baseline persistence |
| PM10 in 3 days | random forest blend | 6.88 | 9.03 | 24% | kept: candidate does not beat baseline persistence |
| PM10 in 4 days | random forest blend | 7.23 | 9.23 | 22% | kept: candidate does not beat the previous model |
| PM10 in 5 days | random forest blend | 7.34 | 9.24 | 21% | promoted: beats every baseline and the previous model |
| PM10 in 6 days | gradient boosting blend | 7.41 | 9.42 | 21% | promoted: beats every baseline and the previous model |
| Temperature today | random forest | 0.50 | 0.59 | 16% | promoted: beats every baseline and the previous model (gradient_boosting_change had the lower MAE over all folds but failed the gate) |
| Temperature tomorrow | gradient boosting | 0.63 | 0.87 | 28% | promoted: beats every baseline and the previous model |
| Temperature in 2 days | gradient boosting | 0.72 | 1.00 | 28% | promoted: beats every baseline and the previous model (gradient_boosting_change had the lower MAE over all folds but failed the gate) |
| Temperature in 3 days | random forest | 0.76 | 1.06 | 28% | kept: candidate does not beat the previous model |
| Temperature in 4 days | gradient boosting | 0.80 | 1.12 | 28% | kept: candidate does not beat the previous model |
| Temperature in 5 days | random forest | 0.80 | 1.15 | 30% | kept: candidate does not beat baseline mean7 |
| Temperature in 6 days | random forest | 0.84 | 1.17 | 28% | kept: candidate does not beat baseline mean7 |
| Humidity today | gradient boosting change | 2.80 | 3.45 | 19% | promoted: beats every baseline and the previous model |
| Humidity tomorrow | random forest | 3.58 | 4.90 | 27% | promoted: beats every baseline and the previous model (gradient_boosting_change had the lower MAE over all folds but failed the gate) |
| Humidity in 2 days | random forest change | 4.02 | 5.64 | 29% | promoted: beats every baseline and the previous model (random_forest had the lower MAE over all folds but failed the gate) |
| Humidity in 3 days | random forest | 4.17 | 6.01 | 31% | promoted: beats every baseline and the previous model |
| Humidity in 4 days | random forest | 4.47 | 6.33 | 29% | promoted: beats every baseline and the previous model |
| Humidity in 5 days | random forest | 4.52 | 6.47 | 30% | kept: candidate does not beat the previous model |
| Humidity in 6 days | random forest | 4.81 | 6.64 | 28% | kept: candidate does not beat the previous model |

Ranges cover 80 % of past out-of-sample errors. Data: OpenAQ (Air4Thai reference stations), Open-Meteo and TMD.
