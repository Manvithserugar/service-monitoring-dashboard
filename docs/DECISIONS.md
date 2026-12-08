# Technical decisions

- Use a flat FastAPI package split into API routes, settings, schemas, services, and data access so later analytics can grow without a framework layer.
- Keep `backend/data/service-usage.json` as the read-only source file; configure its location through `DASHBOARD_DATA_FILE`.
- Validate each raw row independently with strict Pydantic schemas; keep flagged rows traceable while exposing explicit analytics and cost validity flags.
- Correct the Oct 19 suspected service label only when its date slot is missing, all three metrics fit the target's historical ranges and fall outside the labelled service's ranges, and the region matches target history.
- Apply service and inclusive date filters once to analytics-eligible records so KPIs, breakdown, and daily series share the same scope; calculate error rates from aggregate errors and requests.
- Label latency summaries as means of available daily or per-service p95 values, never as aggregate p95 measurements.
- Latency alerts compare the last five service data days with the preceding fourteen, skip null p95 values, and require four recent values above the baseline mean.
- Error alerts use weighted window rates, a 0.1 percentage-point minimum rise, and at least 1,000 recent requests; severity is critical at three times baseline.
- Volume alerts compare recent daily requests with the baseline median and group consecutive spike or drop days into one warning per direction.
- Telemetry warnings combine null-p95 dates with filtered missing combinations; service status is the highest severity among that service's insights.
- Load and validate the JSON source once through a cached FastAPI dependency, which tests can override without touching the loader.
- Normalize every query validation failure to one `invalid_request` 422 envelope with parameter-specific details; keep response assembly in a usage service, outside the route.
- Keep FastAPI and httpx on compatible minor ranges so the required FastAPI `TestClient` remains usable with the project's supported dependencies.
- Frontend service selection lives in the URL query string and the usage client forwards optional dates, keeping shared views stable as date controls are added.
- Frontend renders API-provided calculations and status unchanged; nullable metrics display an em dash, and the table labels p95 means explicitly.
- Keep frontend dates as validated `YYYY-MM-DD` strings; ignore invalid or out-of-range URL dates with a visible notice instead of parsing date-only strings through JavaScript `Date`.
- Compute 7-day and 14-day presets inclusively from the dataset's end date and clamp them to its start; URL query state preserves shared filtered views.
- Trend insights retain the backend's 5 recent / 14 baseline day history requirement, so short filtered ranges can legitimately return no insights.
- Trend metrics use separate charts and axes, preserve nulls as gaps, and shade latency/error insight windows only for a selected service.
- Place insights before trends and the service table, with dataset-wide quality details in a collapsed section at the end.
- Build the frontend as a Next standalone image and compile with webpack; inline the browser-facing API host URL at build time while keeping runtime images limited to required artifacts.
- Build backend dependencies from `uv.lock` without the development group, then copy only the venv, app code, and read-only source data into a non-root runtime image.

