# Integration change log

## Created
- `services/blueprint.py` – parses the Architect markdown, assembles the plan dict, builds the Markdown download
- `tests/conftest.py`, `tests/samples.py`, `tests/test_blueprint.py`, `tests/test_adapter.py`,
  `tests/test_views.py`, `tests/stub_streamlit.py`, `tests/test_auth.py`, `tests/test_app_smoke.py`
- `pytest.ini`, `requirements-dev.txt`, `CHANGES.md`
- `backend_app.py` – the original backend `app.py`, kept unchanged apart from a docstring

## Modified
- `nexora/backend.py` – real pipeline (threaded progress, error type, validation, demo only on request)
- `agents/llm.py` – lazy `ollama` import, env configuration, request timeout
- `agents/project_manager.py` – new `build_project_plan()` (structured result; `generate_project_plan()`
  unchanged for callers), per-task `model`/`fallback` tracking, `build_dependencies/deliverables`
  helpers (same markdown output), more tasks per week for larger teams
- `nexora/views/create.py` – team size, duration, experience inputs; input validation
- `nexora/views/workspace.py` – real counts, per-week progress, error state, fallback/validation display
- `nexora/views/plan.py` – requirements, weekly timeline, member allocation, dependencies, deliverables,
  risks, validation/fallback report, download; tolerant of missing architect data
- `nexora/views/timeline.py`, `nexora/views/dashboard.py`, `nexora/components.py` – HTML escaping of model/user text
- `tests/test_pipeline.py` – rewritten as pytest (no `sys.exit()` / import-time side effects)
- `requirements.txt`, `README.md`

## Unchanged
`app.py`, `nexora/auth.py`, `nexora/theme.py`, `nexora/schedule.py`, `nexora/data.py`, `views/landing.py`,
`views/login.py`, `views/settings.py`, the architect prompt, `services/parsing.py`, `services/planner.py`,
the SQLite databases, `.streamlit/config.toml`.


# Update: permanent storage and weekly progress

## Created
- `nexora/store.py` (SQLite storage, migrations, backups, ownership), `nexora/progress.py` (planned vs actual maths),
  `nexora/portfolio.py` (dashboard / loading helpers), `nexora/session.py` (current user / project)
- `nexora/views/projects.py` (My projects), `nexora/views/weekly.py` (weekly progress)
- tests: `test_store.py`, `test_progress.py`, `test_app_entry.py`; rewritten `test_views.py`

## Modified
- `app.py` (no demo seeds, new routes, per-user sidebar, logout clears project state)
- `nexora/auth.py` (only: `NEXORA_DB_PATH` override), `nexora/schedule.py` (accepts stored start / today)
- `nexora/components.py` (nav, sidebar stats, account badge instead of DEMO, shared empty state)
- `nexora/data.py` (removed `USER_NAME` and sample projects), `nexora/views/dashboard.py`, `workspace.py`
  (saves to the database), `plan.py`, `timeline.py` (planned vs actual), `create.py` (no sample prefill), `login.py`
- `tests/conftest.py`, `tests/stub_streamlit.py`, `tests/test_app_smoke.py`, `README.md`

## Database
Migration 1 adds `projects`, `project_plans` (immutable), `tasks` (planned fields immutable), `weekly_updates`,
`weekly_update_revisions`, `schema_migrations`. The `users` table is unchanged.


# Update: final UI fixes (account, help, login, top bar)

## Created
- `nexora/views/profile.py`, `nexora/views/help.py`, `tests/test_account.py`, `.gitignore`

## Modified
- `nexora/views/login.py` (dark inputs incl. autofill, native password toggle, signup notice, shared email check)
- `nexora/components.py` (top bar = breadcrumb only; sidebar account block, Help link; removed search / bell icons)
- `nexora/theme.py` (account block, topbar, password-field styling, labels)
- `nexora/views/settings.py` (rewritten: account info, password, session)
- `nexora/auth.py` (+`is_valid_email`, `get_user`; `update_profile` hardened - same table, no schema change)
- `nexora/session.py` (+`logout`, `refresh_user`, flash helpers), `app.py` (routes; local logout removed)
- tests: `stub_streamlit.py`, `test_views.py`, `test_app_entry.py`, `test_app_smoke.py`, `conftest`-compatible fixtures
