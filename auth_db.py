"""SQLite authentication and task-history persistence for RambleToDo."""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import secrets
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

DB_PATH = Path(
    os.getenv("RAMBLETODO_DB_PATH")
    or (Path(__file__).resolve().parent / "rambletodo.db")
)

_PBKDF2_ITERATIONS = 200_000


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _normalize_email(email: str) -> str:
    return email.strip().lower()


@contextmanager
def _get_conn() -> Iterator[sqlite3.Connection]:
    conn = sqlite3.connect(DB_PATH, timeout=10.0, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db() -> None:
    """Create tables and indexes if they do not exist."""
    with _get_conn() as conn:
        conn.execute("PRAGMA journal_mode = WAL;")
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                email TEXT NOT NULL UNIQUE COLLATE NOCASE,
                password_hash TEXT,
                auth_provider TEXT NOT NULL DEFAULT 'local'
                    CHECK (auth_provider IN ('local', 'google')),
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS plans (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                transcript TEXT NOT NULL,
                plan_json TEXT NOT NULL,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS plan_tasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                plan_id INTEGER NOT NULL REFERENCES plans(id) ON DELETE CASCADE,
                user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                task_index INTEGER NOT NULL,
                title TEXT NOT NULL,
                difficulty TEXT NOT NULL,
                estimated_minutes INTEGER NOT NULL DEFAULT 0,
                substeps_state_json TEXT NOT NULL DEFAULT '[]',
                is_completed INTEGER NOT NULL DEFAULT 0 CHECK (is_completed IN (0, 1)),
                completed_at TEXT,
                UNIQUE (plan_id, task_index)
            );

            CREATE INDEX IF NOT EXISTS idx_plans_user_created
                ON plans (user_id, created_at DESC);

            CREATE INDEX IF NOT EXISTS idx_plan_tasks_plan_idx
                ON plan_tasks (plan_id, task_index);
            """
        )


# ---------------------------------------------------------------------------
# Password Hashing & User Auth
# ---------------------------------------------------------------------------

def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    dk = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt,
        _PBKDF2_ITERATIONS,
    )
    return f"pbkdf2_sha256${_PBKDF2_ITERATIONS}${salt.hex()}${dk.hex()}"


def verify_password(password: str, stored_hash: str | None) -> bool:
    if not stored_hash:
        return False
    try:
        algo, iter_str, salt_hex, dk_hex = stored_hash.split("$", 3)
        if algo != "pbkdf2_sha256":
            return False
        iterations = int(iter_str)
        salt = bytes.fromhex(salt_hex)
        expected = bytes.fromhex(dk_hex)
    except (ValueError, TypeError):
        return False

    actual = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt,
        iterations,
    )
    return hmac.compare_digest(actual, expected)


def _row_to_user(row: sqlite3.Row | None) -> dict[str, Any] | None:
    if row is None:
        return None
    return {
        "id": row["id"],
        "name": row["name"],
        "email": row["email"],
        "auth_provider": row["auth_provider"],
        "created_at": row["created_at"],
    }


def create_local_user(name: str, email: str, password: str) -> dict[str, Any]:
    clean_name = name.strip()
    clean_email = _normalize_email(email)
    if not clean_name:
        raise ValueError("Name is required.")
    if "@" not in clean_email or "." not in clean_email.split("@")[-1]:
        raise ValueError("Please enter a valid email address.")
    if len(password) < 8:
        raise ValueError("Password must be at least 8 characters.")

    pw_hash = hash_password(password)
    created_at = _utc_now_iso()

    try:
        with _get_conn() as conn:
            cur = conn.execute(
                """
                INSERT INTO users (name, email, password_hash, auth_provider, created_at)
                VALUES (?, ?, ?, 'local', ?)
                """,
                (clean_name, clean_email, pw_hash, created_at),
            )
            row = conn.execute(
                "SELECT id, name, email, auth_provider, created_at FROM users WHERE id = ?",
                (cur.lastrowid,),
            ).fetchone()
    except sqlite3.IntegrityError as exc:
        raise ValueError("An account with this email already exists.") from exc

    user = _row_to_user(row)
    assert user is not None
    return user


def authenticate_local_user(email: str, password: str) -> tuple[dict[str, Any] | None, str | None]:
    clean_email = _normalize_email(email)
    with _get_conn() as conn:
        row = conn.execute(
            """
            SELECT id, name, email, password_hash, auth_provider, created_at
            FROM users
            WHERE email = ?
            """,
            (clean_email,),
        ).fetchone()

    if row is None:
        return None, "Invalid email or password."
    if row["auth_provider"] == "google" and not row["password_hash"]:
        return None, "This email uses Google Sign-In. Click 'Continue with Google'."
    if not verify_password(password, row["password_hash"]):
        return None, "Invalid email or password."

    return _row_to_user(row), None


def upsert_google_user(name: str, email: str) -> dict[str, Any]:
    clean_email = _normalize_email(email)
    clean_name = (name or clean_email.split("@")[0]).strip()
    created_at = _utc_now_iso()

    with _get_conn() as conn:
        existing = conn.execute(
            "SELECT id, name, email, auth_provider, created_at FROM users WHERE email = ?",
            (clean_email,),
        ).fetchone()
        if existing is not None:
            user = _row_to_user(existing)
            assert user is not None
            return user

        cur = conn.execute(
            """
            INSERT INTO users (name, email, password_hash, auth_provider, created_at)
            VALUES (?, ?, NULL, 'google', ?)
            """,
            (clean_name, clean_email, created_at),
        )
        row = conn.execute(
            "SELECT id, name, email, auth_provider, created_at FROM users WHERE id = ?",
            (cur.lastrowid,),
        ).fetchone()

    user = _row_to_user(row)
    assert user is not None
    return user


# ---------------------------------------------------------------------------
# Plans & Task History Logic
# ---------------------------------------------------------------------------

def _extract_tasks_from_plan(plan: dict[str, Any]) -> list[dict[str, Any]]:
    """Normalize plan JSON into an ordered task list (index 0 = #1 task)."""
    if isinstance(plan.get("tasks"), list):
        return [t for t in plan["tasks"] if isinstance(t, dict)]

    tasks: list[dict[str, Any]] = []
    top = (
        plan.get("priority_task")
        or plan.get("top_task")
        or plan.get("primary_task")
        or plan.get("focus_task")
    )
    if isinstance(top, dict):
        tasks.append(top)

    up_next = (
        plan.get("remaining")
        or plan.get("remaining_tasks")
        or plan.get("up_next")
        or plan.get("other_tasks")
        or []
    )
    if isinstance(up_next, list):
        tasks.extend(t for t in up_next if isinstance(t, dict))
    return tasks

def save_plan(user_id: int, transcript: str, plan: dict[str, Any]) -> int:
    """Persist a generated plan and initialize its plan_tasks rows atomically."""
    created_at = _utc_now_iso()
    plan_json = json.dumps(plan, ensure_ascii=False)
    tasks = _extract_tasks_from_plan(plan)

    with _get_conn() as conn:
        cur = conn.execute(
            """
            INSERT INTO plans (user_id, transcript, plan_json, created_at)
            VALUES (?, ?, ?, ?)
            """,
            (user_id, transcript.strip(), plan_json, created_at),
        )
        plan_id = int(cur.lastrowid)

        for idx, task in enumerate(tasks):
            sub_steps = task.get("sub_steps") or []
            substeps_state = [False] * len(sub_steps)
            try:
                est_mins = int(task.get("estimated_minutes") or 0)
            except (TypeError, ValueError):
                est_mins = 0

            conn.execute(
                """
                INSERT INTO plan_tasks (
                    plan_id, user_id, task_index, title, difficulty,
                    estimated_minutes, substeps_state_json, is_completed, completed_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, 0, NULL)
                """,
                (
                    plan_id,
                    user_id,
                    idx,
                    str(task.get("title") or f"Task {idx + 1}"),
                    str(task.get("difficulty") or "Medium"),
                    est_mins,
                    json.dumps(substeps_state),
                ),
            )

    return plan_id


def get_user_plans(user_id: int, limit: int = 20) -> list[dict[str, Any]]:
    """Return recent saved plans with completion counts for sidebar history."""
    with _get_conn() as conn:
        rows = conn.execute(
            """
            SELECT
                p.id,
                p.transcript,
                p.created_at,
                COUNT(pt.id) AS total_tasks,
                COALESCE(SUM(pt.is_completed), 0) AS completed_tasks,
                MAX(CASE WHEN pt.task_index = 0 THEN pt.title END) AS top_task_title
            FROM plans p
            LEFT JOIN plan_tasks pt ON pt.plan_id = p.id
            WHERE p.user_id = ?
            GROUP BY p.id
            ORDER BY p.created_at DESC, p.id DESC
            LIMIT ?
            """,
            (user_id, limit),
        ).fetchall()

    return [dict(row) for row in rows]

def get_completed_tasks(user_id: int, limit: int = 30) -> list[dict[str, Any]]:
    """Return completed tasks across all past plans for a signed-in user."""
    with _get_conn() as conn:
        rows = conn.execute(
            """
            SELECT id, plan_id, title, difficulty, estimated_minutes, completed_at
            FROM plan_tasks
            WHERE user_id = ? AND is_completed = 1
            ORDER BY completed_at DESC, id DESC
            LIMIT ?
            """,
            (user_id, limit),
        ).fetchall()
    return [dict(row) for row in rows]


def get_plan_with_tasks(plan_id: int, user_id: int) -> dict[str, Any] | None:
    """Load a full saved plan and its ordered plan_tasks rows."""
    with _get_conn() as conn:
        plan_row = conn.execute(
            """
            SELECT id, user_id, transcript, plan_json, created_at
            FROM plans
            WHERE id = ? AND user_id = ?
            """,
            (plan_id, user_id),
        ).fetchone()
        if plan_row is None:
            return None

        task_rows = conn.execute(
            """
            SELECT id, plan_id, user_id, task_index, title, difficulty,
                   estimated_minutes, substeps_state_json, is_completed, completed_at
            FROM plan_tasks
            WHERE plan_id = ? AND user_id = ?
            ORDER BY task_index ASC
            """,
            (plan_id, user_id),
        ).fetchall()

    tasks = []
    for row in task_rows:
        item = dict(row)
        item["substeps_state"] = json.loads(item["substeps_state_json"])
        item["is_completed"] = bool(item["is_completed"])
        tasks.append(item)

    return {
        "id": plan_row["id"],
        "user_id": plan_row["user_id"],
        "transcript": plan_row["transcript"],
        "plan": json.loads(plan_row["plan_json"]),
        "created_at": plan_row["created_at"],
        "tasks": tasks,
    }


def update_task_progress(
    task_row_id: int,
    user_id: int,
    substeps_state: list[bool],
    is_completed: bool | None = None,
) -> bool:
    """Update a task's sub-step checkboxes and completion status."""
    clean_state = [bool(v) for v in substeps_state]
    if is_completed is None:
        done = len(clean_state) > 0 and all(clean_state)
    else:
        done = bool(is_completed)

    completed_at = _utc_now_iso() if done else None

    with _get_conn() as conn:
        cur = conn.execute(
            """
            UPDATE plan_tasks
            SET substeps_state_json = ?,
                is_completed = ?,
                completed_at = CASE
                    WHEN ? = 1 THEN COALESCE(completed_at, ?)
                    ELSE NULL
                END
            WHERE id = ? AND user_id = ?
            """,
            (
                json.dumps(clean_state),
                1 if done else 0,
                1 if done else 0,
                completed_at,
                task_row_id,
                user_id,
            ),
        )
        return cur.rowcount > 0


def update_task_substeps_definition(
    plan_id: int,
    user_id: int,
    task_index: int,
    updated_plan: dict[str, Any],
    new_substeps_count: int,
) -> None:
    """Sync DB when 'Break this down further' replaces a task's sub_steps."""
    new_state = [False] * max(0, new_substeps_count)
    with _get_conn() as conn:
        conn.execute(
            "UPDATE plans SET plan_json = ? WHERE id = ? AND user_id = ?",
            (json.dumps(updated_plan, ensure_ascii=False), plan_id, user_id),
        )
        conn.execute(
            """
            UPDATE plan_tasks
            SET substeps_state_json = ?, is_completed = 0, completed_at = NULL
            WHERE plan_id = ? AND user_id = ? AND task_index = ?
            """,
            (json.dumps(new_state), plan_id, user_id, task_index),
        )


def delete_plan(plan_id: int, user_id: int) -> bool:
    """Delete a saved plan (cascades to plan_tasks)."""
    with _get_conn() as conn:
        cur = conn.execute(
            "DELETE FROM plans WHERE id = ? AND user_id = ?",
            (plan_id, user_id),
        )
        return cur.rowcount > 0