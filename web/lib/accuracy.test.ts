import { describe, expect, it } from "vitest";
import { chanceTable, scoredLabels, scoredSeries } from "./accuracy";
import type { AccuracySummary, ScoredForecast } from "./types";

const row = { source: "forecast" as const, n: 10, mae: 1, persistence_mae: 2, skill_vs_persistence: 0.5, coverage: 0.8 };
const extra = { n: 100, days: 10, mae: 1, mape_pct: 5, paired_mae: 1, persistence_mae: 2, coverage: 0.8 };

describe("chanceTable", () => {
  it("keeps only scored chances, city before stations, by horizon", () => {
    const summary: AccuracySummary = {
      generated_at: "now",
      latest_scored: "2026-11-20",
      windows: [7, 30, 90],
      alerts: [],
      rows: [
        { ...row, target: "pm25", label: "tomorrow", window_days: 30, chance_n: 9, chance_events: 1, brier: 0.05, base_rate_brier: 0.09 },
        { ...row, target: "pm25", label: "today", window_days: 30, chance_n: 10, chance_events: 2, brier: 0.04, base_rate_brier: 0.16 },
        { ...row, target: "pm25", label: "today", window_days: 7, chance_n: 7, brier: 0.1, base_rate_brier: 0.1 },
        { ...row, target: "temp_c", label: "today", window_days: 30 },
        { ...row, source: "tmd", target: "pm25", label: "today", window_days: 30, chance_n: 3 },
      ],
      stations: [{ ...extra, label: "today", window_days: 30, chance_n: 200, chance_events: 12, brier: 0.06, base_rate_brier: 0.05 }],
      stations_pm10: [{ ...extra, label: "today", window_days: 30 }],
    };
    const table = chanceTable(summary, 30);
    expect(table.map((r) => `${r.kind}:${r.label}:${r.threshold}`)).toEqual([
      "city_pm25:today:37.5",
      "city_pm25:tomorrow:37.5",
      "stations:today:37.5",
    ]);
    expect(table[2]?.chance_events).toBe(12);
  });

  it("lists every scored band edge", () => {
    const summary: AccuracySummary = {
      generated_at: "now",
      latest_scored: "2026-11-21",
      windows: [7],
      alerts: [],
      rows: [
        {
          ...row,
          target: "pm25",
          label: "today",
          window_days: 7,
          chance_n: 1,
          chances: [
            { threshold: 75, chance_n: 1, chance_events: 0, brier: 0, base_rate_brier: 0 },
            { threshold: 25, chance_n: 1, chance_events: 1, brier: 0.01, base_rate_brier: 0 },
          ],
        },
      ],
    };
    expect(chanceTable(summary, 7).map((r) => r.threshold)).toEqual([25, 75]);
  });
});

describe("scoredSeries", () => {
  const scoredRow = (period: string, extra: Partial<ScoredForecast> = {}): ScoredForecast => ({
    as_of: period, period, label: "tomorrow", target: "pm25", source: "forecast",
    forecast: 20, low: 15, high: 25, actual: 21, abs_error: 1, ...extra,
  });

  it("keeps our measured forecasts for one slot, oldest first, newest days only", () => {
    const rows = [
      scoredRow("2026-11-03"),
      scoredRow("2026-11-01"),
      scoredRow("2026-11-02", { actual: null }),
      scoredRow("2026-11-04", { source: "tmd" }),
      scoredRow("2026-11-05", { label: "today" }),
      scoredRow("2026-11-06", { low: undefined, high: undefined }),
    ];
    expect(scoredSeries(rows, "pm25", "tomorrow", 2)).toEqual([
      { date: "2026-11-03", forecast: 20, low: 15, high: 25, actual: 21 },
      { date: "2026-11-06", forecast: 20, low: null, high: null, actual: 21 },
    ]);
  });

  it("lists the scored horizons in day order", () => {
    const rows = [scoredRow("2026-11-01", { label: "day3" }), scoredRow("2026-11-01", { label: "today" }), scoredRow("2026-11-01")];
    expect(scoredLabels(rows, "pm25")).toEqual(["today", "tomorrow", "day3"]);
  });
});
