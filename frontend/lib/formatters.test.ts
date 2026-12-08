import { describe, expect, it } from "vitest";

import { formatCurrency, formatNumber, formatPercent } from "./formatters";

describe("formatters", () => {
  it("formats grouped numbers, percentages, and currency", () => {
    expect(formatNumber(1234567)).toBe("1,234,567");
    expect(formatPercent(2.5)).toBe("2.50%");
    expect(formatCurrency(1234.5)).toBe("$1,234.50");
  });

  it("renders null values as an em dash", () => {
    expect(formatNumber(null)).toBe("—");
    expect(formatPercent(null)).toBe("—");
    expect(formatCurrency(null)).toBe("—");
  });
});
