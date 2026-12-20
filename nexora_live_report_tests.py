"""Run five real NEXORA AI generation checks and save a CSV report.

Place this file in the NEXORA project root (next to app.py), make sure Ollama
is running and the configured model is available, then run:
    python nexora_live_report_tests.py

This uses the live backend, not demo mode. It does not read or modify the
SQLite database. Each run creates a fresh in-memory generation request.
"""
from __future__ import annotations

import csv
import os
import time
from pathlib import Path

# Force the actual multi-agent pipeline rather than the demo replay.
os.environ["NEXORA_BACKEND"] = "live"

from nexora.backend import PipelineError, run_pipeline  # noqa: E402

CASES = [
    {
        "title": "CampusConnect",
        "project_type": "Web application",
        "description": "A college platform where students can discover campus events, join clubs, receive announcements and manage registrations.",
    },
    {
        "title": "BookLoop",
        "project_type": "Web application",
        "description": "A student book exchange platform that lets users list used textbooks, search available books and arrange exchanges.",
    },
    {
        "title": "CareSlot",
        "project_type": "Web application",
        "description": "A clinic appointment system where patients can view doctors, book available slots and manage their appointments.",
    },
    {
        "title": "ExpenseWise",
        "project_type": "Web application",
        "description": "A personal expense tracker that records income and spending, groups transactions and displays monthly summaries.",
    },
    {
        "title": "FoodShare",
        "project_type": "Web application",
        "description": "A food donation platform connecting restaurants and volunteers with local charities to coordinate surplus food collection.",
    },
]

FIELDS = [
    "test_no", "project_title", "status", "elapsed_seconds", "validation_success",
    "validation_issue_count", "validation_issues", "total_tasks", "fallback_tasks",
    "fallback_outcomes", "fallback_risks", "repair_count", "repair_details",
    "architecture_characters", "project_plan_characters", "error",
]


def run_case(index: int, case: dict) -> dict:
    brief = {
        **case,
        "team_size": 3,
        "duration_weeks": 4,
        "skill_level": "Intermediate",
    }
    started = time.perf_counter()
    final = None
    try:
        for event, payload in run_pipeline(brief):
            if event == "done":
                final = payload
        if final is None:
            raise RuntimeError("Pipeline ended without a 'done' event.")

        plan = final["plan"]
        validation = plan.get("validation", {})
        repairs = validation.get("repairs", [])
        markdown = plan.get("markdown", {})
        return {
            "test_no": index,
            "project_title": case["title"],
            "status": "completed",
            "elapsed_seconds": round(final.get("elapsed", time.perf_counter() - started), 2),
            "validation_success": validation.get("success", False),
            "validation_issue_count": len(validation.get("issues", [])),
            "validation_issues": " | ".join(validation.get("issues", [])),
            "total_tasks": validation.get("total_tasks", 0),
            "fallback_tasks": validation.get("fallback_tasks", 0),
            "fallback_outcomes": validation.get("fallback_outcomes", 0),
            "fallback_risks": validation.get("fallback_risks", False),
            "repair_count": len(repairs),
            "repair_details": " | ".join(repairs),
            "architecture_characters": len(markdown.get("architecture", "")),
            "project_plan_characters": len(markdown.get("project_plan", "")),
            "error": "",
        }
    except (PipelineError, Exception) as exc:
        return {
            "test_no": index,
            "project_title": case["title"],
            "status": "failed",
            "elapsed_seconds": round(time.perf_counter() - started, 2),
            "validation_success": False,
            "validation_issue_count": "",
            "validation_issues": "",
            "total_tasks": "",
            "fallback_tasks": "",
            "fallback_outcomes": "",
            "fallback_risks": "",
            "repair_count": "",
            "repair_details": "",
            "architecture_characters": "",
            "project_plan_characters": "",
            "error": str(exc),
        }


def main() -> None:
    results = []
    print("NEXORA AI live report tests — Ollama must be running.\n")
    for i, case in enumerate(CASES, start=1):
        print(f"[{i}/{len(CASES)}] Generating: {case['title']} ...", flush=True)
        row = run_case(i, case)
        results.append(row)
        print(
            f"    {row['status']} | {row['elapsed_seconds']} sec | "
            f"validation={row['validation_success']} | "
            f"fallback tasks={row['fallback_tasks']} | repairs={row['repair_count']}",
            flush=True,
        )

    output = Path("nexora_live_report_results.csv")
    with output.open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(results)

    completed = sum(r["status"] == "completed" for r in results)
    print(f"\nCompleted: {completed}/{len(results)}")
    print(f"Results saved to: {output.resolve()}")
    print("Note: exact retry attempts are not exposed by the current application; repairs/fallbacks are recorded instead.")


if __name__ == "__main__":
    main()
