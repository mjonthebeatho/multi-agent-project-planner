"""Architect parsing and plan assembly (no model, no Streamlit)."""

import pytest

from agents.project_manager import build_project_plan
from services.blueprint import (
    architecture_boxes, build_plan, parse_architecture, plan_to_markdown,
)
from tests.samples import ARCH_ALT, ARCH_NESTED, ARCH_TABLE

SPEC = {"title": "Orbit", "description": "A knowledge hub for teams", "project_type": "Web application",
        "team_size": 4, "duration_weeks": 6, "skill_level": "Beginner"}


def test_parse_table_architecture():
    p = parse_architecture(ARCH_TABLE)
    assert p["stack"] == [("Frontend", "React"), ("Backend", "Flask"),
                          ("Database", "SQLite"), ("Authentication", "JWT")]
    assert [e["entity"] for e in p["schema"]] == ["Users", "Tasks", "Projects"]
    assert p["schema"][0]["fields"] == "id · email · password_hash"
    assert [m["name"] for m in p["modules"]] == ["User Module", "Task Module", "Project Module"]
    assert len(p["endpoints"]) == 5
    assert len(p["functional"]) == 4


def test_parse_nested_field_bullets_and_style():
    p = parse_architecture(ARCH_NESTED)
    assert p["style"] == "Modular monolith"
    assert p["stack"][0] == ("Frontend", "React")  # "(JavaScript library)" removed
    articles = next(e for e in p["schema"] if e["entity"] == "Articles")
    assert articles["fields"] == "id · author_id · title · body"
    assert p["modules"][0]["description"].startswith("handles sign-up")


def test_parse_alternative_format_does_not_invent_fields():
    p = parse_architecture(ARCH_ALT)
    assert [e["entity"] for e in p["schema"]] == ["Posts", "Comments"]
    assert all(e["fields"] == "—" for e in p["schema"])  # unknown stays unknown
    assert p["stack"][1] == ("Backend", "Express.js on Node.js")


def test_architecture_boxes_at_most_six():
    assert len(architecture_boxes(parse_architecture(ARCH_TABLE))) == 6


def test_garbage_architecture_parses_to_empty_not_demo_data():
    p = parse_architecture("lorem ipsum")
    assert p["stack"] == [] and p["schema"] == [] and p["modules"] == []


@pytest.fixture
def plan(fake_llm):
    fake_llm.architecture = ARCH_NESTED
    pm = build_project_plan("Orbit idea text", ARCH_NESTED, 4, 6, "Beginner")
    return build_plan(SPEC, ARCH_NESTED, pm, [])


def test_plan_has_every_key_the_views_use(plan):
    from nexora import data
    for key in data.ORBIT_PLAN:
        assert key in plan, key
    for m in plan["modules"]:
        assert {"name", "summary", "start_week", "end_week", "tasks", "done"} <= set(m)
        assert len(m["summary"]) == 2


def test_plan_phases_tile_the_schedule(plan):
    weeks = [w for p in plan["phases"] for w in range(p["start_week"], p["end_week"] + 1)]
    assert weeks == list(range(1, plan["weeks"] + 1))
    assert sum(m["tasks"] for m in plan["modules"]) == sum(len(w["tasks"]) for w in plan["weekly"])


def test_every_member_gets_tasks_and_totals_match(plan):
    assert [t["member"] for t in plan["team"]] == [1, 2, 3, 4]
    assert all(t["task_count"] >= 1 for t in plan["team"])
    assert sum(t["task_count"] for t in plan["team"]) == sum(len(w["tasks"]) for w in plan["weekly"])
    for w in plan["weekly"]:
        assert {t["member"] for t in w["tasks"]} == set(w["members"])
        assert all(1 <= t["member"] <= 4 for t in w["tasks"])


def test_milestones_point_at_real_modules(plan):
    assert plan["milestones"][-1]["name"] == "Project launch"
    assert all(0 <= m["module_index"] < len(plan["modules"]) for m in plan["milestones"])


def test_plan_extras_present(plan):
    assert plan["dependencies"] and plan["deliverables"] and len(plan["risks"]) >= 3
    assert plan["requirements"]["functional"]
    assert plan["source"] == "live" and plan["snapshot"] is False


def test_schedule_builds_from_generated_plan(plan):
    from nexora import schedule
    s = schedule.build(plan)
    assert s["weeks"] == 6 and len(s["rows"]) == len(plan["modules"])
    assert s["total_tasks"] == sum(m["tasks"] for m in plan["modules"])


def test_fallbacks_are_flagged_in_the_plan(fake_llm):
    fake_llm.mode = "garbage"
    pm = build_project_plan("Orbit idea text", ARCH_TABLE, 3, 4, "Beginner")
    plan = build_plan({**SPEC, "team_size": 3, "duration_weeks": 4}, ARCH_TABLE, pm, [])
    v = plan["validation"]
    assert v["fallback_tasks"] == v["total_tasks"] > 0
    assert v["fallback_risks"] and v["repairs"] and v["notes"]
    assert all(t["source"] == "fallback" for w in plan["weekly"] for t in w["tasks"])


def test_markdown_download_includes_fallback_section(fake_llm):
    fake_llm.mode = "garbage"
    pm = build_project_plan("Orbit idea text", ARCH_TABLE, 3, 4, "Beginner")
    plan = build_plan({**SPEC, "team_size": 3, "duration_weeks": 4}, ARCH_TABLE, pm, ["something"])
    md = plan_to_markdown(plan)
    assert "## Fallbacks Used" in md and "## Validation Warnings" in md
    assert "# 3. Weekly Timeline" in md
