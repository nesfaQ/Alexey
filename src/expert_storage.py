"""Чтение реальных записей из SQLite-экспорта ЛР5 без изменения файла."""

import sqlite3
from pathlib import Path


def read_jobs(path):
    path = Path(path).resolve()
    connection = sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)
    try:
        jobs = []
        for job_id, title in connection.execute("SELECT id, title FROM jobs ORDER BY title, id"):
            cells = connection.execute(
                "SELECT row_index, column_index, value FROM matrix_cells "
                "WHERE job_id=? AND stage='input' ORDER BY row_index, column_index", (job_id,),
            ).fetchall()
            matrix = []
            for row, col, value in cells:
                if row == len(matrix) and col == 0:
                    matrix.append([])
                if not matrix or row != len(matrix) - 1 or col != len(matrix[-1]):
                    raise ValueError(f"Нарушен порядок ячеек задания {job_id}.")
                matrix[-1].append(value)
            if not matrix:
                raise ValueError(f"Нет исходных ячеек задания {job_id}.")
            jobs.append({"id": job_id, "title": title, "matrix": matrix})
        return jobs
    finally:
        connection.close()
