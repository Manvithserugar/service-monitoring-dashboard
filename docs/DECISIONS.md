# Technical decisions

- Use a flat FastAPI package split into API routes, settings, schemas, services, and data access so later analytics can grow without a framework layer.
- Keep `backend/data/service-usage.json` as the read-only source file; configure its location through `DASHBOARD_DATA_FILE`.

