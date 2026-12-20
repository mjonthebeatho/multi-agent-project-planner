"""The frontend adapter: event order, data hand-off, errors, no demo substitution."""

import pytest

from nexora import backend
from tests.samples import ARCH_NESTED, ARCH_TABLE

BRIEF = {"title": "Orbit — Hub", "description": "Build a searchable knowledge hub for remote teams.",
         "project_type": "Web application", "team_size": 4, "duration_weeks": 6, "skill_level": "Beginner"}


def run(brief=BRIEF):
    return list(backend.run_pipeline(brief))


def test_events_in_order(fake_llm):
    names = [e for e, _ in run()]
    collapsed = [n for i, n in enumerate(names) if i == 0 or n != names[i - 1]]
    assert collapsed == ["architect_start", "architect_done", "handoff", "pm_start",
                         "progress", "pm_done", "done"]


def test_architect_receives_project_details(fake_llm, monkeypatch):
    seen = {}
    import agents.architect as arch

    original = arch.generate_architecture

    def spy(idea, team_size, duration_weeks, skill_level):
        seen.update(idea=idea, team=team_size, weeks=duration_weeks, skill=skill_level)
        return original(idea, team_size, duration_weeks, skill_level)

    monkeypatch.setattr(arch, "generate_architecture", spy)
    run({**BRIEF, "team_size": 5, "duration_weeks": 9, "skill_level": "Advanced"})
    assert "Orbit" in seen["idea"] and "knowledge hub" in seen["idea"] and "Web application" in seen["idea"]
    assert (seen["team"], seen["weeks"], seen["skill"]) == (5, 9, "Advanced")


def test_project_manager_receives_the_architects_actual_output(fake_llm, monkeypatch):
    fake_llm.architecture = ARCH_NESTED
    import agents.project_manager as pm

    captured = {}
    original = pm.build_project_plan

    def spy(idea, architecture, **kw):
        captured["architecture"] = architecture
        return original(idea, architecture, **kw)

    monkeypatch.setattr(pm, "build_project_plan", spy)
    plan = run()[-1][1]["plan"]
    assert captured["architecture"] == ARCH_NESTED
    # tasks are built from the Architect's own entities / modules
    text = " ".join(t["text"] for w in plan["weekly"] for t in w["tasks"])
    assert "Articles" in text and "Identity Module" in text


def test_validation_runs_on_the_generated_blueprint(fake_llm, monkeypatch):
    import services.planner as planner
    calls = []
    original = planner.validate_blueprint
    monkeypatch.setattr(planner, "validate_blueprint", lambda **kw: calls.append(kw) or original(**kw))
    plan = run()[-1][1]["plan"]
    assert len(calls) == 1
    assert calls[0]["architecture"] == plan["markdown"]["architecture"]
    assert calls[0]["project_plan"] == plan["markdown"]["project_plan"]
    assert (calls[0]["team_size"], calls[0]["duration_weeks"]) == (4, 6)


def test_done_payload_shape(fake_llm):
    done = run()[-1][1]
    assert set(done) == {"plan", "issues", "elapsed"} and done["issues"] == []
    assert done["plan"]["validation"]["success"] is True


def test_progress_reaches_completion(fake_llm):
    prog = [p for e, p in run() if e == "progress"]
    assert prog[0]["done"] == 0 and prog[-1]["done"] == prog[-1]["total"]
    assert any("week 3 of 6" in p["message"] for p in prog)


def test_validation_issues_are_returned_not_hidden(fake_llm):
    fake_llm.architecture = ARCH_TABLE.replace("# 9. Security Design", "# 9. Other")
    done = run()[-1][1]
    assert done["issues"] and any("Security" in i for i in done["issues"])
    assert done["plan"]["validation"]["success"] is False


@pytest.mark.parametrize("which", ["architect_down", "pm_down", "mode_down"])
def test_failure_raises_and_never_returns_demo_data(fake_llm, which):
    if which == "mode_down":
        fake_llm.mode = "down"
    else:
        setattr(fake_llm, which, True)
    got = []
    with pytest.raises(backend.PipelineError) as err:
        for ev in backend.run_pipeline(BRIEF):
            got.append(ev)
    assert "done" not in [e for e, _ in got]
    assert err.value.stage == ("project_manager" if which == "pm_down" else "architect")


def test_unreadable_architecture_is_an_error(fake_llm):
    fake_llm.architecture = "Sure, here is a project!"
    with pytest.raises(backend.PipelineError, match="could not be understood"):
        run()


@pytest.mark.parametrize("patch,message", [
    ({"title": " "}, "title"),
    ({"description": "short"}, "too short"),
    ({"description": "x" * 2001}, "too long"),
    ({"team_size": 0}, "Team size"),
    ({"team_size": "abc"}, "whole numbers"),
    ({"duration_weeks": 53}, "Duration"),
    ({"skill_level": "Wizard"}, "Skill level"),
])
def test_invalid_input_rejected_before_any_model_call(fake_llm, patch, message):
    with pytest.raises(backend.PipelineError, match=message):
        run({**BRIEF, **patch})
    assert fake_llm.calls == 0


def test_defaults_for_missing_team_fields(fake_llm):
    spec = backend.normalize_brief({"title": "T", "description": "A long enough description"})
    assert (spec["team_size"], spec["duration_weeks"], spec["skill_level"]) == (4, 6, "Intermediate")


def test_demo_mode_only_when_explicitly_requested(fake_llm, monkeypatch):
    monkeypatch.setattr(backend, "MODE", "auto")
    assert backend._live_available()
    monkeypatch.setattr(backend, "MODE", "demo")
    monkeypatch.setattr(backend.time, "sleep", lambda s: None)
    assert run()[-1][1]["plan"]["source"] == "demo"
    assert fake_llm.calls == 0
