"""The SQLite login system is untouched by the integration; prove it still works."""

import pytest

from nexora import auth


@pytest.fixture(autouse=True)
def temp_db(tmp_path, monkeypatch):
    monkeypatch.setattr(auth, "DB_PATH", tmp_path / "users.db")
    auth.initialize_database()


def test_register_and_login_roundtrip():
    assert auth.register_user("Ada", "Ada@Example.com", "correct horse")[0]
    user = auth.authenticate_user("ada@example.com", "correct horse")
    assert user and user["name"] == "Ada"
    assert auth.authenticate_user("ada@example.com", "wrong password") is None


def test_duplicate_and_invalid_registration_rejected():
    assert auth.register_user("Ada", "ada@example.com", "correct horse")[0]
    assert not auth.register_user("Ada", "ada@example.com", "correct horse")[0]
    assert not auth.register_user("Bob", "not-an-email", "correct horse")[0]
    assert not auth.register_user("Bob", "bob@example.com", "short")[0]


def test_profile_and_password_change():
    auth.register_user("Ada", "ada@example.com", "correct horse")
    uid = auth.authenticate_user("ada@example.com", "correct horse")["id"]
    assert auth.update_profile(uid, "Ada L", "ada@example.com")[0]
    assert auth.change_password(uid, "correct horse", "battery staple")[0]
    assert auth.authenticate_user("ada@example.com", "battery staple")
