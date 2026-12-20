# NEXORA AI

Two AI agents, one coordinated project roadmap.
**Software Architect → Project Manager → Validation → Streamlit UI.**

The Streamlit front end (`app.py`, `nexora/`) is wired to the multi-agent backend
(`agents/`, `services/`). Agents run on a local model through [Ollama](https://ollama.com).

## Setup

1. Install Python 3.10+ and [Ollama](https://ollama.com/download).
2. Download the model (any chat model works; the default is small and fast):
   ```bash
   ollama pull llama3.2:1b
   ```
3. Create an environment and install the dependencies.

   **Windows (PowerShell)**
   ```powershell
   python -m venv .venv
   .venv\Scripts\activate
   pip install -r requirements.txt
   ```
   **macOS / Linux**
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   ```

## Run

Make sure Ollama is running (`ollama serve`, or the desktop app), then:

```bash
streamlit run app.py
```

Open the URL Streamlit prints, create an account (or log in), choose **Create project**,
fill in the title, description, **team size, duration and team experience**, and press
**Generate Project Plan**. Watch the agents work in the AI workspace, then open the
**Project plan** and **Timeline** pages.

Deep links for quick checks: `?page=landing|login|dashboard|create|ai|plan|timeline|projects|progress|profile|settings|help`
(all except landing/login require login).

### Configuration (optional environment variables)

| Variable | Default | Meaning |
|---|---|---|
| `NEXORA_MODEL` | `llama3.2:1b` | Ollama model used by both agents |
| `NEXORA_NUM_CTX` | `4096` | Context window (tokens) |
| `NEXORA_LLM_TIMEOUT` | `300` | Seconds to wait for one model call |
| `OLLAMA_HOST` | Ollama default | Address of the Ollama server |
| `NEXORA_BACKEND` | `auto` | `auto`/`live` run the agents. `demo` replays the Orbit example (UI development only) |

A larger model (e.g. `ollama pull qwen2.5:7b`, then `NEXORA_MODEL=qwen2.5:7b`) follows the required
formats much better than the 1B default and needs far fewer fallbacks.

## Accounts, saved projects and weekly progress

* **Everything is saved per user in SQLite.** Projects, the original AI plan, tasks, weekly reports and their
  history live in `nexora/nexora_users.db` (the same file as the logins, so `projects.owner_id` is a real
  foreign key to `users.id`). The root-level `nexora_users.db` is an unused empty file and is never touched.
  Set `NEXORA_DB_PATH` to use another file.
* **Sign in again after a browser refresh.** Streamlit forgets the login on refresh, but nothing else:
  after logging in your projects, plans, task statuses and reports are all still there (also after logout
  and after restarting the app).
* **Pages:** *Dashboard* (your real totals, recent projects, next milestones), *My projects* (open, rename,
  move the start date, delete), *Project plan* (the original AI plan), *Timeline* (planned vs actual),
  *Weekly progress* (weekly report, task board, report history).
* **Weekly progress:** the project owner (team lead) submits one report per project per week: task statuses
  (not started / in progress / completed / delayed), challenges, notes and next week's goals. Submitting the
  same week again saves a *revision* (the earlier version is kept) - never a duplicate.
* **Actual vs planned:** actual % = completed tasks / all tasks. Planned % comes from the original AI schedule
  (tasks planned up to today). An unfinished task whose planned week has passed counts as *delayed*. The
  original plan is read-only (database triggers enforce it): progress never changes the planned schedule.
* **Data safety / migrations:** on first start the app adds its tables with numbered, transactional migrations
  (`schema_migrations`). If the database already holds accounts, a consistent copy is written first to
  `nexora/backups/nexora_users.db.<timestamp>.pre-migration.bak`. Re-running does nothing. Accounts are never
  modified. Every query is filtered by the logged-in user's id; other users' projects behave as "not found".

## Account, profile, settings, help and logout

* **My Account** (bottom of the sidebar) shows the signed-in user's name and email from the database.
* **Profile** - change your full name and email. The email is validated, duplicates are rejected, and the change is
  written through `auth.update_profile`; the session and sidebar are refreshed afterwards.
* **Settings** - account information, change password (`auth.change_password`, current password required) and the session.
* **Help & documentation** - in-app guide (create a project, how the two agents work, reading the plan, timeline,
  weekly progress, managing projects, limitations). Written from this README and the real pages.
* **Log out** - one function (`session.logout`) used by the sidebar and Settings: it clears the login and all per-user
  UI state and returns to the login page. Saved projects and accounts are never touched.
* Login page: dark, consistent text / password fields including browser autofill; the password show/hide button is
  Streamlit's built-in eye icon.
* The top bar shows only the breadcrumb (search / bell / badge were removed). A `DEMO MODE` tag appears only when
  `NEXORA_BACKEND=demo`.

## Tests

```bash
pip install -r requirements-dev.txt
python -m pytest
```

No Ollama or model is needed: the LLM is replaced by a fake. The tests cover the agents, validator,
Architect parser, plan assembly, the adapter (event order, data hand-off, errors), storage / ownership /
migrations / weekly reports (`test_store.py`), the progress maths (`test_progress.py`), the views and `app.py`
itself (against a stub `streamlit`, `test_views.py`, `test_app_entry.py`), and the SQLite login. Tests use
temporary databases only and never touch `nexora/nexora_users.db`. `tests/test_app_smoke.py` additionally runs the real app with
Streamlit's `AppTest` when Streamlit is installed. These tests prove the logic and wiring; how well a
real model writes the text must still be judged on a real run.

## How it works

```
Create form ──brief──▶ nexora/backend.run_pipeline
                         1. agents.architect          → 11-section markdown design
                            services.blueprint        → parsed stack, schema, modules, requirements
                         2. agents.project_manager    → works from the Architect's actual output:
                            (build_project_plan)        phases, weekly tasks, member assignment,
                                                        outcomes, risks (structured + markdown)
                         3. services.planner          → validate_blueprint (+ structural checks)
                         4. services.blueprint        → plan dict ──▶ plan / timeline / dashboard pages
```

* `run_pipeline` yields `architect_start / architect_done / handoff / pm_start / progress / pm_done / done`;
  the AI workspace page turns them into the live log and progress bar (one step per planned week).
* Python decides structure (phases, week numbers, who does which task); the model writes the task
  sentences, weekly outcomes and risks. Every member is guaranteed at least one task, tasks follow member roles
  (Backend & Database / Frontend / Integration & QA) and are spread evenly.
* The plan page shows requirements, stack, architecture, schema, phases, the weekly timeline with the
  member for every task, per-member allocation, dependencies, deliverables, risks, the validation
  report, and a Markdown download.

### Failures and fallbacks are never hidden

* If Ollama is unreachable, the model is missing, or the Architect output is unusable, the workspace shows an
  error and **no plan is created** – demo data is never substituted.
* If the model's wording for a task/outcome/risk list is rejected (too short, placeholder text, invented
  technology or member, repeated…), a deterministic text derived from the Architect's design is used **and
  recorded**: it is listed under *Fallbacks used*, tasks are tagged `template` on the plan page, a note appears
  when most of the plan is templated, and the downloaded Markdown contains a *Fallbacks Used* section.
* Validation warnings (missing sections, wrong week count, idle or invalid members, no testing near the end,
  technologies the Architect did not choose, …) are shown in the workspace and on the plan page.

## Project layout

```
app.py                     Streamlit entry point (routing, login guard, sidebar)
nexora/                    Front end: theme, components, views/, auth (SQLite), schedule
  backend.py               Adapter: brief → agents → validation → plan dict
agents/                    architect.py, project_manager.py, llm.py (Ollama)
services/                  parsing.py, planner.py (validation), blueprint.py (markdown → plan dict)
tests/                     pytest suite
backend_app.py             The original standalone backend UI (reference; `streamlit run backend_app.py`)
```

## Known limitations

* Quality of the generated text depends on the model; with the 1B default expect some fallbacks.
* Generation time grows with project length (one model call per week plus risks).
* The login itself is not remembered across a browser refresh (existing behaviour); data is.
* Each project has one owner who acts as the team lead; there are no shared / multi-user projects.
* The planned-vs-actual numbers are based on task counts (every task weighs the same).
* The new pages were exercised with a stub Streamlit and real SQLite, but not yet looked at in a real browser:
  check the login fields (autofill), the sidebar height on your screen and the help page on a first run.
* "Remember me" on the login form is only a checkbox; it does not keep you logged in.
* Never commit `nexora/nexora_users.db` or `nexora/backups/` (see `.gitignore`).
