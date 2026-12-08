"use client";

import { useEffect, useRef } from "react";
import "leaflet/dist/leaflet.css";
import { bandFor } from "@/lib/aqi";
import { latestStationValue } from "@/lib/data";
import { dayLabel, fmt } from "@/lib/format";
import { type HeatGrid, type HeatPoint, heatGrid } from "@/lib/heat";
import { DAY_LABELS, type DayLabel, type StationForecast, type StationsFile } from "@/lib/types";
import { useLang } from "./LangProvider";

const NO_DATA = "#9a9890";
const HEAT_CELLS = 120;
const HEAT_ALPHA = 0.5;

/** Paints the grid in the band colours, fading out away from the stations. */
function heatImage(grid: HeatGrid): string | null {
  const canvas = document.createElement("canvas");
  canvas.width = grid.columns;
  canvas.height = grid.rows;
  const context = canvas.getContext("2d");
  if (!context) return null;
  const image = context.createImageData(grid.columns, grid.rows);
  grid.values.forEach((value, index) => {
    const color = bandFor("pm25", value)?.color;
    if (!color) return;
    image.data[index * 4] = parseInt(color.slice(1, 3), 16);
    image.data[index * 4 + 1] = parseInt(color.slice(3, 5), 16);
    image.data[index * 4 + 2] = parseInt(color.slice(5, 7), 16);
    image.data[index * 4 + 3] = Math.round(255 * HEAT_ALPHA * grid.weights[index]!);
  });
  context.putImageData(image, 0, 0);
  return canvas.toDataURL();
}

function escapeHtml(text: string): string {
  return text.replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
}

export type MapMode = "measured" | DayLabel;

interface Props {
  data: StationsFile;
  forecasts?: StationForecast[];
  mode?: MapMode;
  /** Colour the space between stations with an estimate from the stations around it. */
  heat?: boolean;
}

export default function StationMap({ data, forecasts = [], mode = "measured", heat = false }: Props) {
  const element = useRef<HTMLDivElement>(null);
  const { lang, t } = useLang();

  useEffect(() => {
    if (!element.current) return;
    let removed = false;
    let cleanup = () => undefined as void;
    // Leaflet touches window on import, so it loads only in the browser.
    import("leaflet").then((L) => {
      if (removed || !element.current) return;
      const map = L.map(element.current, { scrollWheelZoom: false });
      L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
        maxZoom: 18,
        attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
      }).addTo(map);
      const date = data.dates.at(-1) ?? "";
      const points: [number, number][] = [];
      const heatPoints: HeatPoint[] = [];
      for (const station of data.stations) {
        const measured = latestStationValue(station.pm25);
        const pm10 = latestStationValue(station.pm10);
        const forecast = forecasts.find((item) => item.location_id === station.location_id);
        // The disc shows the selected value; the popup always lists all three.
        const pm25 = mode === "measured" ? measured : (forecast?.[mode]?.pm25 ?? null);
        const band = bandFor("pm25", pm25);
        const position: [number, number] = [station.latitude, station.longitude];
        points.push(position);
        if (pm25 !== null) heatPoints.push({ latitude: station.latitude, longitude: station.longitude, value: pm25 });
        const label = band ? (lang === "th" ? band.th : band.en) : t("noData");
        const lines = [
          `<strong>${escapeHtml(station.name)}</strong>`,
          escapeHtml(station.locality),
          `${t("mapMeasured")} ${date}: PM2.5 ${measured === null ? t("noData") : `${fmt(measured)} µg/m³`}`,
        ];
        const name = (key: DayLabel) => (key === "today" ? t("mapToday") : key === "tomorrow" ? t("mapTomorrow") : dayLabel(key, t));
        for (const key of DAY_LABELS) {
          const value = forecast?.[key];
          if (value && value.pm25 !== null) {
            lines.push(`${name(key)}: ${fmt(value.pm25)} (${fmt(value.low)}–${fmt(value.high)})`);
          }
        }
        lines.push(label);
        if (station.pm10) lines.push(`PM10 ${pm10 === null ? t("noData") : `${fmt(pm10)} µg/m³`}`);
        for (const key of DAY_LABELS) {
          const value = forecast?.[key]?.pm10;
          if (value && value.pm10 !== null) {
            lines.push(`PM10 ${name(key)}: ${fmt(value.pm10)} (${fmt(value.low)}–${fmt(value.high)})`);
          }
        }
        // Relative, so the link also works under the GitHub Pages base path.
        lines.push(`<a href="station/?id=${station.location_id}&lang=${lang}">${escapeHtml(t("stationDetails"))} →</a>`);
        // A coloured disc with the value inside, readable without opening the popup.
        const icon = L.divIcon({
          className: "station-marker",
          html: `<span style="background:${band?.color ?? NO_DATA}">${pm25 === null ? "–" : fmt(pm25, 0)}</span>`,
          iconSize: [30, 30],
          iconAnchor: [15, 15],
        });
        L.marker(position, { icon, title: station.name }).bindPopup(lines.join("<br>")).addTo(map);
      }
      const grid = heat ? heatGrid(heatPoints, HEAT_CELLS, HEAT_CELLS) : null;
      const url = grid && heatImage(grid);
      if (grid && url) {
        const { south, west, north, east } = grid.bounds;
        L.imageOverlay(url, [[south, west], [north, east]], { className: "heat-layer", interactive: false }).addTo(map);
      }
      if (points.length) map.fitBounds(L.latLngBounds(points), { padding: [24, 24] });
      cleanup = () => map.remove();
    });
    return () => {
      removed = true;
      cleanup();
    };
  }, [data, forecasts, mode, heat, lang, t]);

  return <div ref={element} className="map" role="region" aria-label={t("stationsMap")} />;
}
