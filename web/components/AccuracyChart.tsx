"use client";

import { useEffect, useRef } from "react";
import {
  CategoryScale,
  Chart,
  Filler,
  Legend,
  LinearScale,
  LineController,
  LineElement,
  PointElement,
  Tooltip,
} from "chart.js";
import type { SeriesPoint } from "@/lib/accuracy";

Chart.register(LineController, LineElement, PointElement, CategoryScale, LinearScale, Filler, Legend, Tooltip);

function cssVar(name: string): string {
  return getComputedStyle(document.documentElement).getPropertyValue(name).trim();
}

/** "#d1495b" with alpha 0.18 becomes "#d1495b2e"; other colour forms are left as they are. */
export function withAlpha(hex: string, alpha: number): string {
  if (!/^#[0-9a-f]{6}$/i.test(hex)) return hex;
  return hex + Math.round(alpha * 255).toString(16).padStart(2, "0");
}

interface Props {
  points: SeriesPoint[];
  unit: string;
  labels: { measured: string; forecast: string; range: string };
  description: string;
}

/** Published forecasts for one horizon against what was measured, with the published range as a band. */
export default function AccuracyChart({ points, unit, labels, description }: Props) {
  const canvas = useRef<HTMLCanvasElement>(null);

  useEffect(() => {
    if (!canvas.current) return;
    const muted = cssVar("--muted");
    const forecast = cssVar("--forecast");
    const hasRange = points.some((point) => point.low !== null && point.high !== null);
    const chart = new Chart(canvas.current, {
      type: "line",
      data: {
        labels: points.map((point) => point.date),
        datasets: [
          ...(hasRange
            ? [
                {
                  label: labels.range,
                  data: points.map((point) => point.high),
                  borderWidth: 0,
                  pointRadius: 0,
                  backgroundColor: withAlpha(forecast, 0.18),
                  fill: "+1",
                },
                {
                  // Lower edge of the band: hidden from the legend, the band above fills down to it.
                  label: "",
                  data: points.map((point) => point.low),
                  borderWidth: 0,
                  pointRadius: 0,
                  fill: false,
                },
              ]
            : []),
          {
            label: labels.forecast,
            data: points.map((point) => point.forecast),
            borderColor: forecast,
            backgroundColor: forecast,
            borderWidth: 1.5,
            pointRadius: 2,
            fill: false,
          },
          {
            label: labels.measured,
            data: points.map((point) => point.actual),
            borderColor: cssVar("--text"),
            backgroundColor: cssVar("--text"),
            borderWidth: 1.5,
            pointRadius: 2,
            fill: false,
          },
        ],
      },
      options: {
        maintainAspectRatio: false,
        interaction: { mode: "index", intersect: false },
        scales: {
          x: { type: "category", ticks: { maxTicksLimit: 8, color: muted } },
          y: { title: { display: true, text: unit, color: muted }, ticks: { color: muted } },
        },
        plugins: {
          legend: { labels: { color: muted, filter: (item) => item.text !== "" } },
          tooltip: { filter: (item) => item.dataset.label !== "" },
        },
      },
    });
    return () => chart.destroy();
  }, [points, unit, labels.measured, labels.forecast, labels.range]);

  return <canvas ref={canvas} aria-label={description} role="img" />;
}
