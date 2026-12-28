import { readFileSync, writeFileSync } from "node:fs";
import { Ajv2020 } from "ajv/dist/2020.js";
import { describe, expect, it } from "vitest";
import { ENDPOINTS, SPEC } from "./openapi";
import { forecasts, measured, parseCsv } from "./query";
import { DATA_BASE } from "./source";

const ajv = new Ajv2020({ strict: false, allErrors: true });
ajv.addSchema(SPEC, "spec");

function errors(schema: string, body: unknown): string[] {
  const validate = ajv.getSchema(`spec#/components/schemas/${schema}`)!;
  return validate(body) ? [] : (validate.errors ?? []).slice(0, 5).map((e) => `${e.instancePath} ${e.message}`);
}

// The Python tests read this copy to check the pipeline's outputs against the same schemas.
const SAVED = new URL("../../openapi.json", import.meta.url);
const SAVED_TEXT = JSON.stringify(SPEC, null, 2) + "\n";

// A download that fails once says nothing about the contract, so it is tried again: on
// 28 December 2026 a single failed request reported a contract break that was not there.
const RETRY_WAITS_MS = [2_000, 5_000, 15_000];

async function download(url: string, waits = RETRY_WAITS_MS, get: typeof fetch = fetch): Promise<unknown> {
  for (let attempt = 0; ; attempt++) {
    let problem: string;
    try {
      const response = await get(url, { signal: AbortSignal.timeout(10_000) });
      if (response.ok) return await response.json();
      problem = `HTTP ${response.status}`;
    } catch (error) {
      problem = String(error);
    }
    if (attempt === waits.length) throw new Error(`Could not download ${url} in ${attempt + 1} tries: ${problem}`);
    console.warn(`${url}: ${problem}, trying again`);
    await new Promise((resolve) => setTimeout(resolve, waits[attempt]));
  }
}

describe("download", () => {
  const answers = (...statuses: number[]) => {
    const get = async () => new Response("{}", { status: statuses.shift()! });
    return get as unknown as typeof fetch;
  };

  it("tries again after a failed request", async () => {
    expect(await download("https://example.test/a.json", [0, 0], answers(503, 429, 200))).toEqual({});
  });

  it("gives up with the status when every try fails", async () => {
    await expect(download("https://example.test/a.json", [0], answers(503, 404))).rejects.toThrow("in 2 tries: HTTP 404");
  });
});

describe("OpenAPI description", () => {
  it("matches the saved copy in api/openapi.json (npm run spec rewrites it)", () => {
    if (process.env.UPDATE_SPEC === "1") writeFileSync(SAVED, SAVED_TEXT);
    expect(readFileSync(SAVED, "utf8")).toBe(SAVED_TEXT);
  });

  it("describes every endpoint the help lists, and no others", () => {
    const listed = Object.keys(ENDPOINTS).map((path) => path.split("?")[0]).concat("/api/help").sort();
    expect(Object.keys(SPEC.paths).sort()).toEqual(listed);
  });

  it("accepts what the range endpoints return", () => {
    const silver = parseCsv("date,pm25\n2026-11-10,13.9\n2026-11-11,\n");
    const range = { from: "2026-11-10", to: "2026-11-11" };
    expect(errors("Measured", { target: "pm25", ...range, values: measured(silver, "pm25", range) })).toEqual([]);
    const history = parseCsv(
      "as_of,kind,period,label,target,value,low,high,method\n2026-11-10,daily,2026-11-11,tomorrow,pm25,21.2,,28.5,random_forest\n",
    );
    const body = { target: "pm25", label: null, ...range, forecasts: forecasts(history, "pm25", null, range) };
    expect(errors("Forecasts", body)).toEqual([]);
  });

  it("refuses a forecast row that breaks the contract", () => {
    const day = { date: "2026-11-28", label: "today", horizon_days: 1, temp_c: 30.2, temp_c_bias: 0.16 };
    const forecast = { as_of: "2026-11-28", latest_data_date: "2026-11-27", daily: [day], monthly: [], station_forecasts: [] };
    expect(errors("Forecast", forecast)).toEqual([]);
    expect(errors("Forecast", { ...forecast, daily: [{ ...day, label: "next week" }] })).not.toEqual([]);
    expect(errors("Forecast", { ...forecast, daily: [{ ...day, temp_c: "30" }] })).not.toEqual([]);
  });
});

// The published data, checked against the description. Needs the network: `npm run check:live`.
const FILES = [
  ["Forecast", "data/gold/forecast.json"],
  ["Hourly", "data/gold/hourly_forecast.json"],
  ["Accuracy", "data/gold/live_accuracy_summary.json"],
  ["Stations", "data/gold/stations.json"],
] as const;

describe.runIf(process.env.CHECK_LIVE === "1")("published data", () => {
  it.each(FILES)("%s matches %s", async (schema, path) => {
    expect(errors(schema, await download(`${DATA_BASE}/${path}`))).toEqual([]);
  }, 90_000);
});
