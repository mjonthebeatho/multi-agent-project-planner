
# nexora/auth.py

import os
import sqlite3
from contextlib import closing
import hashlib
import re
import secrets
from pathlib import Path

# The database lives next to this file unless NEXORA_DB_PATH points elsewhere
# (the automated tests use that to stay away from real user data).
DB_PATH = Path(os.environ.get("NEXORA_DB_PATH") or Path(__file__).resolve().parent / "nexora_users.db")


_EMAIL_RE = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")


def is_valid_email(email):
    return bool(_EMAIL_RE.fullmatch((email or "").strip()))


def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def initialize_database():
    with get_connection() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                email TEXT UNIQUE NOT NULL,
                salt TEXT NOT NULL,
                password_hash TEXT NOT NULL
            )
        """)


def hash_password(password, salt=None):
    if salt is None:
        salt = secrets.token_hex(16)

    password_hash = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        bytes.fromhex(salt),
        600000
    ).hex()

    return salt, password_hash


def verify_password(password, salt, stored_hash):
    _, calculated_hash = hash_password(password, salt)

    return secrets.compare_digest(
        calculated_hash,
        stored_hash
    )


def register_user(name, email, password):
    initialize_database()

    email = email.strip().lower()
    name = name.strip()

    if not name or not email or not password:
        return False, "All fields are required."

    if not is_valid_email(email):
        return False, "Enter a valid email address."

    if len(password) < 8:
        return False, "Password must contain at least 8 characters."

    salt, password_hash = hash_password(password)

    try:
        with get_connection() as conn:
            conn.execute("""
                INSERT INTO users (name, email, salt, password_hash)
                VALUES (?, ?, ?, ?)
            """, (name, email, salt, password_hash))

        return True, "Account created successfully!"

    except sqlite3.IntegrityError:
        return False, "This email is already registered."


def authenticate_user(email, password):
    initialize_database()

    email = email.strip().lower()

    with get_connection() as conn:
        user = conn.execute("""
            SELECT * FROM users WHERE email = ?
        """, (email,)).fetchone()

    if user is None:
        return None

    if not verify_password(
        password,
        user["salt"],
        user["password_hash"]
    ):
        return None

    return {
        "id": user["id"],
        "name": user["name"],
        "email": user["email"]
    }


def get_user(user_id):
    """The stored user record (id, name, email) or None. Never returns the password data."""
    with closing(get_connection()) as conn:
        row = conn.execute(
            "SELECT id, name, email FROM users WHERE id = ?", (user_id,)
        ).fetchone()
    return dict(row) if row else None


def update_profile(user_id, name, email):
    name = (name or "").strip()
    email = (email or "").strip().lower()

    if not name or not email:
        return False, "Name and email are required."

    if not is_valid_email(email):
        return False, "Enter a valid email address."

    try:
        with closing(get_connection()) as conn:
            with conn:
                cur = conn.execute("""
                    UPDATE users
                    SET name = ?, email = ?
                    WHERE id = ?
                """, (name, email, user_id))

        if cur.rowcount == 0:
            return False, "Account not found."

        return True, "Profile updated successfully!"

    except sqlite3.IntegrityError:
        return False, "This email is already used by another account."


def change_password(user_id, old_password, new_password):
    if len(new_password) < 8:
        return False, "New password must contain at least 8 characters."

    with get_connection() as conn:
        user = conn.execute("""
            SELECT * FROM users WHERE id = ?
        """, (user_id,)).fetchone()

        if user is None:
            return False, "Account not found."

        if not verify_password(
            old_password,
            user["salt"],
            user["password_hash"]
        ):
            return False, "Current password is incorrect."

        salt, password_hash = hash_password(new_password)

        conn.execute("""
            UPDATE users
            SET salt = ?, password_hash = ?
            WHERE id = ?
        """, (salt, password_hash, user_id))

    return True, "Password changed successfully!"


initialize_database()
