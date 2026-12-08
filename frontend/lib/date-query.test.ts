import { describe, expect, it } from "vitest";

import {
  getDatePreset,
  parseUsageQuery,
  serializeUsageQuery,
  validateDateRange,
} from "./date-query";

describe("usage query state", () => {
  it("parses and serializes service and date filters", () => {
    const parsed = parseUsageQuery("?service=search&start_date=2026-10-21&end_date=2026-10-30");
    expect(parsed).toEqual({
      filters: { service: "search", start_date: "2026-10-21", end_date: "2026-10-30" },
      issue: null,
    });
    expect(serializeUsageQuery(parsed.filters)).toBe(
      "service=search&start_date=2026-10-21&end_date=2026-10-30",
    );
  });

  it("handles missing filters and ignores invalid or reversed URL dates", () => {
    expect(parseUsageQuery("").filters).toEqual({ service: null, start_date: null, end_date: null });
    for (const search of ["start_date=nope", "start_date=2026-10-02&end_date=2026-10-01"]) {
      const parsed = parseUsageQuery(search);
      expect(parsed.issue).not.toBeNull();
      expect(parsed.filters.start_date).toBeNull();
      expect(parsed.filters.end_date).toBeNull();
    }
  });

  it("ignores URL dates outside the available bounds", () => {
    const parsed = parseUsageQuery("start_date=2026-09-30&end_date=2026-10-03", {
      start: "2026-10-01",
      end: "2026-10-30",
    });
    expect(parsed.issue?.code).toBe("out_of_bounds");
    expect(parsed.filters.start_date).toBeNull();
    expect(parsed.filters.end_date).toBeNull();
  });
});

describe("date range validation", () => {
  const bounds = { start: "2026-10-01", end: "2026-10-30" };

  it("rejects reversed and out-of-bounds dates, and permits equal dates", () => {
    expect(validateDateRange("2026-10-20", "2026-10-19")?.code).toBe("reversed");
    expect(validateDateRange("2026-09-30", "2026-10-02", bounds)?.code).toBe("out_of_bounds");
    expect(validateDateRange("2026-10-30", "2026-10-31", bounds)?.code).toBe("out_of_bounds");
    expect(validateDateRange("2026-10-21", "2026-10-21", bounds)).toBeNull();
    expect(validateDateRange("2026-02-30", null)?.code).toBe("invalid_date");
  });
});

describe("date presets", () => {
  it("computes inclusive 7- and 14-day ranges across a month boundary", () => {
    const bounds = { start: "2026-10-01", end: "2026-11-03" };
    expect(getDatePreset("last7", bounds)).toEqual({
      start_date: "2026-10-28",
      end_date: "2026-11-03",
    });
    expect(getDatePreset("last14", bounds)).toEqual({
      start_date: "2026-10-21",
      end_date: "2026-11-03",
    });
  });

  it("clamps short histories and returns the complete range", () => {
    const bounds = { start: "2026-10-01", end: "2026-10-04" };
    expect(getDatePreset("last7", bounds)).toEqual({
      start_date: "2026-10-01",
      end_date: "2026-10-04",
    });
    expect(getDatePreset("full", bounds)).toEqual({
      start_date: "2026-10-01",
      end_date: "2026-10-04",
    });
  });
});
