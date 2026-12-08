const numberFormatter = new Intl.NumberFormat("en-US", { maximumFractionDigits: 0 });
const percentFormatter = new Intl.NumberFormat("en-US", {
  minimumFractionDigits: 2,
  maximumFractionDigits: 2,
});
const currencyFormatter = new Intl.NumberFormat("en-US", {
  style: "currency",
  currency: "USD",
  minimumFractionDigits: 2,
  maximumFractionDigits: 2,
});

export function formatNumber(value: number | null | undefined): string {
  return value == null ? "—" : numberFormatter.format(value);
}

export function formatPercent(value: number | null | undefined): string {
  return value == null ? "—" : `${percentFormatter.format(value)}%`;
}

export function formatCurrency(value: number | null | undefined): string {
  return value == null ? "—" : currencyFormatter.format(value);
}

export function formatLatency(value: number | null | undefined): string {
  return value == null ? "—" : `${numberFormatter.format(value)} ms`;
}

function formatDate(value: string): { month: string; day: string; year: string } {
  const [year = "", month = "", day = ""] = value.split("-");
  const monthNames = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
  return {
    month: monthNames[Number(month) - 1] ?? "",
    day: String(Number(day)),
    year,
  };
}

export function formatDateRange(start: string | null, end: string | null): string {
  if (start == null && end == null) return "Date range unavailable";
  if (start == null && end !== null) {
    const last = formatDate(end);
    return `Through ${last.month} ${last.day}, ${last.year}`;
  }
  if (start !== null && end === null) {
    const first = formatDate(start);
    return `From ${first.month} ${first.day}, ${first.year}`;
  }

  if (start === null || end === null) return "Date range unavailable";
  const first = formatDate(start);
  const last = formatDate(end);
  if (first.year === last.year && first.month === last.month) {
    return `${first.month} ${first.day}–${last.day}, ${last.year}`;
  }
  return `${first.month} ${first.day}, ${first.year} – ${last.month} ${last.day}, ${last.year}`;
}
