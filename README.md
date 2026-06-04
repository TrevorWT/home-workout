# Home Workout MCP

Local-first MCP server for conversational home workout planning and logging.

The app stores everything in a local SQLite database. Codex uses the MCP tools as the memory/action layer while the assistant handles the conversational interpretation and workout planning.

## Setup

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -e .
.\.venv\Scripts\python -m home_workout.init_db
```

This creates:

```text
data/home_workout.db
```

To validate the local database layer:

```powershell
$env:PYTHONPATH = "src"
.\.venv\Scripts\python scripts\smoke_db.py
```

Expected first-run output should show seed data and no workout history:

```text
{'equipment': 2, 'exercises': 16, 'recent_workouts': 0, 'training_balance': 0}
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

- `get_context_for_workout`: profile, equipment, recent workouts, training balance, saved templates
- `update_profile`: save goals, body stats, limitations, preferences
- `add_or_update_equipment`: save equipment from conversation or photos
- `search_exercises`: find exercise options by muscle, equipment, movement pattern, difficulty
- `save_workout_plan`: store a plan generated in conversation
- `log_workout`: save what you actually did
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
