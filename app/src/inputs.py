"""Преобразование строк из формы в данные математической модели."""

from math import isfinite

from .model import Problem, Subject, validate
from .search import DEFAULT_METHOD, METHODS


def defaults() -> dict[str, str]:
    """Значения варианта № 8. Темпы освоения и вероятности показаны в процентах."""
    p = Problem()
    fields = {"mode": "F", "method": DEFAULT_METHOD, "hours": str(p.hours), "step": str(p.step),
              "epsilon": str(p.epsilon)}
    for i, s in enumerate(p.subjects):
        fields[f"name{i}"] = s.name
        fields[f"day{i}"] = str(s.exam_day)
        fields[f"score{i}"] = str(s.initial_score)
        fields[f"rate{i}"] = f"{100 * s.rate:g}"
    for key, probs in (("ticket", p.ticket_probs), ("health", p.health_probs)):
        for i, probability in enumerate(probs):
            fields[f"{key}{i}"] = f"{100 * probability:g}"
    return fields


def parse_form(fields: dict[str, str]) -> Problem:
    """Принимаем десятичную точку и запятую. Проверки модели общие с solve."""
    def number(key: str, label: str) -> float:
        text = fields.get(key, "").strip().replace(",", ".")
        try:
            value = float(text)
        except ValueError:
            raise ValueError(f"{label} — введите число.") from None
        if not isfinite(value):
            raise ValueError(f"{label} — введите конечное число.")
        return value

    subjects = []
    for i in range(3):
        name = fields.get(f"name{i}", "").strip()
        if not name:
            raise ValueError(f"Введите название предмета № {i+1}.")
        day = number(f"day{i}", f"{name}, день экзамена")
        if not day.is_integer() or day < 1:
            raise ValueError(f"{name} — день экзамена должен быть целым и положительным.")
        score = number(f"score{i}", f"{name}, начальный балл")
        rate = number(f"rate{i}", f"{name}, темп освоения")
        if not 0 < rate < 100:
            raise ValueError(f"{name} — темп должен быть больше 0 и меньше 100 %.")
        subjects.append(Subject(name, int(day), score, rate / 100))

    def probabilities(key: str, label: str) -> tuple[float, ...]:
        values = tuple(number(f"{key}{i}", f"{label}, поле {i+1}") for i in range(3))
        if min(values) < 0 or max(values) > 100 or abs(sum(values) - 100) > 1e-10:
            raise ValueError(f"{label} — укажите три вероятности от 0 до 100 % "
                             "с суммой 100 %.")
        return tuple(x / 100 for x in values)

    method = fields.get("method", DEFAULT_METHOD)
    if method not in METHODS:
        raise ValueError("Выберите метод поиска для второго периода.")
    problem = Problem(
        subjects=tuple(subjects),
        hours=number("hours", "Часов в день"),
        step=number("step", "Шаг сетки"),
        epsilon=number("epsilon", "Точность") if METHODS[method].uses_epsilon else Problem().epsilon,
        ticket_probs=probabilities("ticket", "Билеты"),
        health_probs=probabilities("health", "Самочувствие"),
    )
    validate(problem, fields.get("mode", ""))
    return problem
