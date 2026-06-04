from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterable
from contextlib import contextmanager
from datetime import date, datetime, timedelta
from importlib.resources import files
from pathlib import Path
from typing import Any

from .paths import DATA_DIR, DB_PATH


def _json(value: Any) -> str | None:
    if value is None:
        return None
    if isinstance(value, str):
        return value
    return json.dumps(value, separators=(",", ":"), ensure_ascii=True)


def _bool_int(value: Any, default: bool = False) -> int:
    if value is None:
        return int(default)
    return int(bool(value))


def row_to_dict(row: sqlite3.Row) -> dict[str, Any]:
    return {key: row[key] for key in row.keys()}


def rows_to_dicts(rows: Iterable[sqlite3.Row]) -> list[dict[str, Any]]:
    return [row_to_dict(row) for row in rows]


@contextmanager
def connect(db_path: Path = DB_PATH):
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def initialize_database(db_path: Path = DB_PATH) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    schema = files("home_workout").joinpath("schema.sql").read_text(encoding="utf-8")
    with connect(db_path) as conn:
        conn.executescript(schema)
        migrate_database(conn)
        conn.execute("INSERT OR IGNORE INTO profile (id) VALUES (1)")
        seed_equipment(conn)
        seed_exercises(conn)


def migrate_database(conn: sqlite3.Connection) -> None:
    equipment_columns = {
        row["name"]
        for row in conn.execute("PRAGMA table_info(equipment)").fetchall()
    }
    if "preference_score" not in equipment_columns:
        conn.execute("ALTER TABLE equipment ADD COLUMN preference_score INTEGER")
    if "preference_notes" not in equipment_columns:
        conn.execute("ALTER TABLE equipment ADD COLUMN preference_notes TEXT")

    workout_columns = {
        row["name"]
        for row in conn.execute("PRAGMA table_info(workouts)").fetchall()
    }
    if "perceived_difficulty" not in workout_columns:
        conn.execute("ALTER TABLE workouts ADD COLUMN perceived_difficulty TEXT")
    if "readiness" not in workout_columns:
        conn.execute("ALTER TABLE workouts ADD COLUMN readiness TEXT")
    if "preference_score" not in workout_columns:
        conn.execute("ALTER TABLE workouts ADD COLUMN preference_score INTEGER")
    if "feedback_notes" not in workout_columns:
        conn.execute("ALTER TABLE workouts ADD COLUMN feedback_notes TEXT")

    planned_columns = {
        row["name"]
        for row in conn.execute("PRAGMA table_info(planned_workouts)").fetchall()
    }
    if "estimated_duration_minutes" not in planned_columns:
        conn.execute("ALTER TABLE planned_workouts ADD COLUMN estimated_duration_minutes INTEGER")
    if "status" not in planned_columns:
        conn.execute("ALTER TABLE planned_workouts ADD COLUMN status TEXT NOT NULL DEFAULT 'planned'")
    if "completed_at" not in planned_columns:
        conn.execute("ALTER TABLE planned_workouts ADD COLUMN completed_at TEXT")
    if "skipped_at" not in planned_columns:
        conn.execute("ALTER TABLE planned_workouts ADD COLUMN skipped_at TEXT")
    if "preference_score" not in planned_columns:
        conn.execute("ALTER TABLE planned_workouts ADD COLUMN preference_score INTEGER")
    if "feedback_notes" not in planned_columns:
        conn.execute("ALTER TABLE planned_workouts ADD COLUMN feedback_notes TEXT")
    conn.execute(
        """
        UPDATE planned_workouts
        SET status = 'completed',
            completed_at = COALESCE(completed_at, CURRENT_TIMESTAMP)
        WHERE completed_workout_id IS NOT NULL
          AND status = 'planned'
        """
    )
    conn.execute("CREATE INDEX IF NOT EXISTS idx_planned_workouts_status ON planned_workouts(status)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_planned_workouts_date ON planned_workouts(workout_date)")

    template_columns = {
        row["name"]
        for row in conn.execute("PRAGMA table_info(workout_templates)").fetchall()
    }
    if "preference_score" not in template_columns:
        conn.execute("ALTER TABLE workout_templates ADD COLUMN preference_score INTEGER")
    if "feedback_notes" not in template_columns:
        conn.execute("ALTER TABLE workout_templates ADD COLUMN feedback_notes TEXT")


def seed_equipment(conn: sqlite3.Connection) -> None:
    payload = files("home_workout").joinpath("seed/equipment.json").read_text(encoding="utf-8")
    for item in json.loads(payload):
        upsert_equipment(conn, item)


def seed_exercises(conn: sqlite3.Connection) -> None:
    payload = files("home_workout").joinpath("seed/exercises.json").read_text(encoding="utf-8")
    for item in json.loads(payload):
        aliases = item.pop("aliases", [])
        exercise_id = upsert_exercise(conn, item)
        for alias in aliases:
            conn.execute(
                """
                INSERT OR IGNORE INTO exercise_aliases (exercise_id, alias)
                VALUES (?, ?)
                """,
                (exercise_id, alias.lower()),
            )


def get_profile(conn: sqlite3.Connection) -> dict[str, Any]:
    conn.execute("INSERT OR IGNORE INTO profile (id) VALUES (1)")
    return row_to_dict(conn.execute("SELECT * FROM profile WHERE id = 1").fetchone())


def update_profile(conn: sqlite3.Connection, fields: dict[str, Any]) -> dict[str, Any]:
    allowed = {
        "name",
        "height",
        "body_weight",
        "body_weight_unit",
        "age",
        "sex",
        "experience_level",
        "goals",
        "limitations",
        "preferences",
        "notes",
    }
    updates = {key: _json(value) if key in {"goals", "limitations", "preferences"} else value for key, value in fields.items() if key in allowed}
    conn.execute("INSERT OR IGNORE INTO profile (id) VALUES (1)")
    if updates:
        assignments = ", ".join(f"{key} = ?" for key in updates)
        values = list(updates.values()) + [datetime.utcnow().isoformat(timespec="seconds")]
        conn.execute(
            f"UPDATE profile SET {assignments}, updated_at = ? WHERE id = 1",
            values,
        )
    return get_profile(conn)


def upsert_equipment(conn: sqlite3.Connection, item: dict[str, Any]) -> dict[str, Any]:
    name = str(item["name"]).strip().lower()
    fields = {
        "name": name,
        "category": item.get("category"),
        "min_weight": item.get("min_weight"),
        "max_weight": item.get("max_weight"),
        "weight_unit": item.get("weight_unit", "lb"),
        "increment": item.get("increment"),
        "quantity": item.get("quantity", 1),
        "location": item.get("location"),
        "is_available": _bool_int(item.get("is_available"), True),
        "source": item.get("source"),
        "confidence": item.get("confidence"),
        "preference_score": item.get("preference_score"),
        "preference_notes": item.get("preference_notes"),
        "notes": item.get("notes"),
    }
    conn.execute(
        """
        INSERT INTO equipment (
            name, category, min_weight, max_weight, weight_unit, increment, quantity,
            location, is_available, source, confidence, preference_score,
            preference_notes, notes
        )
        VALUES (
            :name, :category, :min_weight, :max_weight, :weight_unit, :increment,
            :quantity, :location, :is_available, :source, :confidence,
            :preference_score, :preference_notes, :notes
        )
        ON CONFLICT(name) DO UPDATE SET
            category = COALESCE(excluded.category, equipment.category),
            min_weight = COALESCE(excluded.min_weight, equipment.min_weight),
            max_weight = COALESCE(excluded.max_weight, equipment.max_weight),
            weight_unit = COALESCE(excluded.weight_unit, equipment.weight_unit),
            increment = COALESCE(excluded.increment, equipment.increment),
            quantity = COALESCE(excluded.quantity, equipment.quantity),
            location = COALESCE(excluded.location, equipment.location),
            is_available = excluded.is_available,
            source = COALESCE(excluded.source, equipment.source),
            confidence = COALESCE(excluded.confidence, equipment.confidence),
            preference_score = COALESCE(excluded.preference_score, equipment.preference_score),
            preference_notes = COALESCE(excluded.preference_notes, equipment.preference_notes),
            notes = COALESCE(excluded.notes, equipment.notes),
            updated_at = CURRENT_TIMESTAMP
        """,
        fields,
    )
    return row_to_dict(conn.execute("SELECT * FROM equipment WHERE name = ?", (name,)).fetchone())


def list_equipment(conn: sqlite3.Connection, include_unavailable: bool = False) -> list[dict[str, Any]]:
    where = "" if include_unavailable else "WHERE is_available = 1"
    return rows_to_dicts(conn.execute(f"SELECT * FROM equipment {where} ORDER BY category, name"))


def upsert_exercise(conn: sqlite3.Connection, item: dict[str, Any]) -> int:
    name = str(item["name"]).strip().lower()
    fields = {
        "name": name,
        "primary_muscle": item["primary_muscle"],
        "secondary_muscles": item.get("secondary_muscles"),
        "movement_pattern": item.get("movement_pattern"),
        "equipment_required": item.get("equipment_required"),
        "difficulty": item.get("difficulty"),
        "instructions": item.get("instructions"),
        "progression_notes": item.get("progression_notes"),
        "is_unilateral": _bool_int(item.get("is_unilateral")),
        "is_bodyweight": _bool_int(item.get("is_bodyweight")),
        "default_sets": item.get("default_sets"),
        "default_rep_range": item.get("default_rep_range"),
        "tags": item.get("tags"),
    }
    conn.execute(
        """
        INSERT INTO exercises (
            name, primary_muscle, secondary_muscles, movement_pattern,
            equipment_required, difficulty, instructions, progression_notes,
            is_unilateral, is_bodyweight, default_sets, default_rep_range, tags
        )
        VALUES (
            :name, :primary_muscle, :secondary_muscles, :movement_pattern,
            :equipment_required, :difficulty, :instructions, :progression_notes,
            :is_unilateral, :is_bodyweight, :default_sets, :default_rep_range, :tags
        )
        ON CONFLICT(name) DO UPDATE SET
            primary_muscle = excluded.primary_muscle,
            secondary_muscles = excluded.secondary_muscles,
            movement_pattern = excluded.movement_pattern,
            equipment_required = excluded.equipment_required,
            difficulty = excluded.difficulty,
            instructions = excluded.instructions,
            progression_notes = excluded.progression_notes,
            is_unilateral = excluded.is_unilateral,
            is_bodyweight = excluded.is_bodyweight,
            default_sets = excluded.default_sets,
            default_rep_range = excluded.default_rep_range,
            tags = excluded.tags,
            updated_at = CURRENT_TIMESTAMP
        """,
        fields,
    )
    row = conn.execute("SELECT id FROM exercises WHERE name = ?", (name,)).fetchone()
    return int(row["id"])


def find_exercise(conn: sqlite3.Connection, name_or_alias: str) -> dict[str, Any] | None:
    lookup = name_or_alias.strip().lower()
    row = conn.execute("SELECT * FROM exercises WHERE name = ?", (lookup,)).fetchone()
    if row:
        return row_to_dict(row)
    row = conn.execute(
        """
        SELECT e.* FROM exercise_aliases a
        JOIN exercises e ON e.id = a.exercise_id
        WHERE a.alias = ?
        """,
        (lookup,),
    ).fetchone()
    return row_to_dict(row) if row else None


def search_exercises(
    conn: sqlite3.Connection,
    muscle: str | None = None,
    equipment: str | None = None,
    movement_pattern: str | None = None,
    difficulty: str | None = None,
    limit: int = 25,
) -> list[dict[str, Any]]:
    clauses: list[str] = []
    params: list[Any] = []
    if muscle:
        clauses.append("(primary_muscle LIKE ? OR secondary_muscles LIKE ? OR tags LIKE ?)")
        term = f"%{muscle.lower()}%"
        params.extend([term, term, term])
    if equipment:
        clauses.append("(equipment_required LIKE ? OR is_bodyweight = ?)")
        params.extend([f"%{equipment.lower()}%", 1 if equipment.lower() == "bodyweight" else -1])
    if movement_pattern:
        clauses.append("movement_pattern LIKE ?")
        params.append(f"%{movement_pattern.lower()}%")
    if difficulty:
        clauses.append("difficulty = ?")
        params.append(difficulty.lower())
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    params.append(limit)
    return rows_to_dicts(
        conn.execute(
            f"SELECT * FROM exercises {where} ORDER BY primary_muscle, name LIMIT ?",
            params,
        )
    )


def _equipment_tokens(name: str) -> set[str]:
    value = name.lower().strip()
    tokens = {value}
    if value.endswith("s"):
        tokens.add(value[:-1])
    synonyms = {
        "dumbbell": {"dumbbell", "dumbbells", "adjustable dumbbell", "adjustable dumbbells"},
        "dumbbells": {"dumbbell", "dumbbells", "adjustable dumbbell", "adjustable dumbbells"},
        "adjustable dumbbell": {"dumbbell", "dumbbells", "adjustable dumbbell", "adjustable dumbbells"},
        "adjustable dumbbells": {"dumbbell", "dumbbells", "adjustable dumbbell", "adjustable dumbbells"},
        "kettlebell": {"kettlebell", "kettlebells"},
        "kettlebells": {"kettlebell", "kettlebells"},
        "resistance band": {"resistance band", "resistance bands", "band", "bands"},
        "resistance bands": {"resistance band", "resistance bands", "band", "bands"},
        "band": {"resistance band", "resistance bands", "band", "bands"},
        "bands": {"resistance band", "resistance bands", "band", "bands"},
        "bench": {"bench", "flat bench", "adjustable bench", "incline bench"},
        "pull-up bar": {"pull-up bar", "pullup bar", "chin-up bar"},
    }
    for key, values in synonyms.items():
        if key in value:
            tokens.update(values)
    return tokens


def _requirement_options(requirement: str) -> list[set[str]]:
    normalized = requirement.lower().replace(" or ", "|").replace("/", "|")
    options: list[set[str]] = []
    for option in normalized.split("|"):
        parts = {
            part.strip()
            for part in option.split(",")
            if part.strip()
        }
        if parts:
            options.append(parts)
    return options


def available_exercises(conn: sqlite3.Connection, limit: int = 100) -> list[dict[str, Any]]:
    available_names = set()
    for item in list_equipment(conn):
        available_names.update(_equipment_tokens(item["name"]))
        if item.get("category"):
            available_names.update(_equipment_tokens(item["category"]))

    exercises = rows_to_dicts(
        conn.execute(
            "SELECT * FROM exercises ORDER BY primary_muscle, name LIMIT ?",
            (limit,),
        )
    )
    response: list[dict[str, Any]] = []
    for exercise in exercises:
        requirement = exercise.get("equipment_required") or ""
        options = _requirement_options(requirement)
        is_available = bool(exercise.get("is_bodyweight"))
        matched_requirements: list[str] = []
        missing_requirements: list[str] = []

        for option in options:
            matched = sorted(req for req in option if req in available_names)
            missing = sorted(req for req in option if req not in available_names)
            if option and not missing:
                is_available = True
                matched_requirements = matched
                missing_requirements = []
                break
            if not matched_requirements:
                matched_requirements = matched
                missing_requirements = missing

        exercise["is_available"] = int(is_available)
        exercise["matched_requirements"] = matched_requirements
        exercise["missing_requirements"] = [] if is_available else missing_requirements
        response.append(exercise)
    return response


def equipment_exercise_gaps(conn: sqlite3.Connection, minimum_available: int = 8) -> list[dict[str, Any]]:
    equipment = list_equipment(conn)
    exercises = rows_to_dicts(conn.execute("SELECT * FROM exercises ORDER BY name"))
    gaps: list[dict[str, Any]] = []
    for item in equipment:
        name = item["name"]
        if name in {"bodyweight", "floor space"}:
            continue
        tokens = _equipment_tokens(name)
        if item.get("category"):
            tokens.update(_equipment_tokens(item["category"]))
        matched = []
        for exercise in exercises:
            requirement = (exercise.get("equipment_required") or "").lower()
            tags = (exercise.get("tags") or "").lower()
            if any(token in requirement or token in tags for token in tokens):
                matched.append(exercise)
        muscles = sorted({exercise["primary_muscle"] for exercise in matched})
        gaps.append(
            {
                "equipment_id": item["id"],
                "equipment_name": name,
                "category": item.get("category"),
                "exercise_count": len(matched),
                "primary_muscles_covered": muscles,
                "needs_more_exercises": len(matched) < minimum_available,
                "suggested_search_query": (
                    f"{name} home workout exercises strength hypertrophy"
                    if len(matched) < minimum_available
                    else None
                ),
                "matched_exercises": [
                    {
                        "id": exercise["id"],
                        "name": exercise["name"],
                        "primary_muscle": exercise["primary_muscle"],
                    }
                    for exercise in matched[:20]
                ],
            }
        )
    return gaps


def recent_workouts(conn: sqlite3.Connection, days: int = 21, limit: int = 10) -> list[dict[str, Any]]:
    since = (date.today() - timedelta(days=days)).isoformat()
    workouts = rows_to_dicts(
        conn.execute(
            """
            SELECT * FROM workouts
            WHERE workout_date >= ?
            ORDER BY workout_date DESC, id DESC
            LIMIT ?
            """,
            (since, limit),
        )
    )
    for workout in workouts:
        workout["entries"] = workout_entries(conn, workout["id"])
    return workouts


def recent_planned_workouts(
    conn: sqlite3.Connection,
    days: int = 21,
    include_closed: bool = False,
    limit: int = 10,
) -> list[dict[str, Any]]:
    since = (date.today() - timedelta(days=days)).isoformat()
    clauses = ["workout_date >= ?"]
    params: list[Any] = [since]
    if not include_closed:
        clauses.append("status = 'planned'")
    params.append(limit)
    return rows_to_dicts(
        conn.execute(
            f"""
            SELECT * FROM planned_workouts
            WHERE {' AND '.join(clauses)}
            ORDER BY workout_date DESC, id DESC
            LIMIT ?
            """,
            params,
        )
    )


def workout_entries(conn: sqlite3.Connection, workout_id: int) -> list[dict[str, Any]]:
    entries = rows_to_dicts(
        conn.execute(
            "SELECT * FROM workout_entries WHERE workout_id = ? ORDER BY order_index, id",
            (workout_id,),
        )
    )
    for entry in entries:
        entry["sets"] = rows_to_dicts(
            conn.execute(
                "SELECT * FROM performed_sets WHERE workout_entry_id = ? ORDER BY set_number",
                (entry["id"],),
            )
        )
    return entries


def training_balance(conn: sqlite3.Connection, days: int = 14) -> list[dict[str, Any]]:
    since = (date.today() - timedelta(days=days)).isoformat()
    return rows_to_dicts(
        conn.execute(
            """
            SELECT
                COALESCE(e.primary_muscle, 'unknown') AS muscle,
                MAX(w.workout_date) AS last_trained,
                COUNT(ps.id) AS sets,
                SUM(COALESCE(ps.reps, 0)) AS reps,
                SUM(COALESCE(ps.weight, 0) * COALESCE(ps.reps, 0)) AS volume
            FROM performed_sets ps
            JOIN workout_entries we ON we.id = ps.workout_entry_id
            JOIN workouts w ON w.id = we.workout_id
            LEFT JOIN exercises e ON e.id = we.exercise_id
            WHERE w.workout_date >= ?
            GROUP BY muscle
            ORDER BY last_trained ASC, sets ASC
            """,
            (since,),
        )
    )


def save_plan(conn: sqlite3.Connection, payload: dict[str, Any]) -> dict[str, Any]:
    conn.execute(
        """
        INSERT INTO planned_workouts (
            workout_date, requested_duration, estimated_duration_minutes,
            focus, status, plan_json, preference_score, feedback_notes, notes
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            payload.get("workout_date", date.today().isoformat()),
            payload.get("requested_duration"),
            payload.get("estimated_duration_minutes") or payload.get("estimated_duration"),
            payload.get("focus"),
            payload.get("status", "planned"),
            _json(payload.get("plan")),
            payload.get("preference_score"),
            payload.get("feedback_notes"),
            payload.get("notes"),
        ),
    )
    plan_id = conn.execute("SELECT last_insert_rowid() AS id").fetchone()["id"]
    return row_to_dict(conn.execute("SELECT * FROM planned_workouts WHERE id = ?", (plan_id,)).fetchone())


def update_plan_status(
    conn: sqlite3.Connection,
    planned_workout_id: int,
    status: str,
    notes: str | None = None,
) -> dict[str, Any]:
    allowed = {"planned", "completed", "skipped", "canceled"}
    if status not in allowed:
        raise ValueError(f"status must be one of: {', '.join(sorted(allowed))}")
    completed_at = "CURRENT_TIMESTAMP" if status == "completed" else "completed_at"
    skipped_at = "CURRENT_TIMESTAMP" if status in {"skipped", "canceled"} else "skipped_at"
    conn.execute(
        f"""
        UPDATE planned_workouts
        SET status = ?,
            completed_at = {completed_at},
            skipped_at = {skipped_at},
            notes = COALESCE(?, notes)
        WHERE id = ?
        """,
        (status, notes, planned_workout_id),
    )
    row = conn.execute(
        "SELECT * FROM planned_workouts WHERE id = ?",
        (planned_workout_id,),
    ).fetchone()
    if row is None:
        raise ValueError(f"planned workout {planned_workout_id} was not found")
    return row_to_dict(row)


def log_workout(conn: sqlite3.Connection, payload: dict[str, Any]) -> dict[str, Any]:
    conn.execute(
        """
        INSERT INTO workouts (
            workout_date, duration_minutes, focus, status, energy_level, soreness,
            perceived_difficulty, readiness, preference_score, feedback_notes, notes
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            payload.get("workout_date", date.today().isoformat()),
            payload.get("duration_minutes") or payload.get("actual_duration_minutes"),
            payload.get("focus"),
            payload.get("status", "completed"),
            payload.get("energy_level"),
            payload.get("soreness"),
            payload.get("perceived_difficulty"),
            payload.get("readiness"),
            payload.get("preference_score"),
            payload.get("feedback_notes"),
            payload.get("notes"),
        ),
    )
    workout_id = int(conn.execute("SELECT last_insert_rowid() AS id").fetchone()["id"])
    for order_index, exercise_payload in enumerate(payload.get("exercises", []), start=1):
        exercise_name = exercise_payload.get("name") or exercise_payload.get("exercise_name")
        exercise = find_exercise(conn, exercise_name) if exercise_name else None
        exercise_id = exercise["id"] if exercise else None
        canonical_name = exercise["name"] if exercise else str(exercise_name).strip().lower()
        if not exercise and exercise_payload.get("primary_muscle"):
            exercise_id = upsert_exercise(
                conn,
                {
                    "name": canonical_name,
                    "primary_muscle": exercise_payload["primary_muscle"],
                    "secondary_muscles": exercise_payload.get("secondary_muscles"),
                    "equipment_required": exercise_payload.get("equipment_required"),
                    "movement_pattern": exercise_payload.get("movement_pattern"),
                    "difficulty": exercise_payload.get("difficulty"),
                },
            )
        sets = exercise_payload.get("sets", [])
        conn.execute(
            """
            INSERT INTO workout_entries (
                workout_id, exercise_id, exercise_name, order_index, sets_planned,
                sets_completed, notes
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                workout_id,
                exercise_id,
                canonical_name,
                order_index,
                exercise_payload.get("sets_planned"),
                exercise_payload.get("sets_completed", len(sets)),
                exercise_payload.get("notes"),
            ),
        )
        entry_id = int(conn.execute("SELECT last_insert_rowid() AS id").fetchone()["id"])
        for set_number, set_payload in enumerate(sets, start=1):
            conn.execute(
                """
                INSERT INTO performed_sets (
                    workout_entry_id, set_number, weight, weight_unit, reps,
                    duration_seconds, distance, rpe, rir, is_warmup, notes
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    entry_id,
                    set_payload.get("set_number", set_number),
                    set_payload.get("weight"),
                    set_payload.get("weight_unit", "lb"),
                    set_payload.get("reps"),
                    set_payload.get("duration_seconds"),
                    set_payload.get("distance"),
                    set_payload.get("rpe"),
                    set_payload.get("rir"),
                    _bool_int(set_payload.get("is_warmup")),
                    set_payload.get("notes"),
                ),
            )
    if payload.get("planned_workout_id"):
        conn.execute(
            """
            UPDATE planned_workouts
            SET completed_workout_id = ?,
                status = 'completed',
                completed_at = CURRENT_TIMESTAMP
            WHERE id = ?
            """,
            (workout_id, payload["planned_workout_id"]),
        )
    workout = row_to_dict(conn.execute("SELECT * FROM workouts WHERE id = ?", (workout_id,)).fetchone())
    workout["entries"] = workout_entries(conn, workout_id)
    return workout


def save_template(conn: sqlite3.Connection, payload: dict[str, Any]) -> dict[str, Any]:
    conn.execute(
        """
        INSERT INTO workout_templates (
            name, source_url, source_name, focus, duration_minutes,
            equipment_needed, template_json, preference_score, feedback_notes, notes
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(name) DO UPDATE SET
            source_url = COALESCE(excluded.source_url, workout_templates.source_url),
            source_name = COALESCE(excluded.source_name, workout_templates.source_name),
            focus = COALESCE(excluded.focus, workout_templates.focus),
            duration_minutes = COALESCE(excluded.duration_minutes, workout_templates.duration_minutes),
            equipment_needed = COALESCE(excluded.equipment_needed, workout_templates.equipment_needed),
            template_json = excluded.template_json,
            preference_score = COALESCE(excluded.preference_score, workout_templates.preference_score),
            feedback_notes = COALESCE(excluded.feedback_notes, workout_templates.feedback_notes),
            notes = COALESCE(excluded.notes, workout_templates.notes)
        """,
        (
            payload["name"].strip().lower(),
            payload.get("source_url"),
            payload.get("source_name"),
            payload.get("focus"),
            payload.get("duration_minutes"),
            _json(payload.get("equipment_needed")),
            _json(payload.get("template")),
            payload.get("preference_score"),
            payload.get("feedback_notes"),
            payload.get("notes"),
        ),
    )
    return row_to_dict(conn.execute("SELECT * FROM workout_templates WHERE name = ?", (payload["name"].strip().lower(),)).fetchone())


def list_templates(
    conn: sqlite3.Connection,
    focus: str | None = None,
    equipment: str | None = None,
    limit: int = 10,
) -> list[dict[str, Any]]:
    clauses: list[str] = []
    params: list[Any] = []
    if focus:
        clauses.append("focus LIKE ?")
        params.append(f"%{focus.lower()}%")
    if equipment:
        clauses.append("equipment_needed LIKE ?")
        params.append(f"%{equipment.lower()}%")
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    params.append(limit)
    return rows_to_dicts(
        conn.execute(
            f"SELECT * FROM workout_templates {where} ORDER BY last_used_at DESC, created_at DESC LIMIT ?",
            params,
        )
    )


def log_body_metric(conn: sqlite3.Connection, payload: dict[str, Any]) -> dict[str, Any]:
    conn.execute(
        """
        INSERT INTO body_metrics (
            metric_date, body_weight, body_weight_unit, waist, chest, arms, legs, notes
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            payload.get("metric_date", date.today().isoformat()),
            payload.get("body_weight"),
            payload.get("body_weight_unit", "lb"),
            payload.get("waist"),
            payload.get("chest"),
            payload.get("arms"),
            payload.get("legs"),
            payload.get("notes"),
        ),
    )
    metric_id = conn.execute("SELECT last_insert_rowid() AS id").fetchone()["id"]
    return row_to_dict(conn.execute("SELECT * FROM body_metrics WHERE id = ?", (metric_id,)).fetchone())


def metrics(conn: sqlite3.Connection, days: int = 30, exercise: str | None = None) -> dict[str, Any]:
    since = (date.today() - timedelta(days=days)).isoformat()
    summary = row_to_dict(
        conn.execute(
            """
            SELECT
                COUNT(DISTINCT w.id) AS workout_count,
                COUNT(ps.id) AS total_sets,
                SUM(COALESCE(ps.reps, 0)) AS total_reps,
                SUM(COALESCE(ps.weight, 0) * COALESCE(ps.reps, 0)) AS total_volume
            FROM workouts w
            LEFT JOIN workout_entries we ON we.workout_id = w.id
            LEFT JOIN performed_sets ps ON ps.workout_entry_id = we.id
            WHERE w.workout_date >= ?
            """,
            (since,),
        ).fetchone()
    )
    response: dict[str, Any] = {
        "days": days,
        "summary": summary,
        "training_balance": training_balance(conn, days),
        "body_metrics": rows_to_dicts(
            conn.execute(
                """
                SELECT * FROM body_metrics
                WHERE metric_date >= ?
                ORDER BY metric_date DESC, id DESC
                LIMIT 30
                """,
                (since,),
            )
        ),
    }
    if exercise:
        found = find_exercise(conn, exercise)
        exercise_name = found["name"] if found else exercise.strip().lower()
        response["exercise_history"] = rows_to_dicts(
            conn.execute(
                """
                SELECT
                    w.workout_date,
                    we.exercise_name,
                    ps.set_number,
                    ps.weight,
                    ps.weight_unit,
                    ps.reps,
                    ps.rpe,
                    ps.rir,
                    (COALESCE(ps.weight, 0) * COALESCE(ps.reps, 0)) AS volume
                FROM performed_sets ps
                JOIN workout_entries we ON we.id = ps.workout_entry_id
                JOIN workouts w ON w.id = we.workout_id
                WHERE we.exercise_name = ?
                ORDER BY w.workout_date DESC, we.id DESC, ps.set_number
                LIMIT 50
                """,
                (exercise_name,),
            )
        )
        response["best_sets"] = rows_to_dicts(
            conn.execute(
                """
                SELECT
                    MAX(weight) AS max_weight,
                    MAX(reps) AS max_reps,
                    MAX(COALESCE(weight, 0) * COALESCE(reps, 0)) AS max_volume_set
                FROM performed_sets ps
                JOIN workout_entries we ON we.id = ps.workout_entry_id
                WHERE we.exercise_name = ?
                """,
                (exercise_name,),
            )
        )
    return response
