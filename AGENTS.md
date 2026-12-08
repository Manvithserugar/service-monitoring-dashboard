# Project conventions

- Follow the priorities in `PROJECT_BRIEF.md` section 10: correctness first, then useful insights, clear presentation, clean API design, meaningful tests, and simple maintainability.
- Keep the project small. Do not add pandas, a database, ORM, Redis, Celery, or unnecessary infrastructure/dependencies.
- The backend owns all analytics calculations; the frontend handles presentation and interaction only.
- Treat raw JSON as the source of truth and never mutate it. Every cleaning step or correction must be traceable and reported in the data-quality summary.
- Finish every task with `uv run ruff check`, `uv run ruff format --check`, and `uv run pytest` passing.
- Write meaningful tests, including relevant edge cases rather than only happy paths.
- Record meaningful technical decisions in `docs/DECISIONS.md` in one or two lines each.
- Every new endpoint must ship with Bruno files in `backend/dashboard_bruno/` (a collection and a local environment) covering the success case and at least one error case, so endpoints can be tested manually.

