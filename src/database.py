"""Документное хранилище. Один документ задания изменяется атомарно."""

from datetime import datetime, timezone
from uuid import uuid4

from pymongo import ASCENDING

from .analytics import analyze
from .input_module import validate_matrix
from .processing_module import swap_extreme_rows


def migrate(db):
    """Повторяемые forward-only миграции; версия записывается после изменений."""
    db.users.create_index("name", unique=True)
    db.projects.create_index([("owner_id", ASCENDING), ("name", ASCENDING)], unique=True)
    db.jobs.create_index([("project_id", ASCENDING), ("created_at", ASCENDING)])
    db.migrations.update_one({"_id": 1}, {"$setOnInsert": {
        "description": "Collections and indexes", "applied_at": now(),
    }}, upsert=True)
    db.jobs.update_many({"schema_version": {"$exists": False}}, {
        "$set": {"schema_version": 2, "note": ""},
    })
    db.migrations.update_one({"_id": 2}, {"$setOnInsert": {
        "description": "Job schema version and note", "applied_at": now(),
    }}, upsert=True)


def now():
    return datetime.now(timezone.utc).isoformat()


def seed(db):
    db.users.update_one({"_id": "student"}, {"$setOnInsert": {
        "name": "Боцман Алексей", "group": "Т9-ИП-25-2",
    }}, upsert=True)
    db.projects.update_one({"_id": "matrix"}, {"$setOnInsert": {
        "owner_id": "student", "name": "Обработка матриц · вариант 4",
    }}, upsert=True)
    if not db.jobs.count_documents({"project_id": "matrix"}):
        for title, matrix in [
            ("Контрольная матрица", [[4.5, -8], [1, 12], [3, 6]]),
            ("Одна строка", [[-2, 0, 5]]),
            ("Постоянная матрица", [[7, 7], [7, 7]]),
        ]:
            db.jobs.insert_one(make_job(db, {"title": title, "matrix": matrix}))


def make_job(db, payload, old=None):
    if not isinstance(payload, dict):
        raise ValueError("Ожидается JSON-объект.")
    title = payload.get("title", "Матрица")
    note = payload.get("note", "")
    project = payload.get("project_id", "matrix")
    if not isinstance(title, str) or not title.strip() or len(title) > 120:
        raise ValueError("Название: от 1 до 120 символов.")
    if not isinstance(note, str) or len(note) > 1000:
        raise ValueError("Примечание: не более 1000 символов.")
    if not isinstance(project, str) or not db.projects.find_one({"_id": project}):
        raise ValueError("Проект не найден.")
    matrix = validate_matrix(payload.get("matrix"))
    if len(matrix) * len(matrix[0]) > 10000:
        raise ValueError("Допускается не более 10000 элементов.")
    old = old or {}
    return {
        "_id": old.get("_id", str(uuid4())), "project_id": project,
        "title": title.strip(), "note": note, "matrix": matrix,
        "result": swap_extreme_rows(matrix), "analysis": analyze(matrix),
        "created_at": old.get("created_at", now()), "updated_at": now(),
        "schema_version": 2,
    }
