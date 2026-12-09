"""Консольный интерфейс ЛР6. Запуск: python expert_system.py."""

import argparse
import json
import sqlite3
from pathlib import Path

from src.expert_storage import read_jobs
from src.expert_system import DEFAULT_RULES, FIELDS, add_rule, load_rules, run_expert_system

DEFAULT_DATABASE = Path(__file__).resolve().parent / "data" / "lab5.sqlite"


def show_result(matrix, rules):
    result = run_expert_system(matrix, rules)
    print("\nРекомендации:")
    for message in result["recommendations"]:
        print(" ->", message)
    print("Объяснение (сработавшие правила):")
    for rule in result["applied_rules"]:
        print(f" {rule['id']}: {rule['because']}", f"=> {rule['set']}" if rule["set"] else "")
    return result


def input_rule():
    print("Факты:", ", ".join(FIELDS))
    print("Операции: eq, ne, gt, ge, lt, le; условия объединяются И.")
    name = input("Идентификатор: ").strip()
    priority = int(input("Приоритет (целое число): "))
    count = int(input("Количество условий (1–10): "))
    if not 1 <= count <= 10:
        raise ValueError("Введите от 1 до 10 условий.")
    conditions = []
    for _ in range(count):
        field = input("Поле: ").strip()
        op = input("Операция: ").strip()
        value = json.loads(input('Значение JSON (например 10, true, "swap"): '))
        conditions.append({"field": field, "op": op, "value": value})
    message = input("Рекомендация (можно использовать {rows}): ").strip()
    return {"id": name, "priority": priority, "when": conditions, "set": {}, "message": message}


def main(argv=None):
    parser = argparse.ArgumentParser(description="ЛР6 · вариант 4 · продукционная ЭС матриц")
    parser.add_argument("--rules", type=Path, default=DEFAULT_RULES)
    parser.add_argument("--database", type=Path, default=DEFAULT_DATABASE)
    parser.add_argument("--matrix", help="Матрица в формате JSON для однократного запуска")
    parser.add_argument("--all-jobs", action="store_true", help="Обработать все записи ЛР5")
    args = parser.parse_args(argv)
    try:
        if args.matrix is not None:
            show_result(json.loads(args.matrix), load_rules(args.rules))
            return 0
        if args.all_jobs:
            for job in read_jobs(args.database):
                print(f"\nЗадание: {job['title']} | {job['id']}")
                print("Матрица:", job["matrix"])
                show_result(job["matrix"], load_rules(args.rules))
            return 0
        print("ЛР6. Экспертная система сквозного проекта. Вариант 4.")
        while True:
            print("\n1 — Ввести матрицу; 2 — Задания ЛР5; 3 — База правил; 4 — Добавить; 0 — Выход")
            choice = input("Выбор: ").strip()
            try:
                if choice == "0":
                    return 0
                if choice == "1":
                    matrix = json.loads(input("Матрица JSON, например [[1,2],[3,4]]: "))
                    show_result(matrix, load_rules(args.rules))
                elif choice == "2":
                    jobs = read_jobs(args.database)
                    for index, job in enumerate(jobs, 1):
                        print(f"{index}. {job['title']}")
                    number = int(input("Номер задания: "))
                    if not 1 <= number <= len(jobs):
                        raise ValueError("Нет задания с таким номером.")
                    job = jobs[number - 1]
                    print("Исходная матрица:", job["matrix"])
                    show_result(job["matrix"], load_rules(args.rules))
                elif choice == "3":
                    for rule in load_rules(args.rules):
                        print(rule["id"], "ЕСЛИ", rule["when"], "ТО", rule["set"], rule["message"])
                elif choice == "4":
                    add_rule(args.rules, input_rule())
                    print("Правило сохранено. Оно действует со следующего вывода.")
                else:
                    print("Неизвестный пункт меню.")
            except (ValueError, OSError, sqlite3.Error) as error:
                print("Ошибка:", error)
    except (ValueError, OSError, sqlite3.Error) as error:
        print("Ошибка:", error)
        return 1
    except (EOFError, KeyboardInterrupt):
        print("\nРабота завершена.")
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
