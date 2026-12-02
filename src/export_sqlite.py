"""Экспорт документного хранилища в реляционную схему 3НФ."""

import sqlite3
from pathlib import Path


def export_database(db, destination):
    """Создаёт новый файл: существующий экспорт не перезаписывается."""
    destination = Path(destination)
    if destination.exists():
        raise FileExistsError(destination)
    connection = sqlite3.connect(destination)
    try:
        schema = Path(__file__).resolve().parent.parent / "docs" / "schema.sql"
        connection.executescript(schema.read_text(encoding="utf-8"))
        with connection:
            for user in db.users.find():
                connection.execute("INSERT INTO users VALUES (?, ?, ?)", (
                    user["_id"], user["name"], user["group"],
                ))
            for project in db.projects.find():
                connection.execute("INSERT INTO projects VALUES (?, ?, ?)", (
                    project["_id"], project["owner_id"], project["name"],
                ))
            for job in db.jobs.find():
                connection.execute("INSERT INTO jobs VALUES (?, ?, ?, ?, ?, ?)", (
                    job["_id"], job["project_id"], job["title"], job["note"],
                    job["created_at"], job["updated_at"],
                ))
                for stage, field in (("input", "matrix"), ("result", "result")):
                    connection.executemany("INSERT INTO matrix_cells VALUES (?, ?, ?, ?, ?)", (
                        (job["_id"], stage, i, j, value)
                        for i, row in enumerate(job[field]) for j, value in enumerate(row)
                    ))
    finally:
        connection.close()
