"""Flask REST API и веб-интерфейс для сквозного проекта."""

import os

from flask import Flask, jsonify, render_template, request
from pymongo import MongoClient
from pymongo.errors import PyMongoError
from werkzeug.exceptions import HTTPException

from .database import make_job, migrate, seed
from .errors import InvalidDataError


def create_app(database=None):
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = 1024 * 1024
    app.json.ensure_ascii = False
    if database is None:
        client = MongoClient(os.getenv("MONGO_URI", "mongodb://127.0.0.1:27017"),
                             serverSelectionTimeoutMS=3000)
        database = client[os.getenv("MONGO_DB", "matrix_lab5")]
        app.extensions["mongo_client"] = client
    db = database
    migrate(db)
    seed(db)

    @app.errorhandler(ValueError)
    @app.errorhandler(InvalidDataError)
    @app.errorhandler(OverflowError)
    def invalid(error):
        return jsonify(error=str(error)), 400

    @app.errorhandler(HTTPException)
    def http_error(error):
        return jsonify(error=error.description), error.code

    @app.errorhandler(PyMongoError)
    def storage_error(error):
        app.logger.error("Storage failure: %s", error)
        return jsonify(error="Хранилище временно недоступно."), 503

    @app.get("/")
    def index():
        return render_template("index.html")

    @app.get("/api/projects")
    def projects():
        return jsonify(list(db.projects.find()))

    @app.get("/api/jobs")
    def jobs():
        query = {}
        project = request.args.get("project_id")
        if project:
            query["project_id"] = project
        order = request.args.get("sort", "created_at")
        if order not in ("created_at", "title", "analysis.mean"):
            raise ValueError("Недопустимое поле сортировки.")
        direction = request.args.get("direction", "desc")
        if direction not in ("asc", "desc"):
            raise ValueError("Направление сортировки: asc или desc.")
        limit = int(request.args.get("limit", "100"))
        if not 1 <= limit <= 100:
            raise ValueError("Лимит: от 1 до 100.")
        items = db.jobs.find(query).sort([(order, 1 if direction == "asc" else -1),
                                          ("_id", 1)]).limit(limit)
        return jsonify(list(items))

    @app.post("/api/jobs")
    def create():
        item = make_job(db, request.get_json())
        db.jobs.insert_one(item)
        return jsonify(item), 201, {"Location": "/api/jobs/" + item["_id"]}

    @app.route("/api/jobs/<job_id>", methods=["GET", "PUT", "DELETE"])
    def job(job_id):
        old = db.jobs.find_one({"_id": job_id})
        if old is None:
            return jsonify(error="Запись не найдена."), 404
        if request.method == "DELETE":
            db.jobs.delete_one({"_id": job_id})
            return "", 204
        if request.method == "PUT":
            old = make_job(db, request.get_json(), old)
            db.jobs.replace_one({"_id": job_id}, old)
        return jsonify(old)

    @app.get("/api/health")
    def health():
        db.command("ping")
        return jsonify(status="ok", storage="MongoDB", schema_version=2)

    return app


if __name__ == "__main__":
    create_app().run(host="127.0.0.1", port=5005, debug=False)
