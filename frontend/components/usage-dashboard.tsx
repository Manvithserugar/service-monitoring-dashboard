"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { ArrowDown, ArrowUp, ArrowUpDown, Info } from "lucide-react";

import { getUsage } from "@/lib/api";
import type { ServiceBreakdownRow, UsageResponse } from "@/lib/api-types";
import { parseUsageQuery, serializeUsageQuery, validateDateRange, type UsageQuery } from "@/lib/date-query";
import { formatCurrency, formatDateRange, formatLatency, formatNumber, formatPercent } from "@/lib/formatters";
import { DataQualityPanel } from "@/components/data-quality-panel";
import { InsightsPanel } from "@/components/insights-panel";
import { DateRangeFilter } from "@/components/date-range-filter";
import { TrendCharts } from "@/components/trend-charts";
import { Badge } from "@/components/ui/badge";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import {
  Tooltip,
  TooltipContent,
  TooltipProvider,
  TooltipTrigger,
} from "@/components/ui/tooltip";

const ALL_SERVICES_VALUE = "__all_services__";

type SortKey =
  | "service"
  | "total_requests"
  | "error_rate_percent"
  | "avg_daily_p95_ms"
  | "total_cost_usd"
  | "status";

type SortDirection = "ascending" | "descending";

const columns: { key: SortKey; label: string; align?: "right" }[] = [
  { key: "service", label: "Service" },
  { key: "total_requests", label: "Total requests", align: "right" },
  { key: "error_rate_percent", label: "Error rate", align: "right" },
  { key: "avg_daily_p95_ms", label: "Avg daily p95", align: "right" },
  { key: "total_cost_usd", label: "Total cost", align: "right" },
  { key: "status", label: "Status" },
];

function sortValue(row: ServiceBreakdownRow, key: SortKey): number | string | null {
  switch (key) {
    case "service":
      return row.service;
    case "total_requests":
      return row.total_requests;
    case "error_rate_percent":
      return row.error_rate_percent;
    case "avg_daily_p95_ms":
      return row.avg_daily_p95_ms;
    case "total_cost_usd":
      return row.total_cost_usd;
    case "status":
      return row.status;
  }
}

function ErrorPanel({ message, onRetry }: { message: string; onRetry: () => void }) {
  return (
    <section className="rounded-2xl border border-slate-200 bg-white px-6 py-8 shadow-sm">
      <div className="mx-auto max-w-xl text-center">
        <p className="text-sm font-semibold text-slate-900">Unable to load usage data</p>
        <p className="mt-2 text-sm leading-6 text-slate-600">{message}</p>
        <button
          type="button"
          onClick={onRetry}
          className="mt-5 inline-flex h-10 items-center justify-center rounded-lg bg-slate-900 px-4 text-sm font-medium text-white transition hover:bg-slate-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-slate-400 focus-visible:ring-offset-2"
        >
          Retry
        </button>
      </div>
    </section>
  );
}

function DashboardSkeleton() {
  return (
    <div className="space-y-8" aria-label="Loading dashboard" aria-busy="true">
      <section className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-3">
        {Array.from({ length: 3 }, (_, index) => (
          <div key={index} className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
            <Skeleton className="h-3 w-28" />
            <Skeleton className="mt-5 h-8 w-40" />
            <Skeleton className="mt-3 h-3 w-32" />
          </div>
        ))}
      </section>
      <section className="overflow-hidden rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
        <Skeleton className="h-5 w-48" />
        <div className="mt-6 space-y-5">
          {Array.from({ length: 5 }, (_, index) => (
            <Skeleton key={index} className="h-7 w-full" />
          ))}
        </div>
      </section>
    </div>
  );
}

function KpiCard({ label, value }: { label: string; value: string }) {
  return (
    <article className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm sm:p-6">
      <h2 className="text-sm font-medium text-slate-500">{label}</h2>
      <p className="mt-3 text-2xl font-semibold tracking-tight text-slate-900 sm:text-3xl">
        {value}
      </p>
    </article>
  );
}

function ServiceTable({
  rows,
  selectedService,
}: {
  rows: ServiceBreakdownRow[];
  selectedService: string | null;
}) {
  const [sortKey, setSortKey] = useState<SortKey>("service");
  const [sortDirection, setSortDirection] = useState<SortDirection>("ascending");

  const sortedRows = useMemo(() => {
    return [...rows].sort((left, right) => {
      const leftValue = sortValue(left, sortKey);
      const rightValue = sortValue(right, sortKey);
      if (leftValue === null) return rightValue === null ? 0 : 1;
      if (rightValue === null) return -1;

      let comparison: number;
      if (typeof leftValue === "number" && typeof rightValue === "number") {
        comparison = leftValue - rightValue;
      } else {
        comparison = String(leftValue).localeCompare(String(rightValue));
      }
      return sortDirection === "ascending" ? comparison : -comparison;
    });
  }, [rows, sortDirection, sortKey]);

  const toggleSort = useCallback((key: SortKey) => {
    setSortKey((currentKey) => {
      if (currentKey === key) {
        setSortDirection((currentDirection) =>
          currentDirection === "ascending" ? "descending" : "ascending",
        );
      } else {
        setSortDirection("ascending");
      }
      return key;
    });
  }, []);

  return (
    <section className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm">
      <div className="flex flex-col gap-1 px-5 py-5 sm:px-6">
        <h2 className="text-base font-semibold text-slate-900">Service breakdown</h2>
        <p className="text-sm text-slate-500">Usage, performance, cost, and current status by service.</p>
      </div>
      <div className="overflow-x-auto">
        <Table className="min-w-[850px]">
          <TableHeader>
            <TableRow className="bg-slate-50/80 hover:bg-slate-50/80">
              {columns.map((column) => (
                <TableHead
                  key={column.key}
                  aria-sort={sortKey === column.key ? sortDirection : "none"}
                  className={column.align === "right" ? "text-right" : undefined}
                >
                  <div className={column.align === "right" ? "flex justify-end" : "flex"}>
                    <button
                      type="button"
                      onClick={() => toggleSort(column.key)}
                      className="inline-flex items-center gap-1.5 rounded-sm outline-none hover:text-slate-900 focus-visible:ring-2 focus-visible:ring-slate-300"
                    >
                      {column.label}
                      {sortKey === column.key ? (
                        sortDirection === "ascending" ? (
                          <ArrowUp className="size-3.5" aria-hidden="true" />
                        ) : (
                          <ArrowDown className="size-3.5" aria-hidden="true" />
                        )
                      ) : (
                        <ArrowUpDown className="size-3.5 opacity-40" aria-hidden="true" />
                      )}
                    </button>
                    {column.key === "avg_daily_p95_ms" ? (
                      <TooltipProvider>
                        <Tooltip>
                          <TooltipTrigger asChild>
                            <button
                              type="button"
                              aria-label="About average daily p95"
                              className="ml-1 inline-flex items-center rounded-full text-slate-400 outline-none hover:text-slate-700 focus-visible:ring-2 focus-visible:ring-slate-300"
                            >
                              <Info className="size-3.5" aria-hidden="true" />
                            </button>
                          </TooltipTrigger>
                          <TooltipContent>
                            Average of daily p95 values. Not an aggregate p95.
                          </TooltipContent>
                        </Tooltip>
                      </TooltipProvider>
                    ) : null}
                  </div>
                </TableHead>
              ))}
            </TableRow>
          </TableHeader>
          <TableBody>
            {sortedRows.map((row) => {
              const selected = selectedService !== null && row.service === selectedService;
              return (
                <TableRow
                  key={row.service}
                  className={selected ? "bg-slate-50 ring-1 ring-inset ring-slate-300" : undefined}
                >
                  <TableCell className="font-medium text-slate-900">{row.service}</TableCell>
                  <TableCell className="text-right tabular-nums text-slate-700">
                    {formatNumber(row.total_requests)}
                  </TableCell>
                  <TableCell className="text-right tabular-nums text-slate-700">
                    {formatPercent(row.error_rate_percent)}
                  </TableCell>
                  <TableCell className="text-right tabular-nums text-slate-700">
                    {formatLatency(row.avg_daily_p95_ms)}
                  </TableCell>
                  <TableCell className="text-right tabular-nums text-slate-700">
                    {formatCurrency(row.total_cost_usd)}
                  </TableCell>
                  <TableCell>
                    <Badge variant={row.status}>{row.status}</Badge>
                  </TableCell>
                </TableRow>
              );
            })}
          </TableBody>
        </Table>
      </div>
    </section>
  );
}

export function UsageDashboard() {
  const router = useRouter();
  const pathname = usePathname();
  const searchParams = useSearchParams();
  const query = parseUsageQuery(searchParams.toString());
  const { service, start_date: startDate, end_date: endDate } = query.filters;

  const [result, setResult] = useState<{
    key: string;
    data: UsageResponse | null;
    errorMessage: string | null;
  } | null>(null);
  const [retryToken, setRetryToken] = useState(0);
  const [rangeNotice, setRangeNotice] = useState<{ key: string; message: string } | null>(null);
  const filtersKey = JSON.stringify(query.filters);
  const requestKey = JSON.stringify([filtersKey, retryToken]);

  useEffect(() => {
    const controller = new AbortController();
    void getUsage({ service, start_date: startDate, end_date: endDate }, controller.signal)
      .then((data) => {
        const issue = validateDateRange(startDate, endDate, {
          start: data.meta.data_start_date,
          end: data.meta.data_end_date,
        });
        if (issue?.code === "out_of_bounds") {
          const filters: UsageQuery = { service, start_date: null, end_date: null };
          const nextKey = JSON.stringify(filters);
          setRangeNotice({ key: nextKey, message: issue.message });
          const queryString = serializeUsageQuery(filters);
          router.replace(queryString ? `${pathname}?${queryString}` : pathname, { scroll: false });
          return;
        }
        setResult({ key: requestKey, data, errorMessage: null });
      })
      .catch((error: unknown) => {
        if (controller.signal.aborted) return;
        setResult({
          key: requestKey,
          data: null,
          errorMessage:
            error instanceof Error
              ? error.message
              : "An unexpected error occurred while loading data.",
        });
      });

    return () => controller.abort();
  }, [endDate, pathname, requestKey, router, service, startDate]);

  const resultIsCurrent = result?.key === requestKey;
  const data = resultIsCurrent ? result.data : null;
  const errorMessage = resultIsCurrent ? result.errorMessage : null;
  const loading = !resultIsCurrent;

  const changeFilters = (filters: UsageQuery) => {
    const queryString = serializeUsageQuery(filters);
    router.push(queryString ? `${pathname}?${queryString}` : pathname, { scroll: false });
  };

  const changeService = (value: string) => {
    changeFilters({ ...query.filters, service: value === ALL_SERVICES_VALUE ? null : value });
  };

  const changeDateRange = (range: { start_date: string | null; end_date: string | null }) => {
    changeFilters({ ...query.filters, ...range });
  };

  const serviceOptions = data?.meta.all_services ?? [];
  const isEmpty =
    data !== null &&
    data.service_breakdown.length === 0 &&
    data.time_series.length === 0;

  return (
    <main className="mx-auto flex min-h-screen w-full max-w-7xl flex-col gap-7 px-4 py-8 sm:px-6 sm:py-10 lg:px-8">
      <header className="flex flex-col gap-5 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <p className="text-xs font-semibold uppercase tracking-[0.16em] text-slate-500">
            Operations overview
          </p>
          <h1 className="mt-2 text-2xl font-semibold tracking-tight text-slate-950 sm:text-3xl">
            Service usage dashboard
          </h1>
          <p className="mt-2 text-sm text-slate-600">
            Service usage and performance
            {data ? ` · ${formatDateRange(data.meta.data_start_date, data.meta.data_end_date)}` : ""}
          </p>
        </div>
        <div className="flex flex-wrap items-start gap-4 sm:justify-end">
          <div className="flex flex-col gap-2">
            <label htmlFor="service-filter" className="text-xs font-medium text-slate-600">
              Service
            </label>
          {serviceOptions.length > 0 ? (
            <Select
              value={service ?? ALL_SERVICES_VALUE}
              onValueChange={changeService}
              disabled={loading && data === null}
            >
              <SelectTrigger id="service-filter" aria-label="Filter by service">
                <SelectValue placeholder="All services" />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value={ALL_SERVICES_VALUE}>All services</SelectItem>
                {serviceOptions.map((serviceName) => (
                  <SelectItem key={serviceName} value={serviceName}>
                    {serviceName}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          ) : (
            <Skeleton className="h-10 w-full sm:w-60" />
          )}
          </div>
          {data ? (
            <DateRangeFilter
              key={`${startDate ?? ""}:${endDate ?? ""}`}
              value={{ start_date: startDate, end_date: endDate }}
              bounds={{ start: data.meta.data_start_date, end: data.meta.data_end_date }}
              onChange={changeDateRange}
            />
          ) : null}
        </div>
      </header>

      {query.issue || (rangeNotice?.key === filtersKey ? rangeNotice : null) ? (
        <p className="-mt-4 text-xs text-amber-800" role="status">
          {query.issue?.message ?? rangeNotice?.message}
        </p>
      ) : null}

      {errorMessage ? (
        <ErrorPanel message={errorMessage} onRetry={() => setRetryToken((value) => value + 1)} />
      ) : loading || data === null ? (
        <DashboardSkeleton />
      ) : (
        <>
          <section className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-3">
            <KpiCard label="Total requests" value={formatNumber(data.kpis.total_requests)} />
            <KpiCard label="Overall error rate" value={formatPercent(data.kpis.error_rate_percent)} />
            <KpiCard label="Total cost (USD)" value={formatCurrency(data.kpis.total_cost_usd)} />
          </section>

          <InsightsPanel
            insights={data.insights}
            onSelectService={changeService}
            dateRangeActive={data.filters.start_date !== null || data.filters.end_date !== null}
          />
          <TrendCharts
            points={data.time_series}
            insights={data.insights}
            service={data.filters.service}
          />

          {isEmpty ? (
            <section className="rounded-2xl border border-slate-200 bg-white px-6 py-8 text-center shadow-sm">
              <h2 className="text-base font-semibold text-slate-900">Service breakdown</h2>
              <p className="text-base font-medium text-slate-800">No data for this selection</p>
            </section>
          ) : (
            <ServiceTable rows={data.service_breakdown} selectedService={service} />
          )}

          <DataQualityPanel report={data.data_quality} />
        </>
      )}
    </main>
  );
}
