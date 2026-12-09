"""Пять групп проверок ЛР6 на unittest; сервер БД не требуется."""

import copy
import hashlib
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from contextlib import redirect_stdout
from io import StringIO

import expert_system as cli
from src.expert_storage import read_jobs
from src.expert_system import add_rule, load_rules, run_expert_system, validate_rules


class ExpertSystemTests(unittest.TestCase):
    def test_control_scenarios(self):
        cases = [
            ([[4.5, -8], [1, 12], [3, 6]], "swap", ["R01", "R03", "R08", "R10"]),
            ([[-2, 0, 5]], "keep", ["R02", "R04", "R05", "R10", "R11"]),
            ([[7, 7], [7, 7]], "keep", ["R02", "R04", "R06", "R07", "R11"]),
            ([[0, 9], [2, 3]], "keep", ["R02", "R04", "R11"]),
            ([[-5, 1], [-5, 9], [9, 0]], "swap", ["R01", "R03", "R07", "R10", "R11"]),
            ([[1], [2]], "swap", ["R01", "R03", "R11"]),
            ([list(range(1001))], "keep", ["R02", "R04", "R05", "R09", "R11"]),
        ]
        for matrix, decision, ids in cases:
            with self.subTest(matrix=str(matrix)[:80]):
                before = copy.deepcopy(matrix)
                result = run_expert_system(matrix)
                self.assertEqual(decision, result["facts"]["decision"])
                self.assertEqual(ids, [r["id"] for r in result["applied_rules"]])
                self.assertEqual(before, matrix)
        for size in (1000, 1001):
            result = run_expert_system([list(range(size))])
            self.assertEqual(size > 1000, "R09" in [r["id"] for r in result["applied_rules"]])

    def test_fixed_point_explanation_and_conflict(self):
        rules = load_rules()[:4]
        rules[2]["priority"] = 200  # Выводное правило проверяется раньше факта.
        result = run_expert_system([[1], [2]], rules)
        self.assertEqual(["R01", "R03"], [r["id"] for r in result["applied_rules"]])
        self.assertIn("same_row=False", result["applied_rules"][0]["because"])
        self.assertIn("decision=swap", result["applied_rules"][1]["because"])
        conflict = copy.deepcopy(rules[0])
        conflict.update(id="CONFLICT", set={"decision": "keep"})
        with self.assertRaisesRegex(ValueError, "Противоречие"):
            run_expert_system([[1], [2]], rules + [conflict])
        self.assertIn("Подходящих", run_expert_system([[1]], [rules[0]])["recommendations"][0])

    def test_invalid_data_and_rules(self):
        for value in ([], [[]], [[1], [2, 3]], [["abc"]], [[float("nan")]], [[float("inf")]]):
            with self.subTest(value=value), self.assertRaises(ValueError):
                run_expert_system(value)
        rules = load_rules()
        with self.assertRaises(ValueError):
            validate_rules(rules + [rules[0]])
        for change in (
            {"when": [{"field": "unknown", "op": "eq", "value": 1}]},
            {"when": [{"field": "rows", "op": "exec", "value": 1}]},
            {"when": [{"field": "rows", "op": "eq", "value": True}]},
            {"set": {"rows": 4}}, {"message": "{rows.__class__}"},
        ):
            with self.subTest(change=change), self.assertRaises(ValueError):
                validate_rules([{**rules[0], **change}])
        with redirect_stdout(StringIO()):
            self.assertEqual(1, cli.main(["--matrix", "[[1],[2,3]]"]))

    def test_add_rule_from_menu_and_reload(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "rules.json"
            path.write_text(json.dumps(load_rules()), encoding="utf-8")
            answers = ["4", "R12", "20", "1", "columns", "eq", "1",
                       "Один столбец: проверьте индексы строк.", "0"]
            output = StringIO()
            with patch("builtins.input", side_effect=answers), redirect_stdout(output):
                self.assertEqual(0, cli.main(["--rules", str(path)]))
            self.assertIn("Правило сохранено", output.getvalue())
            result = run_expert_system([[1], [2]], load_rules(path))
            self.assertEqual("R12", result["applied_rules"][-1]["id"])
            before = path.read_bytes()
            with self.assertRaises(ValueError):
                add_rule(path, load_rules(path)[0])
            self.assertEqual(before, path.read_bytes())

    def test_sqlite_integration_read_only(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "lab5.sqlite"
            con = sqlite3.connect(path)
            schema = Path(__file__).resolve().parents[1] / "docs" / "schema.sql"
            con.executescript(schema.read_text(encoding="utf-8"))
            with con:
                con.execute("INSERT INTO users VALUES ('u','student','group')")
                con.execute("INSERT INTO projects VALUES ('p','u','project')")
                con.execute("INSERT INTO jobs VALUES ('j','p','matrix','','now','now')")
                con.executemany("INSERT INTO matrix_cells VALUES ('j','input',?,?,?)",
                                [(0, 0, -2), (1, 0, 5)])
            con.close()
            before = hashlib.sha256(path.read_bytes()).hexdigest()
            jobs = read_jobs(path)
            self.assertEqual([[-2], [5]], jobs[0]["matrix"])
            self.assertEqual("swap", run_expert_system(jobs[0]["matrix"])["facts"]["decision"])
            with redirect_stdout(StringIO()) as output:
                self.assertEqual(0, cli.main(["--database", str(path), "--all-jobs"]))
            self.assertIn("Поменяйте строки 1 и 2", output.getvalue())
            self.assertEqual(before, hashlib.sha256(path.read_bytes()).hexdigest())
            with self.assertRaises(sqlite3.OperationalError):
                read_jobs(Path(directory) / "missing.sqlite")


if __name__ == "__main__":
    unittest.main()
