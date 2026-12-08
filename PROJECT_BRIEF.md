# Operational Analytics Dashboard — Project Brief

## 1. Objective

Build a small operational analytics dashboard for an operations lead to understand service usage and performance over the last 30 days.

The dashboard should answer three questions:

- How are our services performing?
- Are there any unusual trends or problems?
- Which services need attention?

Prioritize useful insights, correct data handling, and a clear interface over building a generic monitoring platform.

## 2. Dataset

Source: `service-usage.json`

- Date range: October 1–30, 2026.
- Expected services: 8.
- Expected records: 240 (8 services × 30 days).
- Actual records: 241.

### Fields

| Field | Description |
|---|---|
| `date` | Usage date |
| `service` | Service identifier |
| `region` | Deployment region |
| `requests` | Number of requests |
| `errors` | Number of errors |
| `p95_ms` | 95th percentile latency in milliseconds |
| `cost_usd` | Cost in USD |

### Services

`auth-api`, `payments-api`, `search`, `notifications`, `reports`, `media-resize`, `web-gateway`, `ledger`.

### Known data-quality issues

1. Exact duplicate: `payments-api` on October 12.
2. Missing latency: `p95_ms` is null for `media-resize` on October 5 and `auth-api` on October 15.
3. Invalid cost: `search` has a negative cost (-130.28 USD) on October 9.
4. Suspected mislabel: On October 19, `Payments-API` has 588,035 requests, 46 ms p95 latency, and 147.03 USD cost. These metrics resemble `web-gateway`, which is missing that day's record. Investigate and apply a narrowly scoped correction only if justified.
5. Missing service/date combinations should be identified rather than fabricated.

Preserve the original dataset. Cleaning and corrections should be traceable and documented.

## 3. Core features

### A. Operational overview

Display three primary KPIs:

- Total requests.
- Overall error rate.
- Total cost (USD).

Calculation rules:
- Total requests = sum of valid requests.
- Error rate = total errors / total requests × 100 (weighted, not average daily error rates).
- Total cost = sum of valid costs.
- Handle zero requests and invalid values safely.

### B. Service filtering

Provide a filter for all eight services.

Filtering should consistently update:
- KPI values.
- Charts.
- Service breakdown.
- Relevant insights.

### C. Usage and performance trends

Provide time-series visualizations for:
- Request volume.
- Error rate.
- p95 latency.

Avoid combining metrics with incompatible scales on the same axis.

### D. Service breakdown

Show a table containing:
- Service.
- Total requests.
- Error rate.
- Average daily p95 latency.
- Total cost.
- Health/status indicator.

Allow sorting if practical.

Important: Average daily p95 is not the same as an aggregate p95. Label it accurately.

### E. Automated operational insights

Identify unusual trends using deterministic, explainable rules rather than ML.

Examples:
- Sustained increase in latency.
- Increasing error rate.
- Unusual request-volume spikes or drops.
- Missing telemetry.

Each insight should communicate:
- Affected service.
- Metric.
- Observed change.
- Comparison baseline.
- Why it deserves attention.

A notable dataset trend is the sharp increase in Search latency during the final part of October: p95 rises from 335 ms on October 21 to 1,389 ms on October 30, alongside increasing errors.

## 4. Stretch features

Implement only after the core experience works:

- Date-range filtering.
- Search services and table sorting.
- Previous-period comparisons.
- Data-quality summary.
- Region filtering.
- More advanced anomaly detection.
- CSV export or service-level detail view.

Do not sacrifice core quality to implement stretch features.

## 5. Data processing requirements

Use a simple pipeline:

Raw JSON → validation → normalization → quality handling → analytics.

Rules:
- Remove exact duplicates while retaining one copy.
- Flag conflicting duplicates instead of arbitrarily choosing one.
- Preserve null latency and exclude it from latency calculations.
- Exclude negative costs from cost totals and report the issue.
- Reject records with invalid dates or negative request/error counts.
- Flag unknown services.
- Report missing service/date combinations.
- Do not silently modify suspicious records.
- Expose a data-quality summary where practical.

## 6. Backend technology

- Python 3.11+
- FastAPI
- Pydantic v2
- Uvicorn
- pydantic-settings
- pytest
- httpx
- Ruff
- uv for dependency and environment management.

Use JSON as the source of truth. No database, ORM, Redis, Celery, pandas, or unnecessary infrastructure.

Keep the backend modular. Separate API handling, business logic, data access, and schemas where appropriate, without overengineering the folder structure.

## 7. Frontend technology

- Next.js
- TypeScript
- Tailwind CSS
- shadcn/ui
- Recharts

The frontend should focus on clear presentation, responsive layouts, meaningful visual hierarchy, and consistent filtering.

Backend owns analytics calculations; frontend owns presentation and interaction.

## 8. API and API testing

Start with:
- `GET /api/health`
- `GET /api/usage`

The usage endpoint should support:
- `service`
- `start_date`
- `end_date`

Use explicit request validation and response schemas.

Use Bruno for manual API testing. The existing `backend/dashboard_bruno/` directory is reserved for Bruno collections and environments.

Use pytest and httpx for automated API and business-logic tests.

## 9. Testing requirements

### Data quality
- Valid and invalid records.
- Missing required fields.
- Null p95 values.
- Negative costs.
- Exact duplicates.
- Conflicting duplicates.
- Suspected mislabels.
- Unknown services.
- Missing service/date combinations.

### Analytics
- Total request calculation.
- Weighted error-rate calculation.
- Valid cost aggregation.
- Average available daily p95 calculation.
- Service filtering.
- Inclusive date filtering.
- Empty datasets.
- Zero-request handling.
- Null latency handling.

### Insights
- Sustained latency increase.
- Rising error rate.
- Request-volume anomalies.
- Missing telemetry.
- Normal fluctuations that should not trigger alerts.
- Insufficient historical data for comparisons.

### API
- Successful requests.
- Service filtering.
- Date filtering.
- Invalid date ranges.
- Unknown service handling.
- Empty results.
- Correct response schemas and error responses.

Frontend tests are optional if time permits. Prioritize backend correctness and data handling.

## 10. Scope and engineering principles

This is a small take-home assignment, not a production monitoring platform.

Priorities:
1. Correct calculations and data handling.
2. Useful operational insights.
3. Clear and intuitive dashboard.
4. Clean API design.
5. Meaningful tests.
6. Simple, maintainable implementation.

Avoid unnecessary abstractions and infrastructure. Document meaningful technical decisions and implemented features briefly as the project evolves.
