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
            "available_exercises": len(
                [item for item in db.available_exercises(conn) if item["is_available"]]
            ),
            "equipment_gap_rows": len(db.equipment_exercise_gaps(conn)),
            "recent_workouts": len(db.recent_workouts(conn)),
            "open_planned_workouts": len(db.recent_planned_workouts(conn)),
            "training_balance": len(db.training_balance(conn)),
        }
        plan = db.save_plan(
            conn,
            {
                "workout_date": "2099-01-01",
                "requested_duration": 30,
                "estimated_duration_minutes": 28,
                "focus": "smoke test",
                "plan": {"total_time_minutes": 28, "exercises": []},
                "notes": "smoke-test-plan",
            },
        )
        workout = db.log_workout(
            conn,
            {
                "workout_date": "2099-01-01",
                "actual_duration_minutes": 31,
                "focus": "smoke test",
                "perceived_difficulty": "about right",
                "preference_score": 4,
                "feedback_notes": "good fit",
                "notes": "smoke-test-workout",
                "planned_workout_id": plan["id"],
                "exercises": [],
            },
        )
        context["duration_round_trip"] = {
            "planned": plan["estimated_duration_minutes"],
            "actual": workout["duration_minutes"],
            "difficulty": workout["perceived_difficulty"],
            "preference": workout["preference_score"],
        }
        conn.execute("DELETE FROM workouts WHERE id = ?", (workout["id"],))
        conn.execute("DELETE FROM planned_workouts WHERE id = ?", (plan["id"],))
    print(context)


if __name__ == "__main__":
    main()
