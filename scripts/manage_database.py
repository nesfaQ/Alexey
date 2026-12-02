"""Управление БД: python scripts/manage_database.py migrate|seed|export FILE."""

import argparse
import os
import sys
from pathlib import Path

from pymongo import MongoClient

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from src.database import migrate, seed  # noqa: E402
from src.export_sqlite import export_database  # noqa: E402

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("action", choices=["migrate", "seed", "export", "inspect"])
parser.add_argument("destination", nargs="?")
args = parser.parse_args()
with MongoClient(os.getenv("MONGO_URI", "mongodb://127.0.0.1:27017")) as client:
    db = client[os.getenv("MONGO_DB", "matrix_lab5")]
    if args.action == "migrate":
        migrate(db)
        print(list(db.migrations.find()))
    elif args.action == "seed":
        migrate(db)
        seed(db)
        print("Demo data ready")
    elif args.action == "export":
        if not args.destination:
            parser.error("Specify a new SQLite file")
        export_database(db, args.destination)
        print("Export created:", args.destination)
    else:
        for name in sorted(db.list_collection_names()):
            print(name, "documents:", db[name].count_documents({}))
        print("Indexes:", db.jobs.index_information())
