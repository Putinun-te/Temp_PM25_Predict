# Browser test fixtures

`data/` is a copy of the data branch from 8 December 2026, the files the pages read. The long CSV files are cut to their newest rows. The tests take their expected values from these files, so a newer copy needs no change to the tests.

To refresh it from `web/`:

```bash
for p in gold/forecast.json gold/stations.json gold/hourly_forecast.json gold/live_accuracy_summary.json; do
  gh api "repos/Putinun-te/Temp_PM25_Predict/contents/data/$p?ref=data" -H "Accept: application/vnd.github.raw" > e2e/fixtures/data/$p
done
get() { gh api "repos/Putinun-te/Temp_PM25_Predict/contents/data/$1?ref=data" -H "Accept: application/vnd.github.raw" | { IFS= read -r h; echo "$h"; tail -n "$2"; } > e2e/fixtures/data/$1; }
get silver/daily_city.csv 70; get gold/forecast_history.csv 400; get gold/live_accuracy.csv 700; get gold/live_accuracy_stations.csv 1500
```

Run the tests with `npm run build && npm run test:e2e`. The first time on a machine, `npx playwright install chromium` downloads the browser.
