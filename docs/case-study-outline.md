# Case study outline (draft, 2026-12-11)

Written on 18 December 2026 and updated on 21 December: [case-study.md](case-study.md), with a Thai version in [case-study.th.md](case-study.th.md). Where the outline and the article differ, the article has the checked numbers.

Outline for an article about the project's first live month. Numbers marked **[report]** come from `experiments/live_report.py` after the 12–13 December retrain; everything else is already in [results.md](results.md), [portfolio.md](portfolio.md) and [experiments/README.md](../experiments/README.md).

## Frame

- **Working titles**
  - "The backtest said 25 % better. Here is what one month live said."
  - "A Bangkok PM2.5 forecast that has to beat 'same as yesterday' every day"
  - "Building a forecast that is honest about its own error"
- **Reader:** someone reviewing a data or ML portfolio (internship, graduate role), or an engineer curious about small ML systems. Knows what MAE and a train/test split are; does not know Bangkok air quality.
- **Length:** about 2,000–2,500 words in English, 5–6 figures, one table per section at most. The Thai version shares the figures.
- **Thesis:** a forecast that publishes only where it beats simple rules, scores itself every day and says how wide its range is will still be surprised by live data. What matters is that it notices and says so. The first month shows both: where live matched the backtest, and where it did not and why.

## Sections

### 1. Hook: a week the forecast ran high
- Figure: `media/accuracy-chart.png` (19–23 November, forecast above the measured days).
- November 2026 was cleaner than any earlier November; the model kept forecasting a usual November.
- Question for the article: did one month of live forecasts keep the backtest's promise?

### 2. The problem and the constraints
- City-average PM2.5 above the Thai standard (37.5 µg/m³) on 14 to 36 % of measured days from December to March; official forecasts rarely say how far to trust them.
- Constraints that shaped every choice: public data only, no server of its own, a student Azure subscription, every cloud part optional.
- Started 10 November 2026; about 150 commits and 297 Python tests a month later.

### 3. The system in one picture
- Figure: `architecture.svg`.
- One `data` branch is the only state; each GitHub Actions job reads it, adds to it and writes one commit.
- Dashboard and API read the branch directly, so a forecast appears without a deploy.
- Keep this short: one paragraph and the figure.

### 4. Honest by design
- Walk-forward evaluation, no hindsight: the weather forecast as issued before each day (Previous Runs), the biggest single gain.
- Every slot competes with persistence, the 7-day mean and the same weekday; a promotion gate publishes the rule if the model does not win by 1 %.
- Backtest table: four targets × today / tomorrow / 3 days / 6 days (from results.md).
- Ranges meant to hold 80 %, scored on held-out data; "score the selection, not only the winner" (humidity 84 % → about 70 %).
- Figure: `media/drivers.png`, every PM forecast explained with exact Shapley values.

### 5. The first month live
- **[report]** headline: beats persistence in X of 28 slots, Y flagged (dry run to 9 December: 18 of 28, 5 flagged).
- **[report]** table: live MAE and skill against backtest in the same season, for PM2.5 and temperature at today / tomorrow / day 3.
- **[report]** 80 % ranges: live coverage per target against backtest.
- New figure **[report]**: live skill against backtest skill per slot (dot plot, one dot per slot, diagonal = as promised).

### 6. What live data caught that the backtest did not
1. **A cleaner season.** The day-before PM2.5 forecast sat at 24–27 µg/m³ while measured days were 14–19.
   - Fixes: model the change from the last value (bias of tomorrow +3.0 → +1.1); PM bias correction per slot from 7 December.
   - Why the health alert for PM2.5 two and three days ahead stays on: the 30-day window still holds days from before the correction. Expected to clear in early January 2027.
2. **A safeguard that froze old models.** The 14-day rule kept seven models without the weather forecast features; temperature tomorrow missed by 1.5 °C where the new model missed by 0.7.
3. **Inherited weather forecast bias.** The JMA forecast ran 0.6 °C cold; the temperature correction followed it.
   - **[report]** verdict on the watch item: on the 11 days to 9 December the correction raised temperature tomorrow's MAE from 0.63 to 0.85 °C. Keep, change or drop it.
4. **Ranges on a cold start.** Temperature tomorrow's range held 52–54 % live; the 90-day range method needs weeks of errors first.
   - **[report]** coverage after the quantile ranges took effect (adopted 8 December, live from the 12–13 December retrain).

### 7. Ideas that did not make it
- One short line each, with its number: wind-weighted fire power (worse everywhere), boundary layer upper bound (< 1.6 %), adaptive conformal ranges (won no slot under a weekly refit), season anomaly (median +1.9 %).
- Chiang Mai: the pipeline ran on a second city; fires added 2–3 % up to two days ahead, PM2.5 beat persistence by 5–12 % against Bangkok's 15–26 %. Paused, not dropped.
- Point: recording rejected ideas with numbers stops the same idea coming back.

### 8. Operations: watch the outputs, not the jobs
- Small timing details: TMD publishes after the morning job starts, station hours arrive two to three hours late, GitHub starts schedules up to 40 minutes late.
- The health check reads the published files back three times a day and opens an issue; a known problem passes with a warning.
- Example: the 9 December alert, what it said and why no code changed.

### 9. Limits and what comes next
- Five haze seasons, PM10 on three city stations, a small optimism from choosing between two candidates on the same folds.
- Next: CAMS comparison (late January 2027), the burning season summary (after April 2027).

### 10. Links
- Dashboard, API (`/help`, `/openapi.json`), repository.

## Still to collect after the 12–13 December retrain

| Item | Source |
|---|---|
| Train duration against the 150-minute timeout | Daily forecast run log |
| Range method per slot, quantile low/high present | `models/registry.json`, `gold/forecast.json` |
| Incumbent rule on PM2.5 day 4 and PM10 day 3 | `registry.json` reason field |
| Live against backtest, coverage, bias correction table | `out/live_report.md` |
| Live-against-backtest dot plot | New, from the report's tables |

## Decided

- Language (2026-12-11): English, with a Thai version written from the finished English text, not translated line by line. Files: `docs/case-study.md` and `docs/case-study.th.md`.
- Editing (2026-12-11): both drafts go through the humanizer skill before they are published, with every number checked again against the report afterwards.

## Open choices

- Where it goes: `docs/` in the repository, a blog (Medium, dev.to) or both.
