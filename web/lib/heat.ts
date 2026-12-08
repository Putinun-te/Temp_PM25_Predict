// Fills the space between stations for the heat map. Inverse distance
// weighting with power 2 was the best simple choice in
// experiments/heat_map.py: leaving each station out in turn over the newest
// year, it missed the station's daily mean by 3.4 µg/m³ on average and
// landed in the right colour band on 72 % of days, against 3.6 µg/m³ and
// 70.5 % for one city mean everywhere. Kriging did no better.

export interface HeatPoint {
  latitude: number;
  longitude: number;
  value: number;
}

export interface HeatBounds {
  south: number;
  west: number;
  north: number;
  east: number;
}

export interface HeatGrid {
  bounds: HeatBounds;
  columns: number;
  rows: number;
  /** Row by row from the north edge; null where no station is near enough. */
  values: (number | null)[];
  /** 1 near a station, falling to 0 at FADE_TO_KM from the nearest one. */
  weights: number[];
}

export const IDW_POWER = 2;
/** Most stations have another within 5 km; past 6 km the estimate fades out. */
export const FADE_FROM_KM = 6;
export const FADE_TO_KM = 10;
/** Fewer stations than this make no map worth drawing. */
export const MIN_HEAT_POINTS = 3;

const EARTH_KM = 6371;

export function distanceKm(lat1: number, lon1: number, lat2: number, lon2: number): number {
  const rad = Math.PI / 180;
  const dLat = (lat2 - lat1) * rad;
  const dLon = (lon2 - lon1) * rad;
  const a = Math.sin(dLat / 2) ** 2 + Math.cos(lat1 * rad) * Math.cos(lat2 * rad) * Math.sin(dLon / 2) ** 2;
  return 2 * EARTH_KM * Math.asin(Math.sqrt(a));
}

/** The estimate at one place and the distance to the nearest station. */
export function idw(points: HeatPoint[], latitude: number, longitude: number): { value: number; nearestKm: number } | null {
  let weighted = 0;
  let total = 0;
  let nearestKm = Infinity;
  for (const point of points) {
    const d = distanceKm(latitude, longitude, point.latitude, point.longitude);
    // On a station the estimate is the station's own value.
    if (d < 0.01) return { value: point.value, nearestKm: d };
    const w = 1 / d ** IDW_POWER;
    weighted += w * point.value;
    total += w;
    nearestKm = Math.min(nearestKm, d);
  }
  return total > 0 ? { value: weighted / total, nearestKm } : null;
}

/** The stations' box, widened by the fade distance so the fade is not cut off. */
export function heatBounds(points: HeatPoint[]): HeatBounds {
  const lats = points.map((point) => point.latitude);
  const lons = points.map((point) => point.longitude);
  const mid = (Math.min(...lats) + Math.max(...lats)) / 2;
  const dLat = FADE_TO_KM / 111.32;
  const dLon = FADE_TO_KM / (111.32 * Math.cos((mid * Math.PI) / 180));
  return {
    south: Math.min(...lats) - dLat,
    north: Math.max(...lats) + dLat,
    west: Math.min(...lons) - dLon,
    east: Math.max(...lons) + dLon,
  };
}

export function fadeWeight(nearestKm: number): number {
  if (nearestKm <= FADE_FROM_KM) return 1;
  if (nearestKm >= FADE_TO_KM) return 0;
  return (FADE_TO_KM - nearestKm) / (FADE_TO_KM - FADE_FROM_KM);
}

/** Estimates at the centre of each cell of a columns × rows grid over the stations. */
export function heatGrid(points: HeatPoint[], columns: number, rows: number): HeatGrid | null {
  const usable = points.filter((point) => Number.isFinite(point.value));
  if (usable.length < MIN_HEAT_POINTS) return null;
  const bounds = heatBounds(usable);
  const values: (number | null)[] = [];
  const weights: number[] = [];
  for (let row = 0; row < rows; row++) {
    const latitude = bounds.north - ((row + 0.5) / rows) * (bounds.north - bounds.south);
    for (let column = 0; column < columns; column++) {
      const longitude = bounds.west + ((column + 0.5) / columns) * (bounds.east - bounds.west);
      const estimate = idw(usable, latitude, longitude);
      const weight = estimate ? fadeWeight(estimate.nearestKm) : 0;
      values.push(weight > 0 && estimate ? estimate.value : null);
      weights.push(weight);
    }
  }
  return { bounds, columns, rows, values, weights };
}
