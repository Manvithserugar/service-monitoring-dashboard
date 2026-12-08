# Service Monitoring Dashboard

A small operational analytics dashboard for reviewing service usage, reliability, cost, and deterministic operational alerts.

## Quick start

```bash
docker compose up --build
```

- Frontend: <http://localhost:3000>
- API documentation: <http://localhost:8000/docs>

The Compose setup builds the read-only dataset into the backend image and waits for the backend health check before starting the frontend.

The Compose file validates with `docker compose config`. Container startup has not been verified in this workspace because the Docker CLI cannot access the Docker daemon socket.

## Running without Docker

Start each service in its own terminal:

```bash
cd backend
uv run uvicorn app.main:app --reload
```

```bash
cd frontend
npm install
npm run dev
```

The frontend defaults to `http://localhost:8000` for its API base URL. Override it in `frontend/.env.local` with `NEXT_PUBLIC_API_BASE_URL` when needed.

## Tests and checks

From `backend/`:

```bash
uv run pytest
uv run ruff check
uv run ruff format --check
```

From `frontend/`:

```bash
npm run lint
npx tsc --noEmit
npm test
npm run build
```

`npm test` runs the Vitest unit tests for formatters and date/query helpers.

## Manual API testing with Bruno

Open `backend/dashboard_bruno/` in Bruno and select the `local` environment. The collection has eight usage requests:

- All services, search service, date range, and search service with a date range.
- Empty result, invalid date range, unknown service, and invalid date format.

## Architecture

Raw JSON → validation → normalization → quality handling → analytics → API → dashboard. The backend owns data cleaning, calculations, health status, and insights; the frontend presents the API response and handles filters and sorting.

## Key decisions

See [docs/DECISIONS.md](docs/DECISIONS.md) for the decision log.

- Validate records independently, normalize service labels, remove exact duplicates, and exclude both sides of conflicting duplicates; never fabricate missing records.
- Correct the Oct 19 `Payments-API` label to `web-gateway` only when `web-gateway` has no row that day, the row's 588,035 requests, 46 ms p95, and $147.03 fit its historical ranges but fall outside Payments-API's, and its region appears in web-gateway history; report the correction evidence.
- Calculate error rates with weighted error and request totals; exclude invalid negative costs from cost totals while retaining valid request and error counts.
- Label latency summaries as means of daily p95 values, not aggregate p95 measurements.
- Use deterministic insight rules with at least 14 baseline days and 5 recent service days; insufficient history produces no comparison alert.

## Implemented features

- A health endpoint and a usage API with service and inclusive date filters, typed responses, and dataset-wide data-quality reporting.
- Service filter, KPI cards, sortable service breakdown with status, three independent trend charts, and deterministic insights.
- URL-backed start/end date controls with dataset-relative 7-day, 14-day, and full-range presets.
- Collapsed data-quality summary showing corrections, issue counts, and missing service/date combinations.
- Eight usage Bruno requests and a local environment for manual API requests.

## What I would do next with more time

- Add previous-period comparisons.
- Add region filtering and a human-approval flow for newly detected candidate mislabels.
- Add CI checks.

See the [API contract](docs/API.md) for endpoint parameters, response fields, and error behavior.
