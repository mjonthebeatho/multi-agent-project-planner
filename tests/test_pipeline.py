"""
Offline tests for the backend agents. No Ollama and no model are needed: the
LLM is replaced by ``FakeLLM`` (see conftest.py).

They prove structure, parsing, assignment and validation logic. They do NOT
prove how well a real model writes tasks - that needs a real run.

Run:  python -m pytest
"""

import itertools
import random
import re

import pytest

from agents.project_manager import build_digest, plan_phases
from services.parsing import (
    PLAN_SECTIONS, extract_timeline, parse_timeline, split_sections,
)
from services.planner import generate_blueprint, validate_blueprint
from tests.samples import ARCH_ALT, ARCH_TABLE

IDEA = "A student project for managing things"
TEAMS = [1, 2, 3, 4, 5, 7, 12, 20]
DURS = [1, 2, 3, 4, 5, 6, 8, 12, 26, 52]


# ---------------- digest ----------------

def test_digest_table_architecture():
    d = build_digest(ARCH_TABLE)
    assert d["entities"] == ["Users", "Tasks", "Projects"]
    assert len(d["endpoints"]) == 5
    assert d["modules"] == ["User Module", "Task Module", "Project Module"]
    assert "Frontend: React" in d["stack"]
    assert d["features"][0].startswith("register")
    assert d["auth"]


def test_digest_alternative_architecture_style():
    d = build_digest(ARCH_ALT)
    assert d["modules"] == ["Post Manager", "Comment Manager"]
    assert "Express.js" in d["stack"]
    assert len(d["endpoints"]) == 3
    assert d["entities"] == ["Posts", "Comments"]


# ---------------- phases ----------------

@pytest.mark.parametrize("n", range(1, 60))
def test_phases_cover_every_week(n):
    weeks = [w for p in plan_phases(n) for w in p["weeks"]]
    assert weeks == list(range(1, n + 1))


# ---------------- full matrix ----------------

def _matrix():
    cases = []
    for mode, arch in itertools.product(["good", "garbage", "sloppy"], ["table", "alt"]):
        combos = [(t, w) for t in TEAMS for w in DURS]
        if mode != "good":
            random.seed(1)
            combos = random.sample(combos, 14)
        cases += [(mode, arch, t, w) for t, w in combos]
    return cases


@pytest.mark.parametrize("mode,arch,team,weeks", _matrix())
def test_generation_matrix(fake_llm, mode, arch, team, weeks):
    fake_llm.mode = mode
    fake_llm.architecture = ARCH_TABLE if arch == "table" else ARCH_ALT

    r = generate_blueprint(IDEA, team, weeks, "Beginner")

    assert r["success"], r["warnings"][:3]
    if mode == "good":
        assert not r["repairs"]
    else:
        assert r["repairs"], "fallbacks must be reported, never silent"

    plan = r["project_plan"]
    parsed = parse_timeline(extract_timeline(plan))
    assert [w["week"] for w in parsed] == list(range(1, weeks + 1))
    assert set().union(*[w["members"] for w in parsed]) == set(range(1, team + 1))
    assert all(len(w["tasks"]) >= 3 for w in parsed)
    assert all(w["outcome"] for w in parsed)
    assert team >= 9 or ("Redis" not in plan and "Member 9" not in plan)
    assert len(split_sections(plan, PLAN_SECTIONS)) == 8


# ---------------- model unavailable ----------------

def test_architect_down_reports_error(fake_llm):
    fake_llm.mode = "down"
    r = generate_blueprint(IDEA, 3, 4, "Beginner")
    assert not r["success"]
    assert r["error"].startswith("Architect Agent Error")


def test_project_manager_down_reports_error(fake_llm):
    fake_llm.pm_down = True
    r = generate_blueprint(IDEA, 3, 4, "Beginner")
    assert not r["success"]
    assert "Project Manager Agent Error" in r["error"]


# ---------------- validator ----------------

@pytest.fixture
def good(fake_llm):
    r = generate_blueprint(IDEA, 4, 6, "Beginner")
    return r["architecture"], r["project_plan"]


def test_baseline_passes(good):
    arch, plan = good
    assert validate_blueprint(arch, plan, 4, 6) == []


def test_validator_catches_missing_member(good):
    arch, plan = good
    assert any("Member 5" in x for x in validate_blueprint(arch, plan, 5, 6))


def test_validator_catches_missing_week(good):
    arch, plan = good
    assert any("Week 7" in x or "weeks 7" in x for x in validate_blueprint(arch, plan, 4, 7))


def test_validator_catches_extra_member(good):
    arch, plan = good
    assert any("Unavailable" in x for x in validate_blueprint(arch, plan, 3, 6))


def test_validator_catches_invented_member(good):
    arch, plan = good
    bad = plan.replace("Member 2", "Member 9", 1)
    assert any("Unavailable" in x for x in validate_blueprint(arch, bad, 4, 6))


def test_validator_catches_foreign_technology(good):
    arch, plan = good
    w = validate_blueprint(arch, plan + "\nWe will also use Django and Kafka.\n", 4, 6)
    assert any("Django" in x and "Kafka" in x for x in w)


def test_verbs_are_not_technologies(good):
    arch, plan = good
    ok = plan + "\nThe team should react to feedback and express concerns early.\n"
    assert validate_blueprint(arch, ok, 4, 6) == []


def test_validator_catches_missing_outcome(good):
    arch, plan = good
    bad = re.sub(r"\*\*Expected Outcome:\*\*[^\n]*", "", plan, count=1)
    assert any("no expected outcome" in x for x in validate_blueprint(arch, bad, 4, 6))


def test_validator_catches_missing_section(good):
    arch, plan = good
    bad = plan.replace("# 7. Project Risks and Solutions", "")
    assert any("Risks" in x for x in validate_blueprint(arch, bad, 4, 6))


def test_heading_variants_still_parse(good):
    _, plan = good
    variant = (plan.replace("# 3. Weekly Timeline", "**3. Weekly Timeline (Weeks 1-6)**")
                   .replace("### Week", "**Week").replace(": Setup", " - Setup"))
    assert len(parse_timeline(extract_timeline(variant))) == 6
