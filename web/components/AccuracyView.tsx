"use client";

import { useEffect, useMemo, useState } from "react";
import { accuracyTable, chanceTable, matchPercent, recentScored, scoredLabels, scoredSeries } from "@/lib/accuracy";
import { dataBase, loadAccuracy } from "@/lib/data";
import { dayLabel, fmt } from "@/lib/format";
import type { AccuracySummary, ScoredForecast } from "@/lib/types";
import AccuracyChart from "./AccuracyChart";
import { useLang } from "./LangProvider";

const TARGET_NAMES: Record<string, { en: string; th: string }> = {
  pm25: { en: "PM2.5", th: "PM2.5" },
  pm10: { en: "PM10", th: "PM10" },
  temp_c: { en: "Temperature", th: "อุณหภูมิ" },
  rh_pct: { en: "Humidity", th: "ความชื้น" },
};

const UNITS: Record<string, string> = { pm25: "µg/m³", pm10: "µg/m³", temp_c: "°C", rh_pct: "%" };
const CHART_DAYS = 60;

const EXTRA_KINDS = {
  hourly: "kindHourly",
  hourly_afternoon: "kindHourlyAfternoon",
  hourly_evening: "kindHourlyEvening",
  hourly_pm10: "kindHourlyPm10",
  hourly_pm10_afternoon: "kindHourlyPm10Afternoon",
  hourly_pm10_evening: "kindHourlyPm10Evening",
  stations: "kindStations",
  stations_pm10: "kindStationsPm10",
} as const;

const CHANCE_KINDS = {
  city_pm25: "kindCityPm25",
  city_pm10: "kindCityPm10",
  stations: "kindStations",
  stations_pm10: "kindStationsPm10",
} as const;

function percent(value: number | null): string {
  return value === null || Number.isNaN(value) ? "n/a" : `${Math.round(value * 100)}%`;
}

export default function AccuracyView() {
  const { lang, t } = useLang();
  const [summary, setSummary] = useState<AccuracySummary | null>(null);
  const [scored, setScored] = useState<ScoredForecast[]>([]);
  const [loaded, setLoaded] = useState(false);
  const [windowDays, setWindowDays] = useState(30);
  const [chartTarget, setChartTarget] = useState("pm25");
  const [chartLabel, setChartLabel] = useState("tomorrow");

  useEffect(() => {
    loadAccuracy(dataBase(window.location.search)).then((result) => {
      setSummary(result.summary);
      setScored(result.scored);
      setLoaded(true);
    });
  }, []);

  const rows = summary ? accuracyTable(summary, windowDays) : [];
  const extras = (Object.keys(EXTRA_KINDS) as (keyof typeof EXTRA_KINDS)[]).flatMap((kind) =>
    (summary?.[kind] ?? [])
      .filter((row) => row.window_days === windowDays && row.n > 0)
      .sort((a, b) => a.label.localeCompare(b.label))
      .map((row) => ({ kind, ...row })),
  );
  const chances = summary ? chanceTable(summary, windowDays) : [];
  const recent = recentScored(scored, "pm25", "tomorrow", 14);
  const chartLabels = scoredLabels(scored, chartTarget);
  const shownLabel = chartLabels.includes(chartLabel) ? chartLabel : (chartLabels[0] ?? chartLabel);
  const series = useMemo(() => scoredSeries(scored, chartTarget, shownLabel, CHART_DAYS), [scored, chartTarget, shownLabel]);
  const chartText = useMemo(
    () => ({ measured: t("actual"), forecast: t("forecast"), range: t("publishedRange") }),
    [t],
  );

  return (
    <>
      <h1>{t("accuracyTitle")}</h1>
      <p className="sub">
        {summary?.latest_scored ? `${t("latestScored")}: ${summary.latest_scored}` : loaded ? "" : t("loading")}
      </p>
      <p className="note">{t("accuracyIntro")}</p>

      {loaded && rows.length === 0 && <p className="note">{t("noScores")}</p>}

      {summary && summary.alerts.length > 0 && (
        <div className="alert" role="status">
          <strong>{t("alerts")}</strong>
          <ul>
            {summary.alerts.map((alert) => (
              <li key={alert}>{alert}</li>
            ))}
          </ul>
        </div>
      )}

      {rows.length > 0 && (
        <>
          <div className="lang" role="group" aria-label={t("window")}>
            {(summary?.windows ?? [7, 30, 90]).map((days) => (
              <button key={days} type="button" aria-pressed={windowDays === days} className={windowDays === days ? "active" : ""} onClick={() => setWindowDays(days)}>
                {days} {t("days")}
              </button>
            ))}
          </div>
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>{t("target")}</th>
                  <th>{t("horizon")}</th>
                  <th>{t("source")}</th>
                  <th>{t("scored")}</th>
                  <th>{t("matchAverage")}</th>
                  <th>{t("mae")}</th>
                  <th>{t("persistenceMae")}</th>
                  <th>{t("skill")}</th>
                  <th>{t("coverage")}</th>
                </tr>
              </thead>
              <tbody>
                {rows.map((row) => {
                  const skill = row.skill_vs_persistence;
                  return (
                    <tr key={`${row.target}-${row.label}-${row.source}`}>
                      <td>{TARGET_NAMES[row.target]?.[lang] ?? row.target}</td>
                      <td>{dayLabel(row.label, t)}</td>
                      <td>{row.source === "tmd" ? t("tmd") : t("ourForecast")}</td>
                      <td>{row.n}</td>
                      <td>{percent((matchPercent(row.mape_pct) ?? Number.NaN) / 100)}</td>
                      <td>{fmt(row.mae, 2)}</td>
                      <td>{fmt(row.persistence_mae, 2)}</td>
                      <td className={skill === null ? "" : skill > 0 ? "good" : "bad"}>{percent(skill)}</td>
                      <td>{row.source === "tmd" ? "–" : percent(row.coverage)}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </>
      )}

      {extras.length > 0 && (
        <>
          <h2>{t("extraTitle")}</h2>
          <p className="note">{t("extraIntro")}</p>
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>{t("kind")}</th>
                  <th>{t("horizon")}</th>
                  <th>{t("scored")}</th>
                  <th>{t("matchAverage")}</th>
                  <th>{t("mae")}</th>
                  <th>{t("baselineMae")}</th>
                  <th>{t("skill")}</th>
                  <th>{t("coverage")}</th>
                </tr>
              </thead>
              <tbody>
                {extras.map((row) => {
                  const skill =
                    row.paired_mae !== null && row.persistence_mae ? 1 - row.paired_mae / row.persistence_mae : null;
                  return (
                    <tr key={`${row.kind}-${row.label}`}>
                      <td>{t(EXTRA_KINDS[row.kind])}</td>
                      <td>{dayLabel(row.label, t)}</td>
                      <td>{row.n}</td>
                      <td>{percent((matchPercent(row.mape_pct) ?? Number.NaN) / 100)}</td>
                      <td>{fmt(row.mae, 2)}</td>
                      <td>{fmt(row.persistence_mae, 2)}</td>
                      <td className={skill === null ? "" : skill > 0 ? "good" : "bad"}>{percent(skill)}</td>
                      <td>{percent(row.coverage)}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </>
      )}

      {chances.length > 0 && (
        <>
          <h2>{t("chanceTitle")}</h2>
          <p className="note">{t("chanceIntro")}</p>
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>{t("kind")}</th>
                  <th>{t("horizon")}</th>
                  <th>{t("threshold")}</th>
                  <th>{t("scored")}</th>
                  <th>{t("chanceEvents")}</th>
                  <th>{t("brier")}</th>
                  <th>{t("baseRateBrier")}</th>
                </tr>
              </thead>
              <tbody>
                {chances.map((row) => {
                  const better =
                    row.brier === null || row.brier === undefined || row.base_rate_brier === null || row.base_rate_brier === undefined
                      ? ""
                      : row.brier < row.base_rate_brier
                        ? "good"
                        : "bad";
                  return (
                    <tr key={`${row.kind}-${row.label}-${row.threshold}`}>
                      <td>{t(CHANCE_KINDS[row.kind])}</td>
                      <td>{dayLabel(row.label, t)}</td>
                      <td>&gt; {row.threshold}</td>
                      <td>{row.chance_n}</td>
                      <td>{row.chance_events ?? 0}</td>
                      <td className={better}>{fmt(row.brier ?? null, 3)}</td>
                      <td>{fmt(row.base_rate_brier ?? null, 3)}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </>
      )}

      {scored.length > 0 && (
        <>
          <h2>{t("accuracyChartTitle")}</h2>
          <div className="lang" role="group" aria-label={t("target")}>
            {Object.keys(UNITS).map((target) => (
              <button key={target} type="button" aria-pressed={chartTarget === target} className={chartTarget === target ? "active" : ""} onClick={() => setChartTarget(target)}>
                {TARGET_NAMES[target]?.[lang] ?? target}
              </button>
            ))}
          </div>
          <div className="lang wrap" role="group" aria-label={t("horizon")}>
            {chartLabels.map((label) => (
              <button key={label} type="button" aria-pressed={shownLabel === label} className={shownLabel === label ? "active" : ""} onClick={() => setChartLabel(label)}>
                {dayLabel(label, t)}
              </button>
            ))}
          </div>
          <div className="chart">
            {series.length > 0 && (
              <AccuracyChart
                points={series}
                unit={`${TARGET_NAMES[chartTarget]?.[lang] ?? chartTarget} (${UNITS[chartTarget]})`}
                labels={chartText}
                description={`${TARGET_NAMES[chartTarget]?.en ?? chartTarget} forecast for ${shownLabel} against measured daily means, newest ${CHART_DAYS} scored days`}
              />
            )}
          </div>
          <p className="note">{t("accuracyChartNote")}</p>
        </>
      )}

      {recent.length > 0 && (
        <>
          <h2>{t("recentErrors")}</h2>
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>{t("date")}</th>
                  <th>{t("forecast")}</th>
                  <th>{t("actual")}</th>
                  <th>{t("error")}</th>
                  <th>{t("match")}</th>
                </tr>
              </thead>
              <tbody>
                {recent.map((row) => (
                  <tr key={row.period}>
                    <td>{row.period}</td>
                    <td>{fmt(row.forecast)}</td>
                    <td>{fmt(row.actual)}</td>
                    <td>{fmt(row.abs_error)}</td>
                    <td>
                      {row.actual && row.abs_error !== null
                        ? `${fmt(matchPercent((row.abs_error / row.actual) * 100), 0)}%`
                        : "n/a"}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </>
  );
}
