# The backtest said 25 % better. Live, it tied with yesterday.

*One month of a Bangkok air quality forecast, 11 November to 14 December 2026. Updated on 21 December. Also [in Thai](case-study.th.md).*

From 20 to 23 November, my forecast for Bangkok's PM2.5 sat between 24 and 27 µg/m³. The city measured 14 to 18. That is four days in a row, all too high, and all of them are on a public page next to what was measured.

![Published PM2.5 forecasts for tomorrow against the measured daily mean, 12 to 30 November 2026, with the published 80 % range as a band](media/accuracy-chart.png)

*The live accuracy page. Red is what I published the day before, black is what was measured, and the band is the range that should hold 80 % of days.*

The backtest had promised that a forecast for tomorrow would beat "same as yesterday" by 25 % at this time of year. After a month live, it had lost by 1 %.

It is one forecast out of 28, and most of the others did better. It is also the one people look at first, so most of this article is about why it happened, what I changed, and what I left alone.

## The problem

Thailand's standard for PM2.5 is a 24-hour mean of 37.5 µg/m³. Between December and March, Bangkok's city average went above it on 14 to 36 % of measured days, depending on the season. You can find official forecasts, but they say little about how far to trust them.

I wanted one that does. It covers PM2.5, PM10, temperature and humidity for today and the next six days, which makes 28 daily city forecasts, or slots. (There are hourly and per-station forecasts too. I leave them out here.) The data is all public, there is no server to look after, and the cloud parts run on a student Azure subscription that will end one day, so the forecast has to survive without them.

The first commit was on 10 November 2026. By mid-December there were about 150 commits and 298 Python tests.

## How it runs

![Architecture: public data sources, GitHub Actions jobs, the data branch, and the dashboard, API and Power BI that read it](architecture.svg)

GitHub Actions does all the work. Each job reads a branch called `data`, adds to it and writes it back as a single commit. The dashboard and the API read that branch directly, so a new forecast shows up without a deploy.

## What has to be true before a forecast is published

The models are ordinary gradient boosting and random forests. Most of the effort went into the rules around them.

The first rule is to test without hindsight. Every backtest forecast comes from a model trained only on earlier days. The weather inputs are the forecasts as they were issued at the time, not the weather that happened. Adding them was the biggest single gain: the error for PM2.5 tomorrow fell from 4.55 to 4.28 µg/m³, and for temperature tomorrow from 0.83 to 0.64 °C. Using the observed weather would have looked better in testing, but nobody has tomorrow's observed weather when the forecast is due.

The second is to beat the simple rules. Each slot competes with yesterday's value (persistence), the mean of the last seven days and the same weekday last week. A model that does not win by at least 1 %, over the whole test period and over the newest 90 days, is not published, and the slot shows the best simple rule instead.

Across all seasons, the backtest looked like this (mean absolute error, model against the best simple rule, training run of 20 November):

| Target | Today | Tomorrow | In 3 days | In 6 days |
|---|---|---|---|---|
| PM2.5 (µg/m³) | 3.09 vs 3.45 | 4.28 vs 5.29 | 4.51 vs 5.75 | 5.04 vs 5.82 |
| PM10 (µg/m³) | 4.61 vs 4.90 | 6.43 vs 7.47 | 6.83 vs 8.24 | 7.80 vs 8.58 |
| Temperature (°C) | 0.51 vs 0.59 | 0.64 vs 0.86 | 0.77 vs 0.98 | 0.83 vs 1.03 |
| Humidity (%) | 2.96 vs 3.45 | 3.70 vs 4.90 | 4.20 vs 5.61 | 4.90 vs 6.18 |

Every forecast also has a range meant to hold 80 % of outcomes. Several ways of sizing it compete, and it is easy to fool yourself here. The winner for humidity today held 84 % of the newest year, but I had picked it on that same year. When I repeated the choice as if it were a year earlier, the method it picked held 69 %.

Each PM forecast that comes from a model also shows what pushed it up or down from a typical day.

![The "Why this forecast?" panel for 5 December 2026: a typical day at 27.7 µg/m³, then wind +3.5, recent dust +2.9 and rain, humidity and cloud +2.5, reaching 35.8](media/drivers.png)

*The forecast made on 4 December for the next day. The parts are exact Shapley values, so they add up to the forecast.*

## The first month

Live, the forecast beat persistence in 22 of 28 slots. The backtest had it winning all 28.

![Live skill against backtest skill over persistence for 28 slots: humidity is close to the backtest or above it, while PM2.5 and PM10 two and three days ahead fall 33 to 46 % below zero](media/live-skill.png)

*Each row is one slot. Blue is live, grey is the backtest for the same season. Left of zero, repeating the last measured value would have been better.*

| Slot | Days scored | Live error | Persistence | Live | Backtest |
|---|---|---|---|---|---|
| PM2.5 today | 34 | 3.17 | 4.10 | +23 % | +16 % |
| PM2.5 tomorrow | 33 | 5.92 | 5.85 | −1 % | +25 % |
| PM2.5 in 3 days | 24 | 6.40 | 4.38 | −46 % | +33 % |
| Temperature today | 34 | 0.63 | 0.78 | +19 % | +16 % |
| Temperature tomorrow | 33 | 0.99 | 1.03 | +4 % | +31 % |
| Temperature in 3 days | 24 | 0.93 | 1.07 | +13 % | +32 % |

Humidity did roughly what it was supposed to. Today's PM2.5 did better than promised. All six losses are dust forecasts one to four days ahead.

The ranges were mixed. Most held close to 80 % of days or more. Temperature was the weak spot, with 55 % for tomorrow, 62 % in three days and 59 % in five, and PM2.5 tomorrow held 67 %.

A month is not much evidence. Weather errors come in runs, so 33 days in one season is nothing like 33 independent tests, and only one of the six losses is clear enough to pass a 5 % significance test. I still wanted to know where they came from.

## Why the dust forecasts lost

November was unusually clean. The city averaged 18.7 µg/m³, against 20.2, 24.9 and 25.2 in 2021, 2022 and 2023. (The stations have big gaps in November 2024 and 2025, so I don't count those.) My models had learned what November normally looks like and kept forecasting it. The PM2.5 forecast for two days ahead was too high on all 19 scored days made before 7 December, by 6.2 µg/m³ on average.

I checked the pipeline first. The inputs saved at forecast time matched the stored data, so nothing was broken. The model was just wrong.

I made two changes. Near-term models can now predict the change from the last measured value instead of the level, which in the backtest cut the bias of PM2.5 tomorrow since 1 October from +3.0 to +1.1 µg/m³. And from 7 December, dust forecasts that gain from it in the backtest get a correction: half of their average error over the last 30 days.

Then the season turned, that same week. PM2.5 reached 36 to 37 µg/m³ on 10 and 11 December. The forecasts were now far too low, and the new correction, still full of clean November days, pushed them lower. Over its first six scored days, the two-day forecast had an error of 9.5 µg/m³ as published. Without my correction it would have been 6.8.

The obvious move was to switch it off. Instead I replayed five alternatives over the whole backtest: no correction, shorter memories of 14 and 7 days, and two versions that hold back when recent errors disagree with older ones. For the typical dust slot, every one of them looked better in that bad week. None beat the original rule over both the full history and the newest year, so I left it alone. I don't love that answer. A correction built from past errors will always be late when the season turns, and this was about the worst turn it could have met.

On 21 December I tried something blunter. For PM2.5 and PM10 from tomorrow to three days ahead, the weekly training now also considers forecasts that are 75 % model and 25 % last measured value. I replayed the weekly choice of model over two years, with and without them. The error fell in all six slots, by 7.3 % for PM2.5 tomorrow (4.48 to 4.15 µg/m³) and by as little as 0.4 % for PM2.5 in three days. Only two of the six gains are clearly more than noise, and PM10 tomorrow got 2 % worse in the newest year.

That day's training picked one of the mixed forecasts in all six slots. I settled on 25 % after seeing the whole history, so I expect a bit less than the replay shows, and there are no live scores yet.

## Three more things only live data showed

### A safeguard that froze old models

To stop models swapping places every week, a published model could only be replaced after 14 days it had never trained on. That was fine until the weather forecast inputs arrived and the better models could not get in. Seven slots stayed on old ones. In one warm week, temperature tomorrow missed by 1.5 °C where the new model would have missed by 0.7. A model trained on a different set of inputs can now be replaced as soon as a better one passes the checks.

### A model that inherited someone else's bias

In the second half of November, the JMA weather forecast I use as an input ran 0.6 °C cold. My temperatures followed it down, 1 to 1.5 °C too low. Telling the model how far that forecast had missed lately helped every slot by 1 to 2 % in the backtest, but did little for the warm spell itself.

### A new model corrected for the old one's mistakes

This one was a design mistake. The random forest behind temperature tomorrow ran about 1.2 °C low for two weeks, until it was replaced on 25 November. Its replacement had almost no bias. But the correction averaged the errors of everything published in the last 30 days, whichever model had made them, so it kept warming up a forecast that did not need it. Over 16 days that raised the error from 0.70 to 0.85 °C.

The backtest could not have caught it, because a backtest only ever scores one model at a time. Since 15 December, each retraining saves the new model's own backtest errors, and the correction starts from those. The first retraining to do that ran on 21 December, and it proved less than I had hoped. By then most of the old model's misses had left the 30-day window anyway. The correction had shrunk from +0.2 °C to zero by 19 December, before the fix was live, and on the 21st the old rule would have given nearly the same value as the new one (−0.01 against +0.02 °C). The real test comes the next time a slot changes model.

## What I tried and dropped

- Fire power weighted by wind direction. It made every slot slightly worse, including in the haze season it was meant for.
- Boundary layer height and wind, which trap dust near the ground. I gave the model the true values for the day being forecast, which no real forecast could have, and the error still moved by less than 1.6 %. That saved me from building a data feed for it.
- Ranges that widen after every miss. They held 79 % when updated daily, but won no slot on the weekly schedule the pipeline really uses.
- Chiang Mai. The same code ran there, but beat persistence for PM2.5 by only 5 to 12 %, against 15 to 26 % in Bangkok. Paused until there are more stations.

I keep the numbers and scripts for these in [`experiments/`](../experiments/README.md), mainly so I don't try the same idea again in six months.

## Keeping an eye on it

A scheduled job can finish with a green tick and publish nothing new. So three times a day a health check reads the published files back, and opens a GitHub issue if something is stale, if a slot is doing significantly worse than persistence, or if a range is holding too few days.

On 13 December it listed eight problems, all of them about accuracy and none about a broken job. By 21 December it was down to three, all of them ranges that hold too few days. The dust forecasts were still running low, though: over the week to 20 December, PM2.5 tomorrow came in 5.5 µg/m³ under the measured value on average. I don't expect every alert to clear by itself.

It also caught something the same day. The station data arrived hours late, so the afternoon job finished with a green tick and left the morning's hourly forecast in place. The health check went red, and running the job again once the data was in fixed it.

## Limits, and what comes next

Five years of station data contain only five haze seasons. The city PM10 figure rests on three stations. And the backtest itself is slightly optimistic, because the best of up to eight candidate models is chosen on the same results I report.

At the end of January 2027 there should be enough days to compare the forecast properly with CAMS, the European global air quality forecast. After April I will score the whole burning season. That will say much more than one odd month can.

Until then I read the backtest differently than I did in November. It is an average over several years, and any single month can land a long way from it. The live scores went up three days after the first commit, which is why I know how far this one did.

## Links

- [Dashboard](https://app-pm25-forecast-1716.azurewebsites.net)
- API: [description](https://func-pm25-api-d0b8.azurewebsites.net/api/help) and [OpenAPI file](https://func-pm25-api-d0b8.azurewebsites.net/api/openapi.json)
- [Code](https://github.com/Putinun-te/Temp_PM25_Predict), with the full model card in the [README](../README.md) and earlier results in [results.md](results.md)
