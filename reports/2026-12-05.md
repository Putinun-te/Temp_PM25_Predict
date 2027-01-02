# Bangkok PM2.5 and PM10 forecast, 2026-12-05

Generated 2026-12-05T16:40:05+07:00 from station data up to 2026-12-04. Status: ok.

## Daily mean air quality (µg/m³)

| Day | Date | PM2.5 | PM2.5 range | PM2.5 method | PM10 | PM10 range | PM10 method |
|---|---|---|---|---|---|---|---|
| Today | 2026-12-05 | 23.7 | 18.4 to 29.0 | random forest change | 40.7 | 34.5 to 47.0 | random forest change |
| Tomorrow | 2026-12-06 | 29.2 | 19.0 to 39.4 | gradient boosting change | 41.8 | 32.5 to 51.1 | random forest change |
| In 2 days | 2026-12-07 | 24.3 | 17.6 to 31.0 | gradient boosting | 39.0 | 29.3 to 48.7 | random forest change |
| In 3 days | 2026-12-08 | 27.7 | 16.4 to 39.1 | random forest | 40.4 | 30.1 to 50.6 | random forest blend |
| In 4 days | 2026-12-09 | 23.4 | 15.0 to 31.8 | random forest | 38.3 | 28.5 to 48.1 | random forest blend |
| In 5 days | 2026-12-10 | 25.7 | 17.1 to 34.3 | random forest blend | 39.3 | 28.6 to 49.9 | random forest blend |
| In 6 days | 2026-12-11 | 25.5 | 16.8 to 34.2 | random forest blend | 38.5 | 28.2 to 48.8 | gradient boosting blend |

## Daily weather

Our forecast is trained on Open-Meteo history. TMD is the Thai Meteorological Department's own 3 km model, shown as an independent reference.

| Day | Date | Temperature °C | Range | Method | Humidity % | Range | Method | TMD temperature °C (min to max) | TMD humidity % |
|---|---|---|---|---|---|---|---|---|---|
| Today | 2026-12-05 | 30.3 | 29.5 to 31.1 | gradient boosting change | 65.3 | 61.3 to 69.4 | gradient boosting change | 29.8 (24.8 to 34.5) | 57.6 |
| Tomorrow | 2026-12-06 | 31.4 | 30.4 to 32.3 | gradient boosting | 66.0 | 59.2 to 72.8 | gradient boosting change | 29.9 (26.6 to 34.5) | 60.5 |
| In 2 days | 2026-12-07 | 31.1 | 29.8 to 32.5 | gradient boosting change | 70.1 | 62.7 to 77.5 | random forest | n/a | n/a |
| In 3 days | 2026-12-08 | 30.0 | 29.1 to 30.9 | random forest | 72.1 | 62.7 to 81.5 | random forest | n/a | n/a |
| In 4 days | 2026-12-09 | 29.5 | 27.9 to 31.2 | gradient boosting | 73.7 | 64.2 to 83.3 | random forest | n/a | n/a |
| In 5 days | 2026-12-10 | 29.2 | 27.8 to 30.5 | random forest | 77.0 | 70.7 to 83.4 | random forest | n/a | n/a |
| In 6 days | 2026-12-11 | 29.1 | 27.6 to 30.7 | random forest | 73.2 | 63.3 to 83.1 | random forest | n/a | n/a |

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
| PM2.5 today | random forest change | 2.95 | 3.45 | 14% | kept: only 10 days are unseen by the current model |
| PM2.5 tomorrow | gradient boosting change | 4.31 | 5.27 | 18% | kept: only 10 days are unseen by the current model |
| PM2.5 in 2 days | gradient boosting | 4.67 | 6.06 | 23% | promoted: beats every baseline (dropped the published random_forest: MAE 6.05 against 4.10 for mean7 on 17 days it never trained on) (random_forest had the lower MAE over all folds but failed the gate) |
| PM2.5 in 3 days | random forest | 4.54 | 6.38 | 29% | kept: only 10 days are unseen by the current model |
| PM2.5 in 4 days | random forest | 4.89 | 6.51 | 25% | kept: only 10 days are unseen by the current model |
| PM2.5 in 5 days | random forest blend | 5.09 | 6.59 | 23% | kept: only 10 days are unseen by the current model |
| PM2.5 in 6 days | random forest blend | 5.06 | 6.70 | 24% | kept: only 10 days are unseen by the current model |
| PM10 today | random forest change | 4.27 | 4.89 | 13% | kept: only 10 days are unseen by the current model |
| PM10 tomorrow | random forest change | 6.19 | 7.44 | 17% | kept: only 10 days are unseen by the current model |
| PM10 in 2 days | random forest change | 6.68 | 8.52 | 22% | kept: only 10 days are unseen by the current model |
| PM10 in 3 days | random forest blend | 6.86 | 9.06 | 24% | kept: only 10 days are unseen by the current model |
| PM10 in 4 days | random forest blend | 7.24 | 9.25 | 22% | kept: only 10 days are unseen by the current model |
| PM10 in 5 days | random forest blend | 7.35 | 9.25 | 21% | kept: only 10 days are unseen by the current model |
| PM10 in 6 days | gradient boosting blend | 7.43 | 9.44 | 21% | kept: only 10 days are unseen by the current model |
| Temperature today | gradient boosting change | 0.48 | 0.59 | 19% | kept: only 9 days are unseen by the current model |
| Temperature tomorrow | gradient boosting | 0.63 | 0.87 | 28% | kept: only 9 days are unseen by the current model |
| Temperature in 2 days | gradient boosting change | 0.71 | 1.00 | 29% | kept: only 9 days are unseen by the current model |
| Temperature in 3 days | random forest | 0.76 | 1.07 | 28% | kept: only 9 days are unseen by the current model |
| Temperature in 4 days | gradient boosting | 0.80 | 1.12 | 28% | kept: only 9 days are unseen by the current model |
| Temperature in 5 days | random forest | 0.80 | 1.15 | 30% | kept: only 9 days are unseen by the current model |
| Temperature in 6 days | random forest | 0.84 | 1.17 | 28% | kept: only 9 days are unseen by the current model |
| Humidity today | gradient boosting change | 2.79 | 3.45 | 19% | kept: only 9 days are unseen by the current model |
| Humidity tomorrow | gradient boosting change | 3.50 | 4.89 | 28% | kept: only 9 days are unseen by the current model |
| Humidity in 2 days | random forest | 3.94 | 5.65 | 30% | kept: only 9 days are unseen by the current model |
| Humidity in 3 days | random forest | 4.18 | 6.01 | 31% | kept: only 7 days are unseen by the current model |
| Humidity in 4 days | random forest | 4.48 | 6.34 | 29% | kept: only 9 days are unseen by the current model |
| Humidity in 5 days | random forest | 4.53 | 6.47 | 30% | kept: only 9 days are unseen by the current model |
| Humidity in 6 days | random forest | 4.81 | 6.63 | 27% | kept: only 9 days are unseen by the current model |

Ranges cover 80 % of past out-of-sample errors. Data: OpenAQ (Air4Thai reference stations), Open-Meteo and TMD.
