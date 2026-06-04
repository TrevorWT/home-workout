# Home Workout MCP

Local-first MCP server for conversational home workout planning and logging.

The app stores everything in a local SQLite database. Codex uses the MCP tools as the memory/action layer while the assistant handles the conversational interpretation and workout planning.

## Setup

Git Bash:

```bash
py -m venv .venv
./.venv/Scripts/python.exe -m pip install -e .
./.venv/Scripts/python.exe -m home_workout.init_db
```

This creates:

```text
data/home_workout.db
```

To validate the local database layer:

```bash
PYTHONPATH=src ./.venv/Scripts/python.exe scripts/smoke_db.py
```

Expected first-run output should show seed data and no workout history:

```text
{'equipment': 2, 'exercises': 16, 'recent_workouts': 0, 'open_planned_workouts': 0, 'training_balance': 0, 'duration_round_trip': {'planned': 28, 'actual': 31, 'difficulty': 'about right'}}
```

## Codex MCP Config

Add an MCP server entry like this, adjusting the Python path if needed:

```json
{
  "mcpServers": {
    "home-workout": {
      "command": "C:/projects/home-workout/.venv/Scripts/python.exe",
      "args": ["-m", "home_workout.server"],
      "cwd": "C:/projects/home-workout"
    }
  }
}
```

The MCP SDK is declared in `pyproject.toml` and is installed by `pip install -e .`.

## V1 Tools

- `get_context_for_workout`: profile, equipment, recent completed workouts, open planned workouts, training balance, saved templates
- `update_profile`: save goals, body stats, limitations, preferences
- `add_or_update_equipment`: save equipment from conversation or photos
- `search_exercises`: find exercise options by muscle, equipment, movement pattern, difficulty
- `list_available_exercises`: show which exercises are currently usable from stored equipment
- `get_equipment_exercise_gaps`: find equipment that may need more exercise options added
- `save_workout_plan`: store a plan generated in conversation
- `update_workout_plan_status`: mark a saved plan as planned, completed, skipped, or canceled
- `log_workout`: save what you actually did
- `log_body_metric`: save body weight and measurements over time
- `get_metrics`: consistency, muscle volume, exercise history, PR-style best sets
- `save_workout_template`: save reusable or online-found workouts
- `list_workout_templates`: retrieve saved templates

## Intended Use

You can talk naturally:

> Give me 35 minutes today.

The assistant can call `get_context_for_workout`, design the workout, and save it.

Afterward:

> I did rows with 40s for 12, 10, 8 and curls with 25s for 10, 9, 8.

The assistant parses that and calls `log_workout` with structured data.

You can also give timing and difficulty feedback naturally:

> It took 42 minutes. Rows were too easy, curls were about right, and the finisher was too hard.

The assistant should log actual duration, workout notes, perceived difficulty, and exercise-level notes. Future plans can use that feedback to adjust weight, reps, exercise choices, and total volume.

When equipment is added, the assistant should check `get_equipment_exercise_gaps`. If the local library is thin for that equipment, the assistant can look up reputable exercise references, add new exercises, and let `list_available_exercises` decide what is currently usable.

Workout plans, completed workouts, templates, and equipment can also store a `preference_score` and feedback notes. Use a simple 1-5 scale when the user gives a clear signal:

- `1`: strongly dislike
- `3`: neutral or unknown
- `5`: strongly like
