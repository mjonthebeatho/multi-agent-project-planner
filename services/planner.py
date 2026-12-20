import re

from agents.architect import generate_architecture
from agents.project_manager import generate_project_plan
from services.parsing import (
    ARCHITECT_SECTIONS,
    PLAN_SECTIONS,
    allowed_technologies,
    extract_timeline,
    find_technologies,
    missing_sections,
    normalize_task,
    parse_timeline,
)


# --------------------------------------------------
# VALIDATION (read-only: it never edits the plan)
# --------------------------------------------------

def _pretty(key: str) -> str:
    return key.title()


def validate_blueprint(
    architecture: str,
    project_plan: str,
    team_size: int,
    duration_weeks: int
) -> list:
    """Return a list of genuine problems. An empty list means it passed."""

    warnings = []

    if not architecture or architecture.startswith("Architect Agent Error:"):
        return ["Architect failed to generate an architecture."]

    if not project_plan or project_plan.startswith(
        "Project Manager Agent Error:"
    ):
        return ["Project Manager failed to generate a project plan."]

    # Required sections.

    for key in missing_sections(architecture, ARCHITECT_SECTIONS):
        warnings.append(f"Architect output is missing: {_pretty(key)}.")

    for key in missing_sections(project_plan, PLAN_SECTIONS):
        warnings.append(
            f"Project Manager output is missing: {_pretty(key)}."
        )

    timeline = extract_timeline(project_plan)

    if not timeline:
        warnings.append("Could not identify the weekly timeline.")
        return warnings

    weeks = parse_timeline(timeline)
    detected = [week["week"] for week in weeks]
    expected = list(range(1, duration_weeks + 1))

    # Week count and order (one combined message, not four).

    if detected != expected:
        problems = []
        missing = sorted(set(expected) - set(detected))
        extra = sorted(set(detected) - set(expected))
        duplicated = sorted({w for w in detected if detected.count(w) > 1})

        if missing:
            problems.append("missing weeks " + ", ".join(map(str, missing)))
        if extra:
            problems.append(
                "weeks beyond the deadline " + ", ".join(map(str, extra))
            )
        if duplicated:
            problems.append(
                "duplicate weeks " + ", ".join(map(str, duplicated))
            )
        if not problems:
            problems.append("weeks are out of order")

        warnings.append(
            f"Timeline should contain Week 1 to Week {duration_weeks} "
            f"exactly once, in order: " + "; ".join(problems) + "."
        )

    # Weekly content.

    assigned_members = set()
    seen_tasks = {}

    for week in weeks:
        number = week["week"]

        if not week["tasks"]:
            warnings.append(f"Week {number} has no tasks.")

        if not week["outcome"]:
            warnings.append(f"Week {number} has no expected outcome.")

        if not week["members"]:
            warnings.append(f"Week {number} has no member assignment.")

        assigned_members |= week["members"]

        for task in week["tasks"]:
            key = normalize_task(task)
            if key and key in seen_tasks and seen_tasks[key] != number:
                warnings.append(
                    f"Task repeated in Week {seen_tasks[key]} and "
                    f"Week {number}: \"{task[:60]}\"."
                )
            seen_tasks.setdefault(key, number)

    # Team members.

    mentioned = {
        int(n) for n in re.findall(
            r"\bMember\s+(\d+)\b", project_plan, re.IGNORECASE
        )
    }
    invalid = sorted(m for m in mentioned if m < 1 or m > team_size)

    if invalid:
        warnings.append(
            "Unavailable team members assigned: "
            + ", ".join(map(str, invalid)) + "."
        )

    for member in range(1, team_size + 1):
        if member not in assigned_members:
            warnings.append(
                f"Member {member} has no assignment in the weekly timeline."
            )

    # Testing near the end.

    if weeks:
        tail = [
            w for w in weeks
            if w["week"] > duration_weeks - max(1, duration_weeks // 4)
        ]
        if not any(
            re.search(r"\btest", " ".join(w["tasks"]), re.IGNORECASE)
            for w in tail
        ):
            warnings.append(
                "No testing work is scheduled in the final weeks."
            )

    # Technology consistency.

    unexpected = sorted(
        find_technologies(project_plan) - allowed_technologies(architecture)
    )

    if unexpected:
        warnings.append(
            "Project Manager mentions technologies the Architect did not "
            "select: " + ", ".join(unexpected) + "."
        )

    return warnings


# --------------------------------------------------
# MAIN BLUEPRINT GENERATOR
# --------------------------------------------------

def generate_blueprint(
    idea: str,
    team_size: int,
    duration_weeks: int,
    skill_level: str,
    progress=None
) -> dict:
    """
    Run both agents and validate the result.

    progress(done, total, message) is optional and is used by the UI.
    The result contains "repairs": every place where a model answer was
    replaced by a derived fallback.
    """

    def report(done, total, message):
        if progress:
            progress(done, total, message)

    # STEP 1: Architecture.

    print("\n[1/3] Software Architect is working...")
    report(0, 1, "Software Architect is designing the system")

    architecture = generate_architecture(
        idea=idea,
        team_size=team_size,
        duration_weeks=duration_weeks,
        skill_level=skill_level
    )

    if not architecture or architecture.startswith("Architect Agent Error:"):
        return {
            "success": False,
            "error": architecture or "Architect returned empty output.",
            "architecture": architecture or "",
            "project_plan": "",
            "warnings": [],
            "repairs": []
        }

    # STEP 2: Roadmap.

    print("\n[2/3] Project Manager is creating the roadmap...")

    repairs = []

    def pm_progress(done, total, message):
        report(done, total, message)

    project_plan = generate_project_plan(
        idea=idea,
        architecture=architecture,
        team_size=team_size,
        duration_weeks=duration_weeks,
        skill_level=skill_level,
        progress=pm_progress,
        repairs=repairs
    )

    if not project_plan or project_plan.startswith(
        "Project Manager Agent Error:"
    ):
        return {
            "success": False,
            "error": project_plan or "Project Manager returned empty output.",
            "architecture": architecture,
            "project_plan": project_plan or "",
            "warnings": [],
            "repairs": repairs
        }

    # STEP 3: Validation only. The plan is never edited here.

    print("\n[3/3] Validating project blueprint...")

    warnings = validate_blueprint(
        architecture=architecture,
        project_plan=project_plan,
        team_size=team_size,
        duration_weeks=duration_weeks
    )

    success = len(warnings) == 0

    if success:
        print("\nBlueprint passed all validation checks.")
    else:
        print("\nBlueprint needs review:")
        for warning in warnings:
            print("-", warning)

    if repairs:
        print(f"\n{len(repairs)} model answer(s) replaced by fallbacks.")

    return {
        "success": success,
        "architecture": architecture,
        "project_plan": project_plan,
        "warnings": warnings,
        "repairs": repairs
    }
