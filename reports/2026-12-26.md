# Bangkok PM2.5 and PM10 forecast, 2026-12-26

Generated 2026-12-26T07:44:48+07:00 from station data up to 2026-12-25. Status: ok.

## Daily mean air quality (µg/m³)

| Day | Date | PM2.5 | PM2.5 range | PM2.5 method | PM10 | PM10 range | PM10 method |
|---|---|---|---|---|---|---|---|
| Today | 2026-12-26 | 26.7 | 20.0 to 30.2 | gradient boosting | 39.5 | 32.7 to 46.2 | gradient boosting |
| Tomorrow | 2026-12-27 | 28.1 | 17.4 to 38.8 | random forest anchored | 40.0 | 30.8 to 49.2 | gradient boosting anchored |
| In 2 days | 2026-12-28 | 31.8 | 21.3 to 42.3 | gradient boosting anchored | 44.0 | 32.9 to 55.0 | gradient boosting anchored |
| In 3 days | 2026-12-29 | 31.3 | 19.7 to 42.9 | gradient boosting anchored | 48.2 | 34.7 to 61.8 | gradient boosting anchored |
| In 4 days | 2026-12-30 | 30.8 | 22.7 to 40.1 | random forest blend | 48.4 | 37.2 to 58.8 | random forest blend |
| In 5 days | 2026-12-31 | 31.8 | 24.7 to 38.6 | random forest blend | 48.0 | 38.3 to 55.0 | random forest blend |
| In 6 days | 2027-01-01 | 30.3 | 23.4 to 37.7 | random forest blend | 45.1 | 35.6 to 50.6 | gradient boosting blend |

## Daily weather

Our forecast is trained on Open-Meteo history. TMD is the Thai Meteorological Department's own 3 km model, shown as an independent reference.

| Day | Date | Temperature °C | Range | Method | Humidity % | Range | Method | TMD temperature °C (min to max) | TMD humidity % |
|---|---|---|---|---|---|---|---|---|---|
| Today | 2026-12-26 | 28.1 | 27.4 to 28.9 | random forest | 53.4 | 47.7 to 59.4 | gradient boosting change | 28.7 (24.2 to 33.6) | 45.1 |
| Tomorrow | 2026-12-27 | 24.2 | 23.1 to 25.3 | gradient boosting | 53.5 | 44.3 to 58.7 | random forest | 26.4 (22.4 to 30.3) | 40.1 |
| In 2 days | 2026-12-28 | 24.2 | 23.0 to 25.4 | gradient boosting | 54.4 | 45.0 to 63.9 | random forest change | n/a | n/a |
| In 3 days | 2026-12-29 | 27.2 | 25.6 to 28.8 | random forest | 53.1 | 43.0 to 63.2 | random forest | n/a | n/a |
| In 4 days | 2026-12-30 | 28.4 | 27.4 to 30.0 | gradient boosting | 54.4 | 44.6 to 64.3 | random forest | n/a | n/a |
| In 5 days | 2026-12-31 | 28.6 | 27.8 to 29.9 | random forest | 57.6 | 47.2 to 63.8 | random forest | n/a | n/a |
| In 6 days | 2027-01-01 | 29.6 | 27.8 to 31.3 | gradient boosting | 57.4 | 47.5 to 67.3 | random forest | n/a | n/a |

## Monthly mean

| Month | PM2.5 µg/m³ | PM2.5 range | PM10 µg/m³ | PM10 range | Temperature °C | Humidity % | Method |
|---|---|---|---|---|---|---|---|
| 2027-01 | 33.5 | 28.4 to 38.5 | 53.4 | 45.3 to 61.4 | 27.7 | 55.8 | climatology |
| 2027-02 | 29.7 | 24.5 to 34.9 | 44.9 | 36.6 to 53.2 | 28.5 | 68.8 | climatology |
| 2027-03 | 24.8 | 20.4 to 29.3 | 38.1 | 29.5 to 46.7 | 29.5 | 69.9 | climatology |

## Out-of-sample check

Walk-forward results over all past folds. Skill is the share of persistence error removed.

| Forecast | Published method | Best model MAE | Persistence MAE | Skill | Decision |
|---|---|---|---|---|---|
| PM2.5 today | gradient boosting | 2.97 | 3.47 | 14% | kept: only 7 days are unseen by the current model |
| PM2.5 tomorrow | random forest anchored | 4.22 | 5.29 | 20% | promoted: beats every baseline (replaces a model chosen among other methods) |
| PM2.5 in 2 days | gradient boosting anchored | 4.57 | 6.07 | 25% | promoted: beats every baseline (replaces a model chosen among other methods) (random_forest_anchored had the lower MAE over all folds but failed the gate) |
| PM2.5 in 3 days | gradient boosting anchored | 4.67 | 6.37 | 27% | promoted: beats every baseline (replaces a model chosen among other methods) (random_forest had the lower MAE over all folds but failed the gate) |
| PM2.5 in 4 days | random forest blend | 4.89 | 6.50 | 25% | kept: only 7 days are unseen by the current model |
| PM2.5 in 5 days | random forest blend | 5.07 | 6.58 | 23% | kept: candidate does not beat the previous model |
| PM2.5 in 6 days | random forest blend | 5.04 | 6.67 | 24% | kept: only 7 days are unseen by the current model |
| PM10 today | gradient boosting | 4.28 | 4.90 | 13% | kept: only 7 days are unseen by the current model |
| PM10 tomorrow | gradient boosting anchored | 6.09 | 7.45 | 18% | promoted: beats every baseline (replaces a model chosen among other methods) |
| PM10 in 2 days | gradient boosting anchored | 6.58 | 8.50 | 23% | promoted: beats every baseline (replaces a model chosen among other methods) |
| PM10 in 3 days | gradient boosting anchored | 6.83 | 9.02 | 24% | promoted: beats every baseline (replaces a model chosen among other methods) (random_forest_anchored had the lower MAE over all folds but failed the gate) |
| PM10 in 4 days | random forest blend | 7.20 | 9.21 | 22% | kept: candidate does not beat the previous model |
| PM10 in 5 days | random forest blend | 7.32 | 9.22 | 21% | kept: only 7 days are unseen by the current model |
| PM10 in 6 days | gradient boosting blend | 7.39 | 9.38 | 21% | kept: only 7 days are unseen by the current model |
| Temperature today | random forest | 0.48 | 0.59 | 19% | kept: only 7 days are unseen by the current model |
| Temperature tomorrow | gradient boosting | 0.63 | 0.87 | 28% | kept: only 7 days are unseen by the current model |
| Temperature in 2 days | gradient boosting | 0.71 | 1.00 | 29% | kept: only 7 days are unseen by the current model |
| Temperature in 3 days | random forest | 0.76 | 1.06 | 28% | kept: candidate does not beat the previous model |
| Temperature in 4 days | gradient boosting | 0.80 | 1.12 | 28% | kept: candidate does not beat baseline mean7 |
| Temperature in 5 days | random forest | 0.80 | 1.15 | 30% | kept: candidate does not beat baseline mean7 |
| Temperature in 6 days | gradient boosting | 0.84 | 1.17 | 28% | kept: only 0 days are unseen by the current model |
| Humidity today | gradient boosting change | 2.80 | 3.46 | 19% | kept: only 7 days are unseen by the current model |
| Humidity tomorrow | random forest | 3.52 | 4.91 | 28% | kept: only 7 days are unseen by the current model |
| Humidity in 2 days | random forest change | 3.95 | 5.64 | 30% | kept: only 7 days are unseen by the current model |
| Humidity in 3 days | random forest | 4.18 | 6.01 | 30% | kept: only 7 days are unseen by the current model |
| Humidity in 4 days | random forest | 4.47 | 6.33 | 29% | kept: only 7 days are unseen by the current model |
| Humidity in 5 days | random forest | 4.52 | 6.47 | 30% | kept: candidate does not beat the previous model |
| Humidity in 6 days | random forest | 4.80 | 6.63 | 28% | kept: only 0 days are unseen by the current model |

Ranges cover 80 % of past out-of-sample errors. Data: OpenAQ (Air4Thai reference stations), Open-Meteo and TMD.
