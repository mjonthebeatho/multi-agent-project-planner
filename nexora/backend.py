"""Adapter between the Streamlit UI and the NEXORA multi-agent backend.

The UI only ever talks to ``run_pipeline``. The workflow is

    brief -> Software Architect -> Project Manager -> validation -> plan dict

* ``_call_architect``        runs ``agents.architect`` and parses its markdown.
* ``_call_project_manager``  runs ``agents.project_manager`` on the Architect's
                             ACTUAL output (not on the brief) and returns the
                             structured weekly plan.
* ``_call_validation``       runs ``services.planner.validate_blueprint`` plus
                             structural checks on the assembled plan.

Failure policy: if generation fails, ``PipelineError`` is raised and the UI
shows the error. Demo data is NEVER substituted for a failed run. The Orbit
demo is only used when explicitly requested with ``NEXORA_BACKEND=demo``.

Events yielded by ``run_pipeline`` (consumed by ``views/workspace.py``):

    architect_start  None
    architect_done   architect payload (tech_stack, schema, modules, ...)
    handoff          None
    pm_start         {"tasks": int, "weeks": int}
    progress         {"agent": "pm", "done": int, "total": int, "message": str}
    pm_done          {"tasks": int, "weeks": int}
    done             {"plan": dict, "issues": [str], "elapsed": float}
"""
from __future__ import annotations

import copy
import os
import queue
import threading
import time
from typing import Any, Iterator

from . import data

# "auto" and "live" run the real agents; "demo" replays the Orbit example.
MODE = os.environ.get("NEXORA_BACKEND", "auto")  # auto | live | demo
BACKEND_WIRED = True

SKILL_LEVELS = ["Beginner", "Intermediate", "Advanced"]
MAX_DESCRIPTION = 2000


class PipelineError(Exception):
    """Generation failed. ``stage`` is architect | project_manager | input."""

    def __init__(self, message: str, stage: str = "pipeline"):
        super().__init__(message)
        self.stage = stage


class _Cancelled(Exception):
    pass


# --------------------------------------------------------------------------
# Input handling
# --------------------------------------------------------------------------
def normalize_brief(brief: dict) -> dict:
    """Validate the UI brief and fill defaults for the team settings."""

    title = (brief.get("title") or "").strip()
    description = (brief.get("description") or "").strip()
    if not title or not description:
        raise PipelineError("Add a project title and a description.", "input")
    if len(description) < 10:
        raise PipelineError("The description is too short (min. 10 characters).", "input")
    if len(description) > MAX_DESCRIPTION:
        raise PipelineError(
            f"The description is too long ({len(description)} of {MAX_DESCRIPTION} characters).", "input")

    try:
        team = int(brief.get("team_size", 4))
        weeks = int(brief.get("duration_weeks", 6))
    except (TypeError, ValueError):
        raise PipelineError("Team size and duration must be whole numbers.", "input")
    if not 1 <= team <= 20:
        raise PipelineError("Team size must be between 1 and 20.", "input")
    if not 1 <= weeks <= 52:
        raise PipelineError("Duration must be between 1 and 52 weeks.", "input")

    skill = brief.get("skill_level") or "Intermediate"
    if skill not in SKILL_LEVELS:
        raise PipelineError(f"Skill level must be one of: {', '.join(SKILL_LEVELS)}.", "input")

    ptype = brief.get("project_type") or "Web application"
    return {"title": title, "description": description, "project_type": ptype,
            "team_size": team, "duration_weeks": weeks, "skill_level": skill}


def _architect_idea(spec: dict) -> str:
    return (f"{spec['title']}\nProject type: {spec['project_type']}\n\n{spec['description']}")


def _pm_idea(spec: dict) -> str:
    text = f"{spec['title']} ({spec['project_type']}): {spec['description']}"
    return " ".join(text.split())[:400]


# --------------------------------------------------------------------------
# 1. The three backend calls
# --------------------------------------------------------------------------
def _call_architect(spec: dict) -> dict:
    """Run the Architect Agent. Returns the parsed payload (incl. ``markdown``)."""
    from agents.architect import generate_architecture
    from services.blueprint import architect_payload, parse_architecture

    try:
        markdown = generate_architecture(
            idea=_architect_idea(spec),
            team_size=spec["team_size"],
            duration_weeks=spec["duration_weeks"],
            skill_level=spec["skill_level"],
        )
    except Exception as exc:  # pragma: no cover - agent already catches most errors
        raise PipelineError(f"Software Architect failed: {exc}", "architect") from exc

    if not markdown or markdown.startswith("Architect Agent Error:"):
        reason = markdown.replace("Architect Agent Error:", "").strip() or "empty response"
        raise PipelineError(f"Software Architect failed: {reason}", "architect")

    parsed = parse_architecture(markdown)
    found = sum(1 for v in (parsed["overview"], parsed["functional"], parsed["non_functional"],
                            parsed["stack"], parsed["modules"], parsed["schema"], parsed["endpoints"]) if v)
    if found < 3:
        raise PipelineError(
            "The Architect's answer could not be understood (almost none of the required sections "
            "were found). Try again, or use a larger model (NEXORA_MODEL).", "architect")

    return architect_payload(markdown, spec["duration_weeks"])


def _call_project_manager(architecture: dict, spec: dict, progress=None) -> dict:
    """Run the Project Manager on the Architect's real output."""
    from agents.project_manager import ModelUnavailable, build_project_plan

    try:
        return build_project_plan(
            idea=_pm_idea(spec),
            architecture=architecture["markdown"],
            team_size=spec["team_size"],
            duration_weeks=spec["duration_weeks"],
            skill_level=spec["skill_level"],
            progress=progress,
        )
    except ModelUnavailable as exc:
        raise PipelineError(f"Project Manager failed: the model could not be reached ({exc}).",
                            "project_manager") from exc


def _call_validation(plan: dict) -> list[str]:
    """Validate the generated blueprint; returns a list of problems (empty = valid)."""
    from services.planner import validate_blueprint

    md = plan.get("markdown") or {}
    issues = validate_blueprint(
        architecture=md.get("architecture", ""),
        project_plan=md.get("project_plan", ""),
        team_size=plan["team_size"],
        duration_weeks=plan["weeks"],
    )

    # Structural checks on the data the UI will actually render.
    if not plan.get("tech_stack"):
        issues.append("No technology stack could be read from the Architect's output.")
    if not plan.get("schema"):
        issues.append("No database entities could be read from the Architect's output.")
    if len(plan.get("architecture", [])) < 3:
        issues.append("Fewer than three architecture components could be read from the Architect's output.")
    weeks_found = [w["week"] for w in plan.get("weekly", [])]
    if weeks_found != list(range(1, plan["weeks"] + 1)):
        issues.append("The weekly schedule does not cover every project week.")
    used = {t["member"] for w in plan.get("weekly", []) for t in w["tasks"]}
    idle = [m for m in range(1, plan["team_size"] + 1) if m not in used]
    if idle:
        issues.append("Members without tasks: " + ", ".join(f"Member {m}" for m in idle) + ".")
    return issues


# --------------------------------------------------------------------------
# 2. Pipeline used by the UI
# --------------------------------------------------------------------------
def _live_available() -> bool:
    return MODE != "demo"


def _stream(fn, cancel: threading.Event):
    """Run ``fn(progress)`` in a worker thread; yield its progress, return its result.

    A thread is needed because the agents report progress through a callback,
    while the UI consumes a generator. The worker never touches Streamlit.
    """
    events: queue.Queue = queue.Queue()
    outcome: dict = {}

    def progress(done, total, message):
        if cancel.is_set():
            raise _Cancelled()
        events.put(("progress", {"agent": "pm", "done": done, "total": total, "message": message}))

    def worker():
        try:
            outcome["value"] = fn(progress)
        except BaseException as exc:  # noqa: BLE001 - re-raised in the caller
            outcome["error"] = exc
        finally:
            events.put(("end", None))

    thread = threading.Thread(target=worker, daemon=True)
    thread.start()
    while True:
        kind, payload = events.get()
        if kind == "end":
            break
        yield kind, payload
    thread.join()
    if "error" in outcome:
        raise outcome["error"]
    return outcome["value"]


def _run_live(brief: dict) -> Iterator[tuple[str, Any]]:
    from agents.project_manager import build_digest, build_skeleton
    from services.blueprint import build_plan

    t0 = time.time()
    spec = normalize_brief(brief)
    cancel = threading.Event()
    try:
        yield "architect_start", None
        arch = yield from _stream(lambda _p: _call_architect(spec), cancel)
        yield "architect_done", arch

        yield "handoff", None

        # The skeleton is deterministic, so the task count is known up front.
        skeleton = build_skeleton(build_digest(arch["markdown"]), spec["team_size"], spec["duration_weeks"])
        n_tasks = sum(len(w["slots"]) for w in skeleton)
        yield "pm_start", {"tasks": n_tasks, "weeks": spec["duration_weeks"]}
        pm = yield from _stream(lambda p: _call_project_manager(arch, spec, p), cancel)
        yield "pm_done", {"tasks": n_tasks, "weeks": spec["duration_weeks"]}

        plan = build_plan(spec, arch["markdown"], pm, [])
        issues = _call_validation(plan)
        plan["validation"]["issues"] = issues
        plan["validation"]["success"] = not issues
        yield "done", {"plan": plan, "issues": issues, "elapsed": time.time() - t0}
    except PipelineError:
        raise
    except _Cancelled:
        return
    except Exception as exc:
        raise PipelineError(f"Unexpected error during generation: {exc}") from exc
    finally:
        cancel.set()


def _run_demo(brief: dict) -> Iterator[tuple[str, Any]]:
    """Orbit replay for UI development only (NEXORA_BACKEND=demo)."""
    t0 = time.time()
    yield "architect_start", None
    time.sleep(1.6)
    yield "architect_done", {}
    yield "handoff", None
    time.sleep(1.2)
    yield "pm_start", None
    time.sleep(1.8)
    yield "pm_done", {}
    plan = copy.deepcopy(data.ORBIT_PLAN)
    if brief["title"].strip() and brief["title"] != plan["title"]:
        plan["title"] = brief["title"]
        plan["snapshot"] = False
        for m in plan["modules"]:
            m["done"] = 0
    plan["source"] = "demo"
    yield "done", {"plan": plan, "issues": [], "elapsed": time.time() - t0}


def run_pipeline(brief: dict) -> Iterator[tuple[str, Any]]:
    """Yield ``(event, payload)`` tuples the AI-workspace page animates."""
    if _live_available():
        yield from _run_live(brief)
    else:
        yield from _run_demo(brief)
