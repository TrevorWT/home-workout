from __future__ import annotations

from typing import Any

from mcp.server.fastmcp import FastMCP

from . import db


mcp = FastMCP("home-workout")


def _ensure_db() -> None:
    db.initialize_database()


@mcp.tool()
def get_context_for_workout(days: int = 21, template_limit: int = 8) -> dict[str, Any]:
    """Return the local facts needed to design a workout conversationally."""
    _ensure_db()
    with db.connect() as conn:
        return {
            "profile": db.get_profile(conn),
            "equipment": db.list_equipment(conn),
            "available_exercises": [
                item for item in db.available_exercises(conn) if item["is_available"]
            ],
            "recent_workouts": db.recent_workouts(conn, days=days),
            "open_planned_workouts": db.recent_planned_workouts(conn, days=days),
            "training_balance": db.training_balance(conn, days=days),
            "saved_templates": db.list_templates(conn, limit=template_limit),
        }


@mcp.tool()
def update_profile(profile: dict[str, Any]) -> dict[str, Any]:
    """Update durable profile details, goals, limitations, and preferences."""
    _ensure_db()
    with db.connect() as conn:
        return db.update_profile(conn, profile)


@mcp.tool()
def add_or_update_equipment(equipment: dict[str, Any]) -> dict[str, Any]:
    """Add or update available equipment, including photo-derived observations."""
    _ensure_db()
    with db.connect() as conn:
        return db.upsert_equipment(conn, equipment)


@mcp.tool()
def list_equipment(include_unavailable: bool = False) -> list[dict[str, Any]]:
    """List known equipment."""
    _ensure_db()
    with db.connect() as conn:
        return db.list_equipment(conn, include_unavailable=include_unavailable)


@mcp.tool()
def search_exercises(
    muscle: str | None = None,
    equipment: str | None = None,
    movement_pattern: str | None = None,
    difficulty: str | None = None,
    limit: int = 25,
) -> list[dict[str, Any]]:
    """Search known exercises by muscle, equipment, movement pattern, or difficulty."""
    _ensure_db()
    with db.connect() as conn:
        return db.search_exercises(
            conn,
            muscle=muscle,
            equipment=equipment,
            movement_pattern=movement_pattern,
            difficulty=difficulty,
            limit=limit,
        )


@mcp.tool()
def list_available_exercises(limit: int = 100) -> list[dict[str, Any]]:
    """List exercises matched against currently available equipment."""
    _ensure_db()
    with db.connect() as conn:
        return db.available_exercises(conn, limit=limit)


@mcp.tool()
def get_equipment_exercise_gaps(minimum_available: int = 8) -> list[dict[str, Any]]:
    """Find equipment that may need more exercise options in the library."""
    _ensure_db()
    with db.connect() as conn:
        return db.equipment_exercise_gaps(conn, minimum_available=minimum_available)


@mcp.tool()
def add_or_update_exercise(exercise: dict[str, Any]) -> dict[str, Any]:
    """Add a new exercise option when a workout or log mentions something unknown."""
    _ensure_db()
    with db.connect() as conn:
        exercise_id = db.upsert_exercise(conn, exercise)
        for alias in exercise.get("aliases", []):
            conn.execute(
                """
                INSERT OR IGNORE INTO exercise_aliases (exercise_id, alias)
                VALUES (?, ?)
                """,
                (exercise_id, alias.strip().lower()),
            )
        return db.row_to_dict(conn.execute("SELECT * FROM exercises WHERE id = ?", (exercise_id,)).fetchone())


@mcp.tool()
def save_workout_plan(plan: dict[str, Any]) -> dict[str, Any]:
    """Save a generated workout plan for later logging and reuse."""
    _ensure_db()
    with db.connect() as conn:
        return db.save_plan(conn, plan)


@mcp.tool()
def update_workout_plan_status(
    planned_workout_id: int,
    status: str,
    notes: str | None = None,
) -> dict[str, Any]:
    """Mark a saved workout plan as planned, completed, skipped, or canceled."""
    _ensure_db()
    with db.connect() as conn:
        return db.update_plan_status(conn, planned_workout_id, status, notes=notes)


@mcp.tool()
def log_workout(workout: dict[str, Any]) -> dict[str, Any]:
    """Log a completed workout from assistant-parsed conversational details."""
    _ensure_db()
    with db.connect() as conn:
        return db.log_workout(conn, workout)


@mcp.tool()
def get_metrics(days: int = 30, exercise: str | None = None) -> dict[str, Any]:
    """Return workout consistency, muscle balance, volume, and optional exercise history."""
    _ensure_db()
    with db.connect() as conn:
        return db.metrics(conn, days=days, exercise=exercise)


@mcp.tool()
def log_body_metric(metric: dict[str, Any]) -> dict[str, Any]:
    """Log body weight or measurement changes over time."""
    _ensure_db()
    with db.connect() as conn:
        return db.log_body_metric(conn, metric)


@mcp.tool()
def save_workout_template(template: dict[str, Any]) -> dict[str, Any]:
    """Save a reusable workout template, including online workouts adapted locally."""
    _ensure_db()
    with db.connect() as conn:
        return db.save_template(conn, template)


@mcp.tool()
def list_workout_templates(
    focus: str | None = None,
    equipment: str | None = None,
    limit: int = 10,
) -> list[dict[str, Any]]:
    """List reusable workout templates."""
    _ensure_db()
    with db.connect() as conn:
        return db.list_templates(conn, focus=focus, equipment=equipment, limit=limit)


def main() -> None:
    _ensure_db()
    mcp.run()


if __name__ == "__main__":
    main()
