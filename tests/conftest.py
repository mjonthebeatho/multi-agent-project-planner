"""Shared fixtures: the ollama call is replaced by a controllable fake LLM."""

import os
import re
import sys
import tempfile
from pathlib import Path

import pytest

# Safety net: until a test asks for its own database, anything that imports the
# application uses a throw-away file - never the real nexora/nexora_users.db.
os.environ["NEXORA_DB_PATH"] = str(Path(tempfile.mkdtemp(prefix="nexora-tests-")) / "default.db")

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tests.samples import ARCH_TABLE  # noqa: E402


class FakeLLM:
    """Stands in for ``agents.llm.chat``.

    modes: good | garbage | sloppy | down
    ``architect_down`` / ``pm_down`` make only one agent fail.
    """

    def __init__(self):
        self.mode = "good"
        self.architecture = ARCH_TABLE
        self.architect_down = False
        self.pm_down = False
        self.calls = 0

    def __call__(self, system, user, num_predict, temperature=0.1):
        self.calls += 1
        is_architect = "SOFTWARE ARCHITECT" in system

        if self.mode == "down" or (is_architect and self.architect_down) \
                or (not is_architect and self.pm_down):
            raise ConnectionError("Ollama not running")

        if is_architect:
            return self.architecture

        if "listing risks" in system:
            if self.mode == "garbage":
                return "I think risks are many."
            return (
                "Risk 1: Scope grows beyond the deadline | Solution: Freeze the core scope early\n"
                "Risk 2: Components do not integrate | Solution: Agree the API contract first\n"
                "Risk 3: A member is unavailable | Solution: Share knowledge through pair work\n"
                "Risk 4: Bugs found late | Solution: Test every week"
            )

        focus = re.findall(r"^Task (\d+): (.+)$", user, re.M)
        if self.mode == "garbage":
            return "Sure! Here is a lovely plan ..."

        lines = []
        for number, text in focus:
            if self.mode == "sloppy" and int(number) % 2 == 0:
                lines.append(f"Task {number}: Use Redis and Member 9 to {text.lower()}")
            elif self.mode == "sloppy" and int(number) % 3 == 0:
                lines.append(f"Task {number}: ...")
            else:
                lines.append(f"Task {number}: {text}")
        lines.append("Outcome: ok" if self.mode == "sloppy" else
                     "Outcome: The completed work runs and can be demonstrated to the team.")
        return "\n".join(lines)


@pytest.fixture
def fake_llm(monkeypatch):
    from agents import llm

    fake = FakeLLM()
    monkeypatch.setattr(llm, "chat", fake)
    return fake


@pytest.fixture
def db(tmp_path, monkeypatch):
    """A fresh, empty database in a temp folder (never the real one)."""
    from nexora import auth, store

    monkeypatch.setattr(auth, "DB_PATH", tmp_path / "users.db")
    monkeypatch.setenv("NEXORA_DB_PATH", str(tmp_path / "users.db"))
    store._ready.clear()
    auth.initialize_database()
    yield tmp_path
    store._ready.clear()


@pytest.fixture
def users(db):
    """Two registered users: {'a': {...}, 'b': {...}} as returned by authenticate_user."""
    from nexora import auth

    auth.register_user("Priya Shah", "priya@example.com", "password-one")
    auth.register_user("Omar Khan", "omar@example.com", "password-two")
    return {"a": auth.authenticate_user("priya@example.com", "password-one"),
            "b": auth.authenticate_user("omar@example.com", "password-two")}
