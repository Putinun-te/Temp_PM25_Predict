# Project summary: Bangkok air quality forecast

A one-page overview for a portfolio or internship application. The full results are in [results.md](results.md) and the model card in the [README](../README.md).

**Repository:** https://github.com/Putinun-te/Temp_PM25_Predict

## In one paragraph

An automated pipeline that forecasts PM2.5, PM10, temperature and humidity for Bangkok from public data, seven days ahead (daily, city-wide and for 20 stations) and hour by hour to the end of tomorrow. It publishes a range and the chance of exceeding the Thai PM2.5 standard with every forecast, and scores every published forecast against what was measured. GitHub Actions runs everything; there is no server to maintain. A dashboard, a JSON API with an OpenAPI description and a Power BI report read the results.

## Results

![Published PM2.5 forecasts for tomorrow against the daily mean measured afterwards, 12 to 30 November 2026, with the published 80 % range as a band](media/accuracy-chart.png)

*The live accuracy page: every forecast published for the next day, the range published with it, and what was measured afterwards. Some weeks it runs high, as in 19 to 23 November; the page shows those weeks too.*

- The model cuts the error of the best simple rule by 10 to 30 %. For example, PM2.5 tomorrow: 4.28 µg/m³ mean absolute error against 5.29 for "same as yesterday", out of sample.
- A forecast slot publishes a model only if it beats every simple rule by 1 % over all test folds and over the newest 90 days; otherwise it publishes the rule.
- Ranges meant to hold 80 % of outcomes are checked on held-out data, and live coverage is monitored.

![The dashboard's "Why this forecast?" panel for 5 December 2026: a typical day at 27.7 µg/m³, then wind +3.5, recent dust +2.9 and rain, humidity and cloud +2.5, reaching the model's 35.8](media/drivers.png)

*Every model forecast comes with its reasons. On 4 December the PM2.5 forecast for the next day was 35.8 µg/m³, against 27.7 on a typical early-December day: light wind, dust already in the air and damp weather pushed it up. The parts are exact Shapley values over seven groups of inputs, so they add up to the forecast.*

## What it shows

| Area | What was done |
|---|---|
| Data engineering | Incremental ingestion from five public sources (OpenAQ, Open-Meteo, NASA FIRMS, TMD, GISTDA); bronze/silver/gold layers on a git branch, the growing station file split by year to stay under GitHub's file limits; data quality checks; loading into Azure SQL |
| Machine learning | Walk-forward evaluation with no look-ahead, baselines for every forecast, a promotion gate, gradient boosting and random forests, calibrated ranges and exceedance probabilities, bias correction where it pays per slot, exact grouped Shapley values that explain each published forecast |
| Experiment discipline | Every candidate feature tested with and without it on the same folds; rejected ideas recorded with their numbers (wind-weighted fire power, ventilation, adaptive ranges), with scripts in `experiments/`; the published forecasts are scored against the CAMS global forecast as the season goes on |
| MLOps and monitoring | Scheduled retraining, live scoring of every forecast, a fallback run when the morning forecast fails, a health check three times a day that opens a GitHub issue on stale or degraded output, a weekly summary issue that also says what moved the forecasts |
| Software engineering | Python package with 284 pytest tests; TypeScript API (Azure Functions) and Next.js dashboard with 43 Vitest tests and Playwright browser tests of the built pages before each deploy; an OpenAPI contract checked from both sides, so a pipeline change that would break API clients fails in CI |
| Cloud and BI | Azure Functions, App Service, Blob Storage, Azure SQL and Power BI, all optional: the forecast keeps running without them |

## Tech stack

Python (pandas, scikit-learn, joblib, pytest) · GitHub Actions · TypeScript · Next.js, Chart.js, Leaflet · Azure Functions, Azure SQL, App Service · Power BI · Firebase · OpenAPI 3.1, JSON Schema

## Lessons worth telling

- **Beat the baseline or say so.** A model goes live only where it beats simple rules, and the gate has switched slots back to a rule more than once.
- **No hindsight in training.** Using the weather forecast as it was issued before each day, not the observed weather, was the single biggest gain, and the only honest way to get it.
- **Score the selection, not only the winner.** Choosing a range method on one year and reporting it on the same year made humidity ranges look fixed (84 %); repeating the choice a year earlier showed about 70 %.
- **Watch the outputs, not just the jobs.** A job can succeed and publish nothing new, so the health check reads the published files back.
- **Check that an explanation is stable before showing it.** The first version compared each forecast with 60 evenly spread typical days. Recomputing one day with all of them (about 220) moved the typical value by up to 1.0 µg/m³ and a part by up to 0.6, as big as many of the parts themselves, so the published parts now use every typical day.

## สรุปภาษาไทย

ระบบพยากรณ์ PM2.5, PM10, อุณหภูมิ และความชื้นของกรุงเทพฯ จากข้อมูลสาธารณะ ล่วงหน้า 7 วัน (รายวัน ทั้งเมืองและ 20 สถานี) และรายชั่วโมงจนถึงสิ้นวันพรุ่งนี้ ทุกค่าพยากรณ์มีช่วงความเชื่อมั่นและโอกาสเกินมาตรฐาน และถูกให้คะแนนเทียบกับค่าที่วัดได้จริงทุกวัน GitHub Actions รันทั้งหมดโดยไม่มีเซิร์ฟเวอร์ของตัวเอง ผลแสดงผ่าน dashboard, JSON API (มี OpenAPI) และ Power BI โมเดลลดความคลาดเคลื่อนจากวิธีพื้นฐานที่ดีที่สุดได้ 10–30 % และเผยแพร่เฉพาะช่องที่ชนะวิธีพื้นฐานเท่านั้น ค่าพยากรณ์ PM ทุกค่าที่มาจากโมเดลมีคำอธิบายว่าปัจจัยใด (ลม ฝน ฝุ่นช่วงก่อนหน้า จุดเผา ฯลฯ) ดันค่าขึ้นหรือลงจากวันปกติเท่าไร คำนวณด้วย Shapley value แบบแม่นตรง
