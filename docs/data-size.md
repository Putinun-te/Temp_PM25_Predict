# Data branch size

How big the `data` branch is, how fast it grows, and what to do before it becomes a problem. Measured on 2026-11-30.

## Now

The daily job rewrites the branch as one commit and force-pushes it, so old versions do not build up as history. GitHub reports the repository at 59 MB.

| Part | Files | On disk | Compressed in git |
|---|---|---|---|
| Models (`models/`) | 56 | 154 MB | 52 MB |
| Data (`data/`: bronze, silver, gold) | | 58 MB | 9 MB |
| Total | | 212 MB | 61 MB |

The weather models are the largest single files (random forests, about 7.7 MB each for temperature and humidity three to seven days ahead). Their size depends on the training data, not on the date, so it stays about the same.

The one file that grows every day is `data/bronze/openaq_hourly.csv`: 37 MB, about 950,000 station hours since April 2021. It gains about 660 rows a day (26 KB), or about 9.5 MB a year. Every other data file is either small or rewritten whole.

## Limits that matter

- GitHub warns on any file over 50 MB and refuses files over 100 MB.
- GitHub recommends keeping a repository under 1 GB.
- Every workflow run fetches the branch with `--depth 1`, about 60 MB, six to eight times a day. That is free for a public repository and takes a few seconds.

## When it becomes a problem

At the current rate `openaq_hourly.csv` passes the 50 MB warning around April 2028 and the 100 MB limit around 2033. More stations would bring both closer. Nothing else is near a limit. The repository as a whole stays under 100 MB for years.

## Plan

1. **Split the hourly station file by year before the end of 2027.** Write `data/bronze/openaq_hourly/2026.csv` and so on, and read all the years back as one table. Each file then stays far under the warning, and only the current year changes each day. This is the only change needed.
2. **Watch file size in the health check (done 2026-12-01).** The health check reports any file on the data branch over 45 MB, so a faster growth rate shows up before GitHub refuses the push.
3. **Not worth doing now:**
   - Compressing the saved models (`joblib.dump(..., compress=3)`) cuts a weather model from 7.7 to 2.6 MB on disk. Git already compresses what it stores and sends, though, so the repository and each fetch would shrink only a little.
   - Smaller forests (fewer trees or larger leaves) would change the forecasts and need the full gate run.
   - Moving models out of git (release assets or Actions artifacts) only pays off past several hundred MB.

Revisit this page when GitHub reports the repository above 200 MB, or when any file passes 45 MB.
