# Bangkok PM2.5 and PM10 forecast, 2026-12-12

Generated 2026-12-12T07:54:36+07:00 from station data up to 2026-12-11. Status: ok.

## Daily mean air quality (µg/m³)

| Day | Date | PM2.5 | PM2.5 range | PM2.5 method | PM10 | PM10 range | PM10 method |
|---|---|---|---|---|---|---|---|
| Today | 2026-12-12 | 30.6 | 23.5 to 37.6 | random forest change | 44.6 | 36.0 to 53.3 | random forest change |
| Tomorrow | 2026-12-13 | 24.6 | 18.1 to 31.1 | gradient boosting change | 44.3 | 30.2 to 58.3 | random forest change |
| In 2 days | 2026-12-14 | 24.0 | 17.4 to 30.6 | gradient boosting | 41.8 | 32.4 to 51.3 | random forest change |
| In 3 days | 2026-12-15 | 20.9 | 13.2 to 28.6 | random forest | 39.9 | 29.7 to 50.2 | random forest blend |
| In 4 days | 2026-12-16 | 22.2 | 13.5 to 31.0 | random forest | 40.5 | 30.4 to 50.6 | random forest blend |
| In 5 days | 2026-12-17 | 25.9 | 17.4 to 34.5 | random forest blend | 40.2 | 29.7 to 50.8 | random forest blend |
| In 6 days | 2026-12-18 | 28.2 | 16.3 to 40.1 | random forest blend | 43.0 | 26.2 to 59.9 | gradient boosting blend |

## Daily weather

Our forecast is trained on Open-Meteo history. TMD is the Thai Meteorological Department's own 3 km model, shown as an independent reference.

| Day | Date | Temperature °C | Range | Method | Humidity % | Range | Method | TMD temperature °C (min to max) | TMD humidity % |
|---|---|---|---|---|---|---|---|---|---|
| Today | 2026-12-12 | 29.7 | 28.9 to 30.4 | gradient boosting change | 75.8 | 69.8 to 81.8 | gradient boosting change | 30.3 (28.1 to 33.9) | 67.7 |
| Tomorrow | 2026-12-13 | 29.9 | 28.9 to 30.8 | gradient boosting | 69.4 | 62.6 to 76.2 | gradient boosting change | 30.6 (27.1 to 35.8) | 65.6 |
| In 2 days | 2026-12-14 | 30.6 | 29.3 to 31.8 | gradient boosting change | 68.1 | 60.2 to 76.1 | random forest | n/a | n/a |
| In 3 days | 2026-12-15 | 29.5 | 28.0 to 31.1 | random forest | 74.7 | 65.3 to 84.1 | random forest | n/a | n/a |
| In 4 days | 2026-12-16 | 29.9 | 28.3 to 31.5 | gradient boosting | 71.2 | 61.6 to 80.8 | random forest | n/a | n/a |
| In 5 days | 2026-12-17 | 29.5 | 28.3 to 30.7 | random forest | 71.5 | 62.3 to 80.6 | random forest | n/a | n/a |
| In 6 days | 2026-12-18 | 29.8 | 28.3 to 31.3 | random forest | 70.7 | 60.8 to 80.6 | random forest | n/a | n/a |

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
| PM2.5 today | random forest change | 2.95 | 3.45 | 15% | kept: only 12 days are unseen by the current model |
| PM2.5 tomorrow | gradient boosting change | 4.31 | 5.27 | 18% | kept: only 12 days are unseen by the current model |
| PM2.5 in 2 days | gradient boosting | 4.50 | 6.06 | 26% | kept: only 2 days are unseen by the current model |
| PM2.5 in 3 days | random forest | 4.54 | 6.37 | 29% | kept: only 12 days are unseen by the current model |
| PM2.5 in 4 days | random forest | 4.89 | 6.51 | 25% | kept: only 12 days are unseen by the current model |
| PM2.5 in 5 days | random forest blend | 5.09 | 6.59 | 23% | kept: only 12 days are unseen by the current model |
| PM2.5 in 6 days | random forest blend | 5.06 | 6.69 | 24% | kept: only 12 days are unseen by the current model |
| PM10 today | random forest change | 4.26 | 4.89 | 13% | kept: only 12 days are unseen by the current model |
| PM10 tomorrow | random forest change | 6.19 | 7.44 | 17% | kept: only 12 days are unseen by the current model |
| PM10 in 2 days | random forest change | 6.67 | 8.51 | 22% | kept: only 12 days are unseen by the current model |
| PM10 in 3 days | random forest blend | 6.86 | 9.06 | 24% | kept: only 12 days are unseen by the current model |
| PM10 in 4 days | random forest blend | 7.23 | 9.24 | 22% | kept: only 12 days are unseen by the current model |
| PM10 in 5 days | random forest blend | 7.34 | 9.25 | 21% | kept: only 12 days are unseen by the current model |
| PM10 in 6 days | gradient boosting blend | 7.43 | 9.43 | 21% | kept: only 12 days are unseen by the current model |
| Temperature today | gradient boosting change | 0.48 | 0.59 | 19% | kept: only 11 days are unseen by the current model |
| Temperature tomorrow | gradient boosting | 0.63 | 0.87 | 28% | kept: only 11 days are unseen by the current model |
| Temperature in 2 days | gradient boosting change | 0.71 | 1.00 | 29% | kept: only 11 days are unseen by the current model |
| Temperature in 3 days | random forest | 0.76 | 1.07 | 28% | kept: only 11 days are unseen by the current model |
| Temperature in 4 days | gradient boosting | 0.80 | 1.12 | 28% | kept: only 11 days are unseen by the current model |
| Temperature in 5 days | random forest | 0.80 | 1.15 | 30% | kept: only 11 days are unseen by the current model |
| Temperature in 6 days | random forest | 0.84 | 1.17 | 28% | kept: only 11 days are unseen by the current model |
| Humidity today | gradient boosting change | 2.79 | 3.45 | 19% | kept: only 11 days are unseen by the current model |
| Humidity tomorrow | gradient boosting change | 3.50 | 4.89 | 28% | kept: only 11 days are unseen by the current model |
| Humidity in 2 days | random forest | 3.94 | 5.64 | 30% | kept: only 11 days are unseen by the current model |
| Humidity in 3 days | random forest | 4.17 | 6.01 | 31% | kept: only 9 days are unseen by the current model |
| Humidity in 4 days | random forest | 4.48 | 6.33 | 29% | kept: only 11 days are unseen by the current model |
| Humidity in 5 days | random forest | 4.53 | 6.47 | 30% | kept: only 11 days are unseen by the current model |
| Humidity in 6 days | random forest | 4.81 | 6.63 | 27% | kept: only 11 days are unseen by the current model |

Ranges cover 80 % of past out-of-sample errors. Data: OpenAQ (Air4Thai reference stations), Open-Meteo and TMD.
