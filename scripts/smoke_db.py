from __future__ import annotations

from home_workout import db


def main() -> None:
    db.initialize_database()
    with db.connect() as conn:
        equipment_count = len(db.list_equipment(conn))
        exercise_count = len(db.search_exercises(conn, limit=1000))
        context = {
            "equipment": equipment_count,
            "exercises": exercise_count,
            "recent_workouts": len(db.recent_workouts(conn)),
            "training_balance": len(db.training_balance(conn)),
        }
    print(context)


if __name__ == "__main__":
    main()
