import { describe, expect, it } from "vitest";
import { FADE_FROM_KM, FADE_TO_KM, distanceKm, fadeWeight, heatBounds, heatGrid, idw, type HeatPoint } from "./heat";

// Three stations about 11 km apart around central Bangkok.
const points: HeatPoint[] = [
  { latitude: 13.75, longitude: 100.5, value: 20 },
  { latitude: 13.75, longitude: 100.6, value: 40 },
  { latitude: 13.85, longitude: 100.55, value: 60 },
];

describe("distanceKm", () => {
  it("measures a tenth of a degree of latitude as about 11 km", () => {
    expect(distanceKm(13.7, 100.5, 13.8, 100.5)).toBeCloseTo(11.12, 1);
  });
});

describe("idw", () => {
  it("returns a station's own value on the station", () => {
    expect(idw(points, 13.75, 100.6)?.value).toBe(40);
  });

  it("gives the midpoint of two equal-distance stations their mean, pulled by the third", () => {
    const two = idw(points.slice(0, 2), 13.75, 100.55)!;
    expect(two.value).toBeCloseTo(30, 6);
    const three = idw(points, 13.75, 100.55)!;
    expect(three.value).toBeGreaterThan(30);
    expect(three.value).toBeLessThan(60);
  });

  it("leans towards the nearer station", () => {
    const estimate = idw(points.slice(0, 2), 13.75, 100.52)!;
    expect(estimate.value).toBeLessThan(25);
    expect(estimate.nearestKm).toBeCloseTo(distanceKm(13.75, 100.52, 13.75, 100.5), 6);
  });
});

describe("fadeWeight", () => {
  it("is full near a station, gone far from all, and linear between", () => {
    expect(fadeWeight(0)).toBe(1);
    expect(fadeWeight(FADE_FROM_KM)).toBe(1);
    expect(fadeWeight((FADE_FROM_KM + FADE_TO_KM) / 2)).toBeCloseTo(0.5, 6);
    expect(fadeWeight(FADE_TO_KM)).toBe(0);
    expect(fadeWeight(50)).toBe(0);
  });
});

describe("heatGrid", () => {
  it("needs at least three stations with a value", () => {
    expect(heatGrid(points.slice(0, 2), 10, 10)).toBeNull();
    expect(heatGrid([...points.slice(0, 2), { ...points[2]!, value: Number.NaN }], 10, 10)).toBeNull();
  });

  it("covers the stations with room for the fade and leaves far corners empty", () => {
    const grid = heatGrid(points, 40, 40)!;
    const box = heatBounds(points);
    expect(grid.bounds).toEqual(box);
    expect(box.south).toBeLessThan(13.75);
    expect(box.north).toBeGreaterThan(13.85);
    expect(grid.values).toHaveLength(1600);
    expect(grid.weights).toHaveLength(1600);
    // The north-west corner is more than 10 km from every station.
    expect(grid.values[0]).toBeNull();
    expect(grid.weights[0]).toBe(0);
    // Every estimate stays within the stations' values.
    const filled = grid.values.filter((value): value is number => value !== null);
    expect(filled.length).toBeGreaterThan(100);
    expect(Math.min(...filled)).toBeGreaterThanOrEqual(20);
    expect(Math.max(...filled)).toBeLessThanOrEqual(60);
  });
});
