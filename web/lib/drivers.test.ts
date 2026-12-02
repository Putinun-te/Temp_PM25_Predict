import { describe, expect, it } from "vitest";
import { modelValue, signed, visibleParts } from "./drivers";

const drivers = { typical: 26.7, typical_days: 60, parts: { recent: 1.3, modelled: 0.0, wind: -2.2, rain: 2.1, fires: -0.04 } };

describe("drivers", () => {
  it("shows the parts that round to something, largest push first", () => {
    expect(visibleParts(drivers)).toEqual([
      { group: "wind", value: -2.2 },
      { group: "rain", value: 2.1 },
      { group: "recent", value: 1.3 },
    ]);
  });

  it("adds the parts to the typical value", () => {
    expect(modelValue(drivers)).toBe(27.9);
  });

  it("signs a part with a real minus sign", () => {
    expect(signed(2.1)).toBe("+2.1");
    expect(signed(-2.2)).toBe("−2.2");
    expect(signed(0)).toBe("0.0");
  });
});
