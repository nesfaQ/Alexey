"""Описательная статистика матрицы и объяснимая рекомендация."""

import numpy as np

from .input_module import validate_matrix


def analyze(matrix):
    values = np.asarray(validate_matrix(matrix), dtype=float)
    minimum = int(np.argmin(values) // values.shape[1])
    maximum = int(np.argmax(values) // values.shape[1])
    # Масштабирование предотвращает переполнение суммы квадратов.
    scale = float(np.max(np.abs(values))) or 1.0
    scaled = values / scale
    return {
        "minimum": float(values.min()),
        "maximum": float(values.max()),
        "mean": float(scaled.mean() * scale),
        "median": float(np.median(scaled) * scale),
        "std": float(scaled.std() * scale),
        "negative_count": int((values < 0).sum()),
        "min_row": minimum + 1,
        "max_row": maximum + 1,
        "recommendation": (
            "Экстремумы в одной строке: перестановка не требуется."
            if minimum == maximum else
            f"Поменяйте строки {minimum + 1} и {maximum + 1}."
        ),
    }
