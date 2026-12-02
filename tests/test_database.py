"""Интеграционные проверки с настоящим MongoDB, без подмены СУБД."""

import os
import sqlite3
from uuid import uuid4

import pytest
from pymongo import MongoClient
from pymongo.errors import DuplicateKeyError, OperationFailure

from src.analytics import analyze
from src.database import migrate
from src.export_sqlite import export_database
from src.webapp import create_app


@pytest.fixture
def db():
    client = MongoClient(os.getenv("MONGO_URI", "mongodb://127.0.0.1:27017"),
                         serverSelectionTimeoutMS=3000)
    database = client["test_lab5_" + uuid4().hex]
    client.admin.command("ping")
    yield database
    client.drop_database(database.name)
    client.close()


@pytest.fixture
def app(db):
    application = create_app(db)
    application.config["TESTING"] = True
    return application


@pytest.fixture
def client(app):
    return app.test_client()


def test_crud_round_trip_and_reopen(client, db):
    payload = {"title": "Round trip", "matrix": [[4.5, -8], [1, 12], [3, 6]]}
    response = client.post("/api/jobs", json=payload)
    assert response.status_code == 201
    item = response.get_json()
    url = response.headers["Location"]
    assert item["result"] == [[1, 12], [4.5, -8], [3, 6]]
    assert item["analysis"]["mean"] == pytest.approx(18.5 / 6)
    reopened = create_app(db).test_client()
    assert reopened.get(url).get_json() == item
    payload.update(matrix=[[0], [10]], title="Updated", note="Saved")
    updated = client.put(url, json=payload).get_json()
    assert updated["result"] == [[10], [0]]
    assert updated["created_at"] == item["created_at"]
    assert updated["_id"] == item["_id"]
    assert updated["analysis"]["mean"] == 5
    assert client.get(url).get_json() == updated
    assert client.delete(url).status_code == 204
    assert db.jobs.find_one({"_id": item["_id"]}) is None
    for method in (client.get, client.put, client.delete):
        assert method(url).status_code == 404


@pytest.mark.parametrize("payload", [
    [], None, {}, {"matrix": []}, {"matrix": [[1], [2, 3]]},
    {"matrix": [["NaN"]]}, {"matrix": [["inf"]]}, {"matrix": [["abc"]]},
    {"matrix": [[1]], "title": ""}, {"matrix": [[1]], "title": 5},
    {"matrix": [[1]], "title": "x" * 121},
    {"matrix": [[1]], "note": 8}, {"matrix": [[1]], "note": "x" * 1001},
    {"matrix": [[1]], "project_id": "missing"},
    {"matrix": [[1]], "project_id": {"$ne": None}},
    {"matrix": [[1] * 101] * 100},
])
def test_invalid_writes_leave_storage_unchanged(client, db, payload):
    before = list(db.jobs.find())
    response = client.post("/api/jobs", json=payload)
    assert response.status_code in (400, 415)
    assert "error" in response.get_json()
    assert list(db.jobs.find()) == before


def test_failed_update_is_atomic(client):
    original = client.get("/api/jobs").get_json()[0]
    url = "/api/jobs/" + original["_id"]
    assert client.put(url, json={"matrix": []}).status_code == 400
    assert client.get(url).get_json() == original


@pytest.mark.parametrize("query", [
    "sort=password", "direction=sideways", "limit=0", "limit=101", "limit=bad",
])
def test_invalid_query(client, query):
    assert client.get("/api/jobs?" + query).status_code == 400


def test_filter_sort_and_limit(client):
    assert client.get("/api/jobs?project_id=missing").get_json() == []
    values = client.get("/api/jobs?sort=analysis.mean&direction=asc").get_json()
    means = [item["analysis"]["mean"] for item in values]
    assert means == sorted(means)
    assert len(client.get("/api/jobs?limit=1").get_json()) == 1
    assert len(client.get("/api/jobs?project_id=matrix").get_json()) == 3
    assert client.get("/api/projects").get_json()[0]["owner_id"] == "student"


def test_interface_and_http_errors(client):
    assert "Матрица" in client.get("/").get_data(as_text=True)
    assert client.get("/static/app.js").status_code == 200
    assert client.get("/static/app.css").status_code == 200
    assert client.get("/api/health").get_json()["schema_version"] == 2
    assert client.get("/missing").status_code == 404
    assert client.post("/api/jobs", data="{", content_type="application/json").status_code == 400
    assert client.post("/api/jobs", data="x" * 1048577,
                       content_type="application/json").status_code == 413


def test_database_error_is_json(client, monkeypatch):
    def fail(*args, **kwargs):
        raise OperationFailure("sensitive connection details")
    monkeypatch.setattr("pymongo.synchronous.database.Database.command", fail)
    response = client.get("/api/health")
    assert response.status_code == 503
    assert "sensitive" not in response.get_data(as_text=True)


def test_migrations_preserve_legacy_data_and_are_repeatable(db):
    db.jobs.insert_one({"_id": "legacy", "matrix": [[1]]})
    migrate(db)
    first = list(db.migrations.find())
    migrate(db)
    assert list(db.migrations.find()) == first
    assert db.jobs.find_one({"_id": "legacy"}) == {
        "_id": "legacy", "matrix": [[1]], "schema_version": 2, "note": "",
    }
    db.users.insert_one({"name": "unique"})
    with pytest.raises(DuplicateKeyError):
        db.users.insert_one({"name": "unique"})


def test_sqlite_export_has_keys_cells_and_integrity(app, db, tmp_path):
    path = tmp_path / "export.sqlite"
    export_database(db, path)
    with sqlite3.connect(path) as sql:
        sql.execute("PRAGMA foreign_keys=ON")
        assert sql.execute("PRAGMA integrity_check").fetchone() == ("ok",)
        assert sql.execute("PRAGMA foreign_key_check").fetchall() == []
        assert sql.execute("SELECT count(*) FROM jobs").fetchone() == (3,)
        assert sql.execute("SELECT count(*) FROM matrix_cells").fetchone() == (26,)
        with pytest.raises(sqlite3.IntegrityError):
            sql.execute("INSERT INTO projects VALUES ('x','missing','Invalid')")
        sql.execute("DELETE FROM matrix_cells WHERE job_id IN (SELECT id FROM jobs)")
        sql.execute("UPDATE jobs SET title='Export check'")
        assert sql.execute("SELECT DISTINCT title FROM jobs").fetchall() == [("Export check",)]
    with pytest.raises(FileExistsError):
        export_database(db, path)


@pytest.mark.parametrize("matrix, expected", [
    ([[7, 7], [7, 7]], (7, 0, 1, 1)),
    ([[-2, 0, 5]], (1, None, 1, 1)),
    ([[0], [10]], (5, 5, 1, 2)),
    ([[-1e308], [1e308]], (0, 1e308, 1, 2)),
])
def test_analysis_known_answers(matrix, expected):
    result = analyze(matrix)
    mean, std, min_row, max_row = expected
    assert result["mean"] == pytest.approx(mean)
    if std is not None:
        assert result["std"] == pytest.approx(std)
    assert (result["min_row"], result["max_row"]) == (min_row, max_row)
    assert bool("не требуется" in result["recommendation"]) == (min_row == max_row)


def test_default_connection(monkeypatch, db):
    monkeypatch.setenv("MONGO_DB", db.name)
    application = create_app()
    assert application.test_client().get("/api/health").status_code == 200
    application.extensions["mongo_client"].close()
