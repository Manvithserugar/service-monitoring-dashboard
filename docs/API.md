# API contract

The API serves the cleaned dataset through the existing validation pipeline. Analytics and insights are computed by their service modules; handlers only validate query input and delegate. The pipeline result is loaded and cached once per process.

## `GET /api/usage`

Optional query parameters:

| Parameter | Format | Behavior |
| --- | --- | --- |
| `service` | Service identifier | Exact match against one of the eight expected services. |
| `start_date` | ISO date (`YYYY-MM-DD`) | Inclusive lower date bound. |
| `end_date` | ISO date (`YYYY-MM-DD`) | Inclusive upper date bound. |

The same filters apply to KPIs, service breakdown, time series, and insights. A valid filter that matches no records returns `200`, zero requests and cost, a null error rate, and empty breakdown, time-series, and insight lists. The data-quality summary and `meta.all_services` remain dataset-wide; `meta.data_start_date` and `meta.data_end_date` describe the unfiltered cleaned dataset.

### Response shape

- `filters`: applied `service`, `start_date`, and `end_date` (null when omitted).
- `meta`: all eight expected service identifiers plus unfiltered cleaned data start/end dates.
- `kpis`: `total_requests`, weighted `error_rate_percent` (null when requests are zero), and `total_cost_usd` (valid costs only).
- `service_breakdown`: one row per service in the filtered data, with requests, weighted error rate, valid cost, days with data, `status` (`healthy`, `warning`, or `critical`), and `avg_daily_p95_ms`. The latency field is a mean of available daily p95 values, not an aggregate p95.
- `time_series`: one row per filtered date with requests, weighted daily error rate, and `p95_ms`, the mean of available service p95 values for that day (not a true aggregate p95).
- `insights`: deterministic insights for the filtered records and date range.
- `data_quality`: unfiltered `raw_record_count`, `cleaned_record_count`, `issue_counts`, correction entries with evidence, `missing_combinations`, and issue detail entries.

### Validation errors

All query validation failures return `422` with the same envelope. `details` identifies the query parameter and explains the error. Unknown service messages list all accepted services; reversed date ranges require `start_date` to be on or before `end_date`.

```json
{
  "error": {
    "code": "invalid_request",
    "message": "Request validation failed",
    "details": [
      {
        "parameter": "service",
        "message": "Unknown service 'other-api'. Valid services: auth-api, payments-api, search, notifications, reports, media-resize, web-gateway, ledger."
      }
    ]
  }
}
```

Invalid ISO dates use the same response shape, with the date parser's message in `details`. `GET /api/health` remains unchanged and returns `{"status":"ok"}`.

### Trimmed real-data example

This is an excerpt from `/api/usage?service=search`; the actual response also contains the full time series and dataset-wide quality details.

```json
{
  "filters": {"service": "search", "start_date": null, "end_date": null},
  "meta": {
    "all_services": ["auth-api", "payments-api", "search", "notifications", "reports", "media-resize", "web-gateway", "ledger"],
    "data_start_date": "2026-10-01",
    "data_end_date": "2026-10-30"
  },
  "kpis": {
    "total_requests": 6930654,
    "error_rate_percent": 1.1398924257364456,
    "total_cost_usd": 3314.21
  },
  "service_breakdown": [
    {
      "service": "search",
      "total_requests": 6930654,
      "error_rate_percent": 1.1398924257364456,
      "avg_daily_p95_ms": 455.03333333333336,
      "total_cost_usd": 3314.21,
      "days_with_data": 30,
      "status": "critical"
    }
  ],
  "insights": [
    {
      "rule": "sustained_latency_increase",
      "service": "search",
      "metric": "p95_ms",
      "severity": "critical",
      "observed_change": "recent mean p95 rose from 360.79 ms to 1,186.6 ms; 5/5 recent days were above the baseline mean",
      "baseline_description": "mean p95 of 14 prior service days (Oct 12–Oct 25)",
      "current_value": 1186.6,
      "baseline_value": 360.7857142857143,
      "window_start": "2026-10-26",
      "window_end": "2026-10-30",
      "why_it_matters": "Sustained latency growth can make the service slower for its users."
    }
  ]
}
```

## Bruno manual testing

Start the API from `backend/`:

```bash
uv run uvicorn app.main:app --reload
```

Open `backend/dashboard_bruno/` as a collection in Bruno and select the `local` environment, which sets `baseUrl` to `http://localhost:8000`. The collection has eight usage requests covering unfiltered, service-filtered, date-filtered, empty-result, and invalid-query cases. Their assertions check response fields and the common `422` error envelope.
