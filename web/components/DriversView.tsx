"use client";

import { useState } from "react";
import { modelValue, signed, visibleParts } from "@/lib/drivers";
import { biasNote, dayLabel, fmt } from "@/lib/format";
import type { StringKey } from "@/lib/i18n";
import type { DailyForecast, Drivers } from "@/lib/types";
import { useLang } from "./LangProvider";

type Target = "pm25" | "pm10";

const GROUP_KEYS: Record<string, StringKey> = {
  recent: "driverRecent",
  modelled: "driverModelled",
  wind: "driverWind",
  rain: "driverRain",
  temperature: "driverTemperature",
  fires: "driverFires",
  calendar: "driverCalendar",
  other: "driverOther",
};

function driversOf(day: DailyForecast, target: Target): Drivers | undefined {
  return target === "pm25" ? day.pm25_drivers : day.pm10_drivers;
}

/** How much each group of inputs moved a model forecast away from a typical day at this time of year. */
export default function DriversView({ days }: { days: DailyForecast[] }) {
  const { t } = useLang();
  const explained = days.filter((day) => day.pm25_drivers || day.pm10_drivers);
  const [label, setLabel] = useState<string>(
    explained.find((day) => day.label === "tomorrow")?.label ?? explained[0]?.label ?? "",
  );
  const [target, setTarget] = useState<Target>("pm25");
  const day = explained.find((item) => item.label === label) ?? explained[0];
  if (!day) return null;

  const shown: Target = driversOf(day, target) ? target : target === "pm25" ? "pm10" : "pm25";
  const drivers = driversOf(day, shown) as Drivers;
  const parts = visibleParts(drivers);
  // The published value also carries the recent-error correction, which the parts do not explain.
  const adjusted = biasNote(shown === "pm25" ? day.pm25_bias : day.pm10_bias, t, "µg/m³");
  const widest = Math.max(...parts.map((part) => Math.abs(part.value)), 0.1);
  const name = shown === "pm25" ? "PM2.5" : "PM10";

  return (
    <>
      <h2>{t("driversTitle")}</h2>
      <div>
        <div className="lang wrap" role="group" aria-label={t("driversTitle")}>
          {explained.map((item) => (
            <button key={item.label} type="button" aria-pressed={item.label === day.label} className={item.label === day.label ? "active" : ""} onClick={() => setLabel(item.label)}>
              {dayLabel(item.label, t)}
            </button>
          ))}
        </div>{" "}
        <div className="lang" role="group" aria-label={t("target")}>
          {(["pm25", "pm10"] as const).map((option) => (
            <button
              key={option}
              type="button"
              disabled={!driversOf(day, option)}
              aria-pressed={shown === option}
              className={shown === option ? "active" : ""}
              onClick={() => setTarget(option)}
            >
              {option === "pm25" ? "PM2.5" : "PM10"}
            </button>
          ))}
        </div>
      </div>
      <div className="drivers card">
        <p className="drivers-total">
          {t("driversTypical")} <strong>{drivers.typical.toFixed(1)}</strong> µg/m³
        </p>
        <ul>
          {parts.map((part) => {
            const width = `${(Math.abs(part.value) / widest) * 50}%`;
            return (
              <li key={part.group}>
                <span className="drivers-name">{t(GROUP_KEYS[part.group] ?? "driverOther")}</span>
                <span className="drivers-track" aria-hidden="true">
                  <span className={part.value > 0 ? "drivers-bar up" : "drivers-bar down"} style={part.value > 0 ? { left: "50%", width } : { right: "50%", width }} />
                </span>
                <span className={part.value > 0 ? "drivers-value up" : "drivers-value down"}>{signed(part.value)}</span>
              </li>
            );
          })}
        </ul>
        <p className="drivers-total">
          {t("driversModel")} {name} <strong>{modelValue(drivers).toFixed(1)}</strong> µg/m³
        </p>
        {adjusted && (
          <p className="drivers-total">
            {adjusted} → <strong>{fmt(day[shown])}</strong> µg/m³
          </p>
        )}
      </div>
      <p className="note">{t("driversNote").replace("{n}", String(drivers.typical_days ?? 60))}</p>
    </>
  );
}
