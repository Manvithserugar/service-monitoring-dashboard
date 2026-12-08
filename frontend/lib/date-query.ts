export type DateRange = {
  start_date: string | null;
  end_date: string | null;
};

export type UsageQuery = DateRange & { service: string | null };
export type DateBounds = { start: string | null; end: string | null };
export type DatePreset = "last7" | "last14" | "full";

export type DateRangeIssue = {
  code: "invalid_date" | "out_of_bounds" | "reversed";
  message: string;
};

const MONTH_LENGTHS = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31];

function dateParts(value: string): [number, number, number] | null {
  const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(value);
  if (!match) return null;
  const year = Number(match[1]);
  const month = Number(match[2]);
  const day = Number(match[3]);
  if (month < 1 || month > 12) return null;
  const leap = year % 4 === 0 && (year % 100 !== 0 || year % 400 === 0);
  const maxDay = month === 2 && leap ? 29 : MONTH_LENGTHS[month - 1];
  if (day < 1 || day > maxDay) return null;
  return [year, month, day];
}

export function isIsoDate(value: string): boolean {
  return dateParts(value) !== null;
}

export function validateDateRange(
  start: string | null,
  end: string | null,
  bounds?: DateBounds,
): DateRangeIssue | null {
  if ((start !== null && !isIsoDate(start)) || (end !== null && !isIsoDate(end))) {
    return { code: "invalid_date", message: "Enter dates in YYYY-MM-DD format." };
  }
  if (
    (bounds?.start && start !== null && start < bounds.start) ||
    (bounds?.end && start !== null && start > bounds.end) ||
    (bounds?.start && end !== null && end < bounds.start) ||
    (bounds?.end && end !== null && end > bounds.end)
  ) {
    return { code: "out_of_bounds", message: "The URL date range is outside the available data; it was ignored." };
  }
  if (start !== null && end !== null && start > end) {
    return { code: "reversed", message: "Start date must be on or before end date." };
  }
  return null;
}

export function parseUsageQuery(search: string, bounds?: DateBounds): {
  filters: UsageQuery;
  issue: DateRangeIssue | null;
} {
  const params = new URLSearchParams(search.startsWith("?") ? search.slice(1) : search);
  const candidate = {
    service: params.get("service")?.trim() || null,
    start_date: params.get("start_date") || null,
    end_date: params.get("end_date") || null,
  };
  const issue = validateDateRange(candidate.start_date, candidate.end_date, bounds);
  return {
    filters: issue ? { service: candidate.service, start_date: null, end_date: null } : candidate,
    issue,
  };
}

export function serializeUsageQuery(filters: UsageQuery): string {
  const params = new URLSearchParams();
  if (filters.service) params.set("service", filters.service);
  if (filters.start_date) params.set("start_date", filters.start_date);
  if (filters.end_date) params.set("end_date", filters.end_date);
  return params.toString();
}

function shiftDate(value: string, deltaDays: number): string {
  const parts = dateParts(value);
  if (!parts) return value;
  let [year, month, day] = parts;
  let remaining = deltaDays;
  while (remaining > 0) {
    const leap = year % 4 === 0 && (year % 100 !== 0 || year % 400 === 0);
    const maxDay = month === 2 && leap ? 29 : MONTH_LENGTHS[month - 1];
    if (day < maxDay) day += 1;
    else if (month < 12) { month += 1; day = 1; }
    else { year += 1; month = 1; day = 1; }
    remaining -= 1;
  }
  while (remaining < 0) {
    if (day > 1) day -= 1;
    else if (month > 1) {
      month -= 1;
      const leap = year % 4 === 0 && (year % 100 !== 0 || year % 400 === 0);
      day = month === 2 && leap ? 29 : MONTH_LENGTHS[month - 1];
    } else { year -= 1; month = 12; day = 31; }
    remaining += 1;
  }
  return `${String(year).padStart(4, "0")}-${String(month).padStart(2, "0")}-${String(day).padStart(2, "0")}`;
}

export function getDatePreset(preset: DatePreset, bounds: DateBounds): DateRange {
  if (preset === "full") return { start_date: bounds.start, end_date: bounds.end };
  if (!bounds.start || !bounds.end) return { start_date: null, end_date: null };
  const daysBack = preset === "last7" ? 6 : 13;
  const proposedStart = shiftDate(bounds.end, -daysBack);
  return {
    start_date: proposedStart < bounds.start ? bounds.start : proposedStart,
    end_date: bounds.end,
  };
}
