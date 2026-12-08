import { readFileSync } from "node:fs";
import { expect, test, type Page } from "@playwright/test";

// Smoke tests of the built pages against a fixed copy of the data branch.
// Expected values come from the fixture itself, so refreshing the fixture
// (see e2e/fixtures/README.md) does not mean editing the tests.

const FIXTURES = new URL("./fixtures/", import.meta.url);
type Day = Record<string, unknown> & { date: string; label: string };
const forecast = JSON.parse(readFileSync(new URL("data/gold/forecast.json", FIXTURES), "utf8")) as { daily: Day[] };
const stations = JSON.parse(readFileSync(new URL("data/gold/stations.json", FIXTURES), "utf8")) as {
  stations: { location_id: number; name: string }[];
};
const PM = ["pm25", "pm10"] as const;

const num = (value: unknown): number | null => (typeof value === "number" && Number.isFinite(value) ? value : null);
/** Corrections the page shows: the same rule as biasNote in lib/format.ts. */
const shownBias = (value: unknown): boolean => Math.abs(num(value) ?? 0) >= 0.05;

/**
 * Serve data-branch files from the fixture and answer every other outside
 * request (map tiles) with nothing, so a test never touches the network.
 * Returns the browser errors seen on the page.
 */
async function openPage(page: Page, path: string): Promise<string[]> {
  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(error.message));
  page.on("console", (message) => {
    if (message.type() === "error" && message.location().url.startsWith("http://localhost")) errors.push(message.text());
  });
  await page.route(/^https?:\/\/(?!localhost)/, async (route) => {
    const file = /\/(data\/(?:gold|silver)\/[\w.-]+)$/.exec(new URL(route.request().url()).pathname)?.[1];
    if (!file) return route.fulfill({ status: 204, body: "" });
    try {
      return route.fulfill({ status: 200, body: readFileSync(new URL(file, FIXTURES)) });
    } catch {
      return route.fulfill({ status: 404, body: "" });
    }
  });
  await page.goto(path);
  return errors;
}

async function expectNoBrokenValues(page: Page): Promise<void> {
  const text = await page.locator("main").innerText();
  expect(text).not.toMatch(/\bNaN\b|\bundefined\b|\bnull\b/);
}

test("forecast page shows every day with its values and bias notes", async ({ page }) => {
  const errors = await openPage(page, "./");
  await expect(page.getByRole("heading", { name: "Bangkok PM2.5 forecast" })).toBeVisible();
  const rows = page.locator("table.week tbody tr");
  await expect(rows).toHaveCount(forecast.daily.length);

  for (const [index, day] of forecast.daily.entries()) {
    const row = rows.nth(index);
    await expect(row).toContainText(day.date);
    for (const target of PM) {
      const value = num(day[target]);
      if (value !== null) await expect(row).toContainText(value.toFixed(1));
    }
    const notes = PM.filter((target) => shownBias(day[`${target}_bias`])).length;
    await expect(row.getByText(/µg\/m³ for recent errors/)).toHaveCount(notes);
  }

  const today = forecast.daily[0]!;
  const card = page.locator(".card", { hasText: `${today.date} · PM2.5` });
  await expect(card.locator(".value")).toContainText(num(today.pm25)!.toFixed(1));
  if (shownBias(today.pm25_bias)) await expect(card).toContainText("for recent errors");

  await expectNoBrokenValues(page);
  expect(errors).toEqual([]);
});

test("why-this-forecast parts add up to the model value, then the correction", async ({ page }) => {
  const day = forecast.daily.find((item) => item.pm25_drivers && shownBias(item.pm25_bias));
  test.skip(!day, "the fixture has no corrected PM2.5 day with drivers");
  const drivers = day!.pm25_drivers as { typical: number; parts: Record<string, number> };
  const model = drivers.typical + Object.values(drivers.parts).reduce((sum, part) => sum + part, 0);

  await openPage(page, "./");
  const group = page.getByRole("group", { name: "Why this forecast?" });
  const tab = { today: "Today", tomorrow: "Tomorrow" }[day!.label] ?? `In ${day!.label.replace("day", "")} days`;
  await group.getByRole("button", { name: tab, exact: true }).click();
  const panel = page.locator(".drivers.card");
  await expect(panel).toContainText(`Typical day at this time of year: ${drivers.typical.toFixed(1)}`);
  await expect(panel).toContainText(model.toFixed(1));
  await expect(panel).toContainText(`for recent errors → ${num(day!.pm25)!.toFixed(1)} µg/m³`);
});

test("switching to Thai translates the page and the bias notes", async ({ page }) => {
  const errors = await openPage(page, "./");
  await page.getByRole("button", { name: "ไทย" }).click();
  await expect(page.getByRole("heading", { name: "พยากรณ์ PM2.5 กรุงเทพฯ" })).toBeVisible();
  if (forecast.daily.some((day) => PM.some((target) => shownBias(day[`${target}_bias`])))) {
    await expect(page.getByText(/ตามความคลาดเคลื่อนช่วงหลัง/).first()).toBeVisible();
  }
  await expect(page.locator("main")).not.toContainText("for recent errors");
  await expectNoBrokenValues(page);
  expect(errors).toEqual([]);
});

test("live accuracy page loads its tables", async ({ page }) => {
  const errors = await openPage(page, "accuracy/");
  await expect(page.getByRole("heading", { name: "Live accuracy", level: 1 })).toBeVisible();
  await expect(page.locator("main table tbody tr").first()).toBeVisible();
  await expectNoBrokenValues(page);
  expect(errors).toEqual([]);
});

test("station page shows the station named in the address", async ({ page }) => {
  const station = stations.stations[0]!;
  const errors = await openPage(page, `station/?id=${station.location_id}`);
  await expect(page.getByRole("heading", { name: station.name, level: 1 })).toBeVisible();
  await expectNoBrokenValues(page);
  expect(errors).toEqual([]);
});

test("station map colours the area between stations and can turn it off", async ({ page }) => {
  const errors = await openPage(page, "./");
  const map = page.getByRole("region", { name: "Stations, yesterday's PM2.5" });
  await expect(map.locator(".station-marker")).toHaveCount(stations.stations.length);
  const layer = map.locator("img.heat-layer");
  await expect(layer).toHaveCount(1);
  await expect(layer).toHaveAttribute("src", /^data:image\/png;base64,/);

  // A forecast day redraws the layer from that day's station forecasts.
  const first = await layer.getAttribute("src");
  await page.getByRole("button", { name: "Forecast tomorrow" }).click();
  await expect(map.locator("img.heat-layer")).toHaveCount(1);
  await expect(map.locator("img.heat-layer")).not.toHaveAttribute("src", first!);

  const toggle = page.getByRole("checkbox", { name: "Colour the area between stations" });
  await toggle.uncheck();
  await expect(map.locator("img.heat-layer")).toHaveCount(0);
  await expect(page.getByText(/hiding one station at a time/)).toHaveCount(0);
  await toggle.check();
  await expect(map.locator("img.heat-layer")).toHaveCount(1);
  await expect(page.getByText(/hiding one station at a time/)).toBeVisible();
  expect(errors).toEqual([]);
});
