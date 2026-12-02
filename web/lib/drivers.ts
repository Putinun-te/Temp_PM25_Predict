import type { Drivers } from "./types";

export interface DriverPart {
  group: string;
  value: number;
}

/** Parts large enough to show at one decimal place, largest push first. */
export function visibleParts(drivers: Drivers): DriverPart[] {
  return Object.entries(drivers.parts)
    .filter((entry): entry is [string, number] => typeof entry[1] === "number" && Math.abs(entry[1]) >= 0.05)
    .map(([group, value]) => ({ group, value }))
    .sort((a, b) => Math.abs(b.value) - Math.abs(a.value));
}

/** The model forecast the parts add up to, before any bias correction. */
export function modelValue(drivers: Drivers): number {
  const sum = Object.values(drivers.parts).reduce<number>((total, part) => total + (part ?? 0), 0);
  return Math.round((drivers.typical + sum) * 10) / 10;
}

export function signed(value: number): string {
  return `${value > 0 ? "+" : value < 0 ? "−" : ""}${Math.abs(value).toFixed(1)}`;
}
