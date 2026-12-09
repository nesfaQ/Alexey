# Обработка матрицы с XML-интеграцией

Консольная программа для варианта 4. Пользователь задаёт количество строк
и столбцов, а затем вводит вещественную матрицу. Программа определяет, в
каких строках находятся наименьший и наибольший элементы всей матрицы, и
меняет эти строки местами. В третьей лабораторной работе
ввод, обработка и вывод разделены на модули. Данные между этапами
передаются через XML-файлы версии 1.0.

## Модули

- `input_module` считывает и проверяет матрицу;
- `processing_module` меняет строки с глобальными экстремумами;
- `output_module` форматирует результат;
- `xml_transport` записывает и читает XML-сообщения;
- `integration` объединяет все этапы в общий конвейер.

Если оба экстремальных элемента находятся в одной строке, матрица остаётся
без изменений.

## Пример

Для матрицы:

```text
3 2
4.5 -8
1 12
3 6
```

результат будет следующим:

```text
1.0 12.0
4.5 -8.0
3.0 6.0
```

## Запуск программы

Требуется Python версии 3.9 или новее.

```bash
python -m src.main
```

## Проверка проекта

```bash
python -m pip install -r requirements-dev.txt
pytest -v
pytest --cov=src --cov-report=term-missing --cov-fail-under=90
flake8 src tests
```

GitHub Actions запускает обычные и интеграционные тесты, линтер и проверку
покрытия. Описание интеграции находится в [`docs/integration.md`](docs/integration.md).

## Тестирование и качество (ЛР №4)

Я разработал набор `tests/test_quality.py` по методу эквивалентного
разбиения и дополнил его методами «белого ящика». Workflow `Testing`
проверяет проект на Python 3.11, 3.12 и 3.13:

```bash
flake8 src tests
coverage run --branch --source=src -m pytest -q
coverage report --show-missing --fail-under=70
```

Документы: [`testing.md`](docs/testing.md),
[`code_review.md`](docs/code_review.md),
[`testing_metrics.md`](docs/testing_metrics.md),
[`testing_methods.md`](docs/testing_methods.md).

## Хранилище и веб-интерфейс (ЛР №5)

Вариант 4, высокий уровень: MongoDB + PyMongo + Flask, REST CRUD,
аналитика NumPy, миграции, реляционный экспорт SQLite и автоматические тесты.

```bash
pip install -r requirements-dev.txt
python scripts/manage_database.py seed
python -m src.webapp
```

Предварительно запустите MongoDB на `127.0.0.1:27017`.
Откройте http://127.0.0.1:5005.
Полная инструкция, схема и API: [docs/database.md](docs/database.md).

## Организация разработки

Готовая версия хранится в `main`, текущая разработка выполняется в
`develop`. Перед слиянием изменения проходят автоматическую проверку.

Боцман Алексей Андреевич, Т9-ИП-25-2.
# Лабораторная работа №6 — экспертная система

Вариант 4, способ 2 (сквозной проект матриц), высокий уровень.
Запуск без дополнительных библиотек: `python expert_system.py`.
Документация: [docs/expert_system.md](docs/expert_system.md).
Проверки: `python -m unittest discover -s tests -p test_expert_system.py -v`.
