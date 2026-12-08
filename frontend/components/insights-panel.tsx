"use client";

import { ChevronRight } from "lucide-react";

import type { OperationalInsight } from "@/lib/api-types";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent } from "@/components/ui/card";

type InsightsPanelProps = {
  insights: OperationalInsight[];
  onSelectService: (service: string) => void;
  dateRangeActive: boolean;
};

export function InsightsPanel({ insights, onSelectService, dateRangeActive }: InsightsPanelProps) {
  return (
    <section aria-labelledby="insights-heading" className="space-y-3">
      <div>
        <h2 id="insights-heading" className="text-lg font-semibold tracking-tight text-slate-950">
          Insights
        </h2>
        <p className="mt-1 text-sm text-slate-500">Services that may need attention.</p>
      </div>

      {insights.length === 0 ? (
        <Card>
          <CardContent className="py-6">
            <p className="text-sm font-medium text-slate-800">
              No unusual trends detected for this selection.
            </p>
            <p className="mt-1 text-sm text-slate-500">
              {dateRangeActive
                ? "Trend rules compare the latest 5 days with the 14 days before, so they need enough history per service; short ranges can show no insights."
                : "Trend rules compare the latest 5 days with the 14 days before, so they need enough history per service."}
            </p>
          </CardContent>
        </Card>
      ) : (
        <div className="grid grid-cols-1 gap-3 lg:grid-cols-2">
          {insights.map((insight) => (
            <Card key={insight.id}>
              <button
                type="button"
                onClick={() => onSelectService(insight.service)}
                aria-label={`Filter dashboard to ${insight.service}`}
                className="group block w-full rounded-2xl px-5 py-5 text-left outline-none focus-visible:ring-2 focus-visible:ring-slate-400 focus-visible:ring-offset-2 sm:px-6"
              >
                <span className="flex flex-wrap items-center justify-between gap-2">
                  <span className="flex items-center gap-2">
                    <span className="text-base font-semibold text-slate-900">
                      {insight.service}
                    </span>
                    <Badge variant={insight.severity}>{insight.severity}</Badge>
                  </span>
                  <ChevronRight
                    className="size-4 text-slate-400 transition group-hover:translate-x-0.5"
                    aria-hidden="true"
                  />
                </span>
                <span className="mt-1 block text-sm text-slate-500">{insight.metric}</span>
                <span className="mt-4 block text-sm font-medium leading-5 text-slate-800">
                    {insight.observed_change}
                </span>
                <span className="mt-3 block text-xs leading-5 text-slate-500">
                    Baseline: {insight.baseline_description}
                </span>
                <span className="mt-3 block text-sm leading-5 text-slate-600">
                  {insight.why_it_matters}
                </span>
              </button>
            </Card>
          ))}
        </div>
      )}
    </section>
  );
}
