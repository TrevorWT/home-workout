from __future__ import annotations

from .db import initialize_database
from .paths import DB_PATH


def main() -> None:
    initialize_database()
    print(f"Initialized home workout database at {DB_PATH}")


if __name__ == "__main__":
    main()
