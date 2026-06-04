PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS profile (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    name TEXT,
    height TEXT,
    body_weight REAL,
    body_weight_unit TEXT DEFAULT 'lb',
    age INTEGER,
    sex TEXT,
    experience_level TEXT,
    goals TEXT,
    limitations TEXT,
    preferences TEXT,
    notes TEXT,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS equipment (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    category TEXT,
    min_weight REAL,
    max_weight REAL,
    weight_unit TEXT DEFAULT 'lb',
    increment REAL,
    quantity INTEGER DEFAULT 1,
    location TEXT,
    is_available INTEGER NOT NULL DEFAULT 1,
    source TEXT,
    confidence TEXT,
    preference_score INTEGER,
    preference_notes TEXT,
    notes TEXT,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS exercises (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    primary_muscle TEXT NOT NULL,
    secondary_muscles TEXT,
    movement_pattern TEXT,
    equipment_required TEXT,
    difficulty TEXT,
    instructions TEXT,
    progression_notes TEXT,
    is_unilateral INTEGER NOT NULL DEFAULT 0,
    is_bodyweight INTEGER NOT NULL DEFAULT 0,
    default_sets INTEGER,
    default_rep_range TEXT,
    tags TEXT,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS exercise_aliases (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    exercise_id INTEGER NOT NULL REFERENCES exercises(id) ON DELETE CASCADE,
    alias TEXT NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS workouts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    workout_date TEXT NOT NULL,
    duration_minutes INTEGER,
    focus TEXT,
    status TEXT NOT NULL DEFAULT 'completed',
    energy_level TEXT,
    soreness TEXT,
    perceived_difficulty TEXT,
    readiness TEXT,
    preference_score INTEGER,
    feedback_notes TEXT,
    notes TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS workout_entries (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    workout_id INTEGER NOT NULL REFERENCES workouts(id) ON DELETE CASCADE,
    exercise_id INTEGER REFERENCES exercises(id) ON DELETE SET NULL,
    exercise_name TEXT NOT NULL,
    order_index INTEGER NOT NULL DEFAULT 0,
    sets_planned INTEGER,
    sets_completed INTEGER,
    notes TEXT
);

CREATE TABLE IF NOT EXISTS performed_sets (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    workout_entry_id INTEGER NOT NULL REFERENCES workout_entries(id) ON DELETE CASCADE,
    set_number INTEGER NOT NULL,
    weight REAL,
    weight_unit TEXT DEFAULT 'lb',
    reps INTEGER,
    duration_seconds INTEGER,
    distance TEXT,
    rpe REAL,
    rir REAL,
    is_warmup INTEGER NOT NULL DEFAULT 0,
    notes TEXT
);

CREATE TABLE IF NOT EXISTS planned_workouts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    workout_date TEXT NOT NULL,
    requested_duration INTEGER,
    estimated_duration_minutes INTEGER,
    focus TEXT,
    status TEXT NOT NULL DEFAULT 'planned',
    plan_json TEXT NOT NULL,
    completed_workout_id INTEGER REFERENCES workouts(id) ON DELETE SET NULL,
    completed_at TEXT,
    skipped_at TEXT,
    preference_score INTEGER,
    feedback_notes TEXT,
    notes TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS workout_templates (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    source_url TEXT,
    source_name TEXT,
    focus TEXT,
    duration_minutes INTEGER,
    equipment_needed TEXT,
    template_json TEXT NOT NULL,
    preference_score INTEGER,
    feedback_notes TEXT,
    notes TEXT,
    last_used_at TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS body_metrics (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    metric_date TEXT NOT NULL,
    body_weight REAL,
    body_weight_unit TEXT DEFAULT 'lb',
    waist TEXT,
    chest TEXT,
    arms TEXT,
    legs TEXT,
    notes TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS conversation_notes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    note TEXT NOT NULL,
    category TEXT,
    source TEXT,
    confidence TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_workouts_date ON workouts(workout_date);
CREATE INDEX IF NOT EXISTS idx_workouts_focus ON workouts(focus);
CREATE INDEX IF NOT EXISTS idx_entries_workout ON workout_entries(workout_id);
CREATE INDEX IF NOT EXISTS idx_sets_entry ON performed_sets(workout_entry_id);
CREATE INDEX IF NOT EXISTS idx_exercises_primary ON exercises(primary_muscle);
