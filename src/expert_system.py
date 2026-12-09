"""Продукционная ЭС сквозного проекта: факты, правила и прямой вывод."""

import json
import math
import operator
from pathlib import Path
from string import Formatter

from .input_module import validate_matrix
from .errors import InvalidDataError

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_RULES = ROOT / "rules.json"
FIELDS = {
    "rows": int, "columns": int, "size": int,
    "minimum": float, "maximum": float, "min_row": int, "max_row": int,
    "same_row": bool, "constant": bool, "has_fraction": bool,
    "has_negative": bool, "repeated_extrema": bool, "decision": str,
}
OPS = {"eq": operator.eq, "ne": operator.ne, "gt": operator.gt,
       "ge": operator.ge, "lt": operator.lt, "le": operator.le}


def extract_facts(matrix):
    """Факты вычисляются из исходной матрицы, а не из прежней рекомендации."""
    try:
        matrix = validate_matrix(matrix)
    except (InvalidDataError, OverflowError) as error:
        raise ValueError(str(error)) from error
    values = [x for row in matrix for x in row]
    low, high = min(values), max(values)
    width = len(matrix[0])
    min_row = values.index(low) // width + 1
    max_row = values.index(high) // width + 1
    return {
        "rows": len(matrix), "columns": width, "size": len(values),
        "minimum": low, "maximum": high,
        "min_row": min_row, "max_row": max_row, "same_row": min_row == max_row,
        "constant": low == high, "has_fraction": any(not x.is_integer() for x in values),
        "has_negative": low < 0,
        "repeated_extrema": values.count(low) > 1 or values.count(high) > 1,
    }


def validate_rules(rules):
    """Проверка внешнего DSL: операции и поля ограничены, eval не применяется."""
    if not isinstance(rules, list) or not rules:
        raise ValueError("База правил должна быть непустым списком.")
    ids = set()
    for rule in rules:
        if not isinstance(rule, dict) or set(rule) != {
            "id", "priority", "when", "set", "message"
        }:
            raise ValueError("Поля правила: id, priority, when, set, message.")
        name = rule["id"]
        if not isinstance(name, str) or not name.strip() or name in ids:
            raise ValueError("Идентификатор правила должен быть непустым и уникальным.")
        ids.add(name)
        if type(rule["priority"]) is not int:
            raise ValueError("Приоритет должен быть целым числом.")
        if not isinstance(rule["when"], list) or not rule["when"]:
            raise ValueError("Нужно хотя бы одно условие.")
        for condition in rule["when"]:
            if not isinstance(condition, dict) or set(condition) != {"field", "op", "value"}:
                raise ValueError("Условие содержит field, op, value.")
            field, op, value = (condition[k] for k in ("field", "op", "value"))
            if not isinstance(field, str) or field not in FIELDS:
                raise ValueError("Неизвестное поле условия.")
            if not isinstance(op, str) or op not in OPS:
                raise ValueError("Неизвестная операция.")
            kind = FIELDS[field]
            valid = type(value) is kind
            if kind is float:
                valid = type(value) in (float, int) and math.isfinite(value)
            if not valid or (kind in (bool, str) and op not in ("eq", "ne")):
                raise ValueError("Неверный тип значения или операция для поля.")
        effect = rule["set"]
        if not isinstance(effect, dict) or any(
            k != "decision" or v not in ("swap", "keep") for k, v in effect.items()
        ):
            raise ValueError("Можно выводить только decision=swap или decision=keep.")
        message = rule["message"]
        if not isinstance(message, str) or (not message.strip() and not effect):
            raise ValueError("Правило должно иметь вывод или сообщение.")
        for _, field, spec, conversion in Formatter().parse(message):
            if field is not None and (field not in FIELDS or spec or conversion):
                raise ValueError("В сообщении разрешены только простые имена фактов.")
    return rules


def load_rules(path=DEFAULT_RULES):
    return validate_rules(json.loads(Path(path).read_text(encoding="utf-8")))


def add_rule(path, rule):
    """Проверяет всю базу перед атомарной заменой файла (один пользователь)."""
    path = Path(path)
    rules = validate_rules(load_rules(path) + [rule])
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(rules, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporary.replace(path)


def run_expert_system(matrix, rules=None):
    """Прямой монотонный вывод до неподвижной точки; каждое правило — один раз."""
    memory = extract_facts(matrix)
    rules = load_rules() if rules is None else validate_rules(rules)
    ordered = sorted(rules, key=lambda r: (-r["priority"], r["id"]))
    applied, recommendations = [], []
    fired = set()
    while True:
        changed = False
        for rule in ordered:
            if rule["id"] in fired or not all(
                c["field"] in memory and OPS[c["op"]](memory[c["field"]], c["value"])
                for c in rule["when"]
            ):
                continue
            # Исходные факты не перезаписываются, противоречивый вывод — ошибка БЗ.
            for key, value in rule["set"].items():
                if key in memory and memory[key] != value:
                    raise ValueError(f"Противоречие базы знаний: {rule['id']} меняет {key}.")
            memory.update(rule["set"])
            try:
                message = rule["message"].format_map(memory)
            except KeyError as error:
                raise ValueError(f"Для сообщения {rule['id']} не хватает факта.") from error
            evidence = "; ".join(
                f"{c['field']}={memory[c['field']]} {c['op']} {c['value']}"
                for c in rule["when"]
            )
            applied.append({"id": rule["id"], "because": evidence, "set": rule["set"].copy()})
            if message and message not in recommendations:
                recommendations.append(message)
            fired.add(rule["id"])
            changed = True
        if not changed:
            break
    if not recommendations:
        recommendations.append("Подходящих рекомендаций нет: дополните базу знаний.")
    return {"facts": memory, "recommendations": recommendations, "applied_rules": applied}
