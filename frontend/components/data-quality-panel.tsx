"use client";

import { ChevronDown } from "lucide-react";

import type { DataQualitySummary } from "@/lib/api-types";
import { Collapsible, CollapsibleContent, CollapsibleTrigger } from "@/components/ui/collapsible";
import { Card } from "@/components/ui/card";

export function DataQualityPanel({ report }: { report: DataQualitySummary }) {
  const issueCounts = Object.entries(report.issue_counts).filter(([, count]) => count > 0);

  return (
    <Collapsible>
      <Card className="overflow-hidden">
        <CollapsibleTrigger className="group flex w-full items-center justify-between gap-3 px-5 py-4 text-left outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-slate-400 sm:px-6">
          <span>
            <span className="block text-base font-semibold text-slate-900">Data quality</span>
            <span className="mt-1 block text-sm text-slate-500">
              Dataset-wide summary; unaffected by the active filters.
            </span>
          </span>
          <ChevronDown
            className="size-4 shrink-0 text-slate-500 transition-transform group-data-[state=open]:rotate-180"
            aria-hidden="true"
          />
        </CollapsibleTrigger>
        <CollapsibleContent>
          <div className="grid gap-5 border-t border-slate-200 px-5 py-5 text-sm sm:grid-cols-2 sm:px-6 lg:grid-cols-4">
            <div>
              <h3 className="font-medium text-slate-800">Records</h3>
              <p className="mt-2 text-slate-600">
                {report.raw_record_count.toLocaleString("en-US")} raw
              </p>
              <p className="text-slate-600">
                {report.cleaned_record_count.toLocaleString("en-US")} cleaned
              </p>
            </div>

            <div>
              <h3 className="font-medium text-slate-800">Issue types</h3>
              {issueCounts.length > 0 ? (
                <ul className="mt-2 space-y-1 text-slate-600">
                  {issueCounts.map(([type, count]) => (
                    <li key={type} className="flex justify-between gap-3">
                      <span>{type.replaceAll("_", " ")}</span>
                      <span className="tabular-nums">{count}</span>
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="mt-2 text-slate-500">None</p>
              )}
            </div>

            <div>
              <h3 className="font-medium text-slate-800">Corrections</h3>
              {report.corrections.length > 0 ? (
                <ul className="mt-2 space-y-3 text-slate-600">
                  {report.corrections.map((correction) => (
                    <li key={`${correction.source_index}-${correction.date}`}>
                      <p className="font-medium text-slate-700">
                        {correction.original_value} → {correction.corrected_value}
                      </p>
                      <p className="mt-0.5 text-xs leading-5">{correction.reason}</p>
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="mt-2 text-slate-500">None</p>
              )}
            </div>

            <div>
              <h3 className="font-medium text-slate-800">Missing combinations</h3>
              {report.missing_combinations.length > 0 ? (
                <ul className="mt-2 space-y-1 text-slate-600">
                  {report.missing_combinations.map((missing) => (
                    <li key={`${missing.service}-${missing.date}`}>
                      {missing.service} · {missing.date}
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="mt-2 text-slate-500">None</p>
              )}
            </div>
          </div>
        </CollapsibleContent>
      </Card>
    </Collapsible>
  );
}
