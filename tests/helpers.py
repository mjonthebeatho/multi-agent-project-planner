"""Builds real generated plans offline (fake LLM) for the storage / progress tests."""

from datetime import date

from nexora import backend
from tests.samples import ARCH_NESTED

BRIEF = {"title": "Orbit", "description": "Build a searchable knowledge hub for remote teams.",
         "project_type": "Web application", "team_size": 4, "duration_weeks": 6, "skill_level": "Beginner"}

START = date(2026, 12, 14)  # a Monday


def make_plan(fake_llm, **overrides):
    fake_llm.architecture = ARCH_NESTED
    brief = {**BRIEF, **overrides}
    done = [p for e, p in backend.run_pipeline(brief) if e == "done"][0]
    return brief, done["plan"]
