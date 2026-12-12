"""One-way, insert-only import from a v0.1 SQLite file into migrated PostgreSQL."""
import argparse
import json
import sqlite3
from pathlib import Path
from sqlalchemy import text
from app.storage import engine


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", type=Path)
    args = parser.parse_args()
    if not args.file.is_file():
        parser.error("SQLite file does not exist")
    inserted = skipped = 0
    with sqlite3.connect(args.file.resolve().as_uri() + "?mode=ro", uri=True) as source, engine().begin() as destination:
        for pid, payload in source.execute("SELECT id,payload FROM projects ORDER BY rowid"):
            obj = json.loads(payload)
            if not isinstance(obj, dict) or obj.get("id") != pid:
                raise ValueError(f"Invalid project record: {pid}")
            result = destination.execute(text("""
                INSERT INTO projects(id,payload) VALUES (:id,CAST(:payload AS jsonb))
                ON CONFLICT(id) DO NOTHING
            """), {"id":pid,"payload":json.dumps(obj,allow_nan=False)})
            inserted += result.rowcount
            skipped += 1-result.rowcount
    print(f"Imported {inserted} projects; skipped {skipped} existing IDs.")

if __name__ == "__main__":
    main()
