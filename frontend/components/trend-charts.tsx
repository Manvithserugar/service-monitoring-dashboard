"use client";

import {
  CartesianGrid,
  Line,
  LineChart,
  ReferenceArea,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import type { OperationalInsight, TimeSeriesPoint } from "@/lib/api-types";
import { formatNumber, formatPercent } from "@/lib/formatters";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";

type Metric = "requests" | "error_rate_percent" | "p95_ms";

type TrendChartProps = {
  title: string;
  subtitle?: string;
  points: TimeSeriesPoint[];
  metric: Metric;
  unit: string;
  insights: OperationalInsight[];
};

function compactDate(value: string): string {
  const [, month, day] = value.split("-");
  const months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
  return `${months[Number(month) - 1] ?? ""} ${Number(day)}`;
}

function formattedValue(value: number, metric: Metric): string {
  if (metric === "error_rate_percent") return formatPercent(value);
  if (metric === "p95_ms") return `${formatNumber(value)} ms`;
  return formatNumber(value);
}

function formattedTick(value: number, metric: Metric): string {
  if (metric === "error_rate_percent") return `${value.toFixed(1)}%`;
  if (metric === "p95_ms") return `${formatNumber(value)} ms`;
  const compact = new Intl.NumberFormat("en-US", {
    notation: "compact",
    maximumSignificantDigits: 3,
  }).format(value);
  return `${compact} req`;
}

function TrendChart({ title, subtitle, points, metric, unit, insights }: TrendChartProps) {
  const hasValues = points.some((point) => point[metric] !== null);
  const firstDate = points[0]?.date;
  const lastDate = points[points.length - 1]?.date;
  const visibleInsights = insights.flatMap((insight) => {
    if (!firstDate || !lastDate || !insight.window_start || !insight.window_end) return [];
    if (insight.window_end < firstDate || insight.window_start > lastDate) return [];
    return [{ insight, start: insight.window_start < firstDate ? firstDate : insight.window_start,
      end: insight.window_end > lastDate ? lastDate : insight.window_end }];
  });

  return (
    <Card>
      <CardHeader>
        <CardTitle>{title}</CardTitle>
        <CardDescription>{subtitle ?? unit}</CardDescription>
      </CardHeader>
      <CardContent>
        {points.length === 0 || !hasValues ? (
          <div className="flex h-52 items-center justify-center rounded-xl bg-slate-50 text-sm text-slate-500">
            {points.length === 0 ? "No dates available for this selection." : "No values available for this metric."}
          </div>
        ) : (
          <div className="h-56 w-full min-w-0 overflow-hidden" role="img" aria-label={`${title} chart, in ${unit}`}>
            <ResponsiveContainer width="100%" height="100%" minWidth={0}>
              <LineChart data={points} margin={{ top: 18, right: 8, bottom: 2, left: 0 }}>
                <CartesianGrid stroke="#e2e8f0" strokeDasharray="3 3" vertical={false} />
                <XAxis
                  dataKey="date"
                  tickFormatter={compactDate}
                  tick={{ fill: "#64748b", fontSize: 11 }}
                  tickLine={false}
                  axisLine={{ stroke: "#cbd5e1" }}
                  minTickGap={points.length <= 7 ? 0 : 14}
                  interval={points.length <= 7 ? 0 : "preserveStartEnd"}
                  padding={{ left: 4, right: 22 }}
                />
                <YAxis
                  tickFormatter={(value: number) => formattedTick(value, metric)}
                  tick={{ fill: "#64748b", fontSize: 11 }}
                  tickLine={false}
                  axisLine={false}
                  width={64}
                />
                <Tooltip
                  labelFormatter={(label) => compactDate(String(label))}
                  formatter={(value) =>
                    typeof value === "number" ? formattedValue(value, metric) : "—"
                  }
                  contentStyle={{
                    borderRadius: 10,
                    borderColor: "#cbd5e1",
                    fontSize: 12,
                  }}
                />
                {visibleInsights.map(({ insight, start, end }) => (
                  <ReferenceArea
                    key={insight.id}
                    x1={start}
                    x2={end}
                    fill="#cbd5e1"
                    fillOpacity={0.45}
                    strokeOpacity={0}
                    label={{
                      value: metric === "p95_ms" ? "Latency window" : "Error-rate window",
                      fill: "#475569",
                      fontSize: 10,
                      position: "insideTop",
                    }}
                  />
                ))}
                <Line
                  type="linear"
                  dataKey={metric}
                  name={title}
                  stroke="#475569"
                  strokeWidth={2}
                  dot={false}
                  activeDot={{ r: 4, fill: "#334155" }}
                  connectNulls={false}
                  isAnimationActive={false}
                />
              </LineChart>
            </ResponsiveContainer>
          </div>
        )}
      </CardContent>
    </Card>
  );
}

export function TrendCharts({
  points,
  insights,
  service,
}: {
  points: TimeSeriesPoint[];
  insights: OperationalInsight[];
  service: string | null;
}) {
  const serviceInsights = service === null ? [] : insights.filter((insight) => insight.service === service);
  const latencyInsights = serviceInsights.filter((insight) => insight.rule === "sustained_latency_increase");
  const errorInsights = serviceInsights.filter((insight) => insight.rule === "rising_error_rate");

  return (
    <section aria-labelledby="trends-heading" className="space-y-3">
      <div>
        <h2 id="trends-heading" className="text-lg font-semibold tracking-tight text-slate-950">
          Trends
        </h2>
        <p className="mt-1 text-sm text-slate-500">Separate views for volume, errors, and latency.</p>
      </div>
      <div className="space-y-4">
        <TrendChart
          title="Request volume (requests)"
          points={points}
          metric="requests"
          unit="Requests"
          insights={[]}
        />
        <TrendChart
          title="Error rate (%)"
          points={points}
          metric="error_rate_percent"
          unit="%"
          insights={errorInsights}
        />
        <TrendChart
          title="p95 latency (ms)"
          subtitle={service === null ? "Average of service p95 values per day" : "Daily p95 latency"}
          points={points}
          metric="p95_ms"
          unit="ms"
          insights={latencyInsights}
        />
      </div>
    </section>
  );
}
