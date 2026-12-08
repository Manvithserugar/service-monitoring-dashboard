"use client";

import { useState } from "react";

import {
  getDatePreset,
  validateDateRange,
  type DateBounds,
  type DateRange,
  type DatePreset,
} from "@/lib/date-query";

type DateRangeFilterProps = {
  value: DateRange;
  bounds: DateBounds;
  onChange: (range: DateRange) => void;
};

const controlClass =
  "h-10 min-w-0 rounded-md border border-slate-200 bg-white px-3 text-sm text-slate-700 shadow-sm outline-none focus-visible:ring-2 focus-visible:ring-slate-300 disabled:cursor-not-allowed disabled:opacity-50";

export function DateRangeFilter({ value, bounds, onChange }: DateRangeFilterProps) {
  const [draft, setDraft] = useState(value);
  const [message, setMessage] = useState<string | null>(null);

  const commit = (next: DateRange) => {
    setDraft(next);
    const issue = validateDateRange(next.start_date, next.end_date, bounds);
    if (issue) {
      setMessage(issue.code === "reversed" ? issue.message : "Choose dates within the available data range.");
      return;
    }
    setMessage(null);
    onChange(next);
  };

  const selectPreset = (preset: DatePreset) => {
    commit(getDatePreset(preset, bounds));
  };

  const reset = () => {
    setDraft({ start_date: null, end_date: null });
    setMessage(null);
    onChange({ start_date: null, end_date: null });
  };

  return (
    <fieldset className="min-w-0 space-y-2">
      <legend className="mb-2 text-xs font-medium text-slate-600">Date range</legend>
      <div className="flex flex-wrap items-center gap-2">
        <label className="sr-only" htmlFor="start-date-filter">Start date</label>
        <input
          id="start-date-filter"
          className={`${controlClass} w-[148px]`}
          type="date"
          aria-label="Start date"
          min={bounds.start ?? undefined}
          max={bounds.end ?? undefined}
          value={draft.start_date ?? ""}
          disabled={!bounds.start || !bounds.end}
          onChange={(event) => commit({ ...draft, start_date: event.currentTarget.value || null })}
        />
        <span aria-hidden="true" className="text-sm text-slate-400">to</span>
        <label className="sr-only" htmlFor="end-date-filter">End date</label>
        <input
          id="end-date-filter"
          className={`${controlClass} w-[148px]`}
          type="date"
          aria-label="End date"
          min={bounds.start ?? undefined}
          max={bounds.end ?? undefined}
          value={draft.end_date ?? ""}
          disabled={!bounds.start || !bounds.end}
          onChange={(event) => commit({ ...draft, end_date: event.currentTarget.value || null })}
        />
      </div>
      <div className="flex flex-wrap gap-1.5">
        <button type="button" className="rounded px-2 py-1 text-xs text-slate-600 hover:bg-slate-100" onClick={() => selectPreset("last7")}>Last 7 days</button>
        <button type="button" className="rounded px-2 py-1 text-xs text-slate-600 hover:bg-slate-100" onClick={() => selectPreset("last14")}>Last 14 days</button>
        <button type="button" className="rounded px-2 py-1 text-xs text-slate-600 hover:bg-slate-100" onClick={() => selectPreset("full")}>Full range</button>
        <button type="button" className="rounded px-2 py-1 text-xs text-slate-500 hover:bg-slate-100" onClick={reset}>Reset</button>
      </div>
      {message ? <p className="text-xs text-rose-700" role="alert">{message}</p> : null}
    </fieldset>
  );
}
