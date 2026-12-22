"""Сохранение одного рассчитанного плана в CSV для электронных таблиц."""

import csv
from pathlib import Path
from tempfile import NamedTemporaryFile

from .bellman import Result
from .model import MODES, Problem
from .search import METHODS


def safe_name(name: str) -> str:
    # Пользовательское название должно открываться в таблице как текст.
    if name.lstrip().startswith(("=", "+", "-", "@")) or name.startswith(("\t", "\n", "\r")):
        return "'" + name
    return name


def export_csv(path: Path, problem: Problem, result: Result, elapsed: float) -> None:
    """Все строки имеют пять столбцов. Десятичный разделитель — запятая."""
    method = METHODS[result.method]
    subjects = problem.subjects
    rows = [
        ("Расчёт", "Значение"),
        ("Метод", "Беллман + " + method.title),
        ("Критерий", result.mode, MODES[result.mode]),
        ("Часов в день", problem.hours),
        ("Шаг сетки, ч", problem.step),
        ("Допуск, балл", problem.epsilon if method.uses_epsilon else "Не применяется"),
        ("Средний балл", result.average),
        ("Время расчёта, с", elapsed),
        ("Проверено пар", result.pairs),
        (method.counter, result.iterations),
        (),
        ("Билеты", "Лёгкий", "Обычный", "Сложный"),
        ("Вероятность, %", *(100 * p for p in problem.ticket_probs)),
        ("Самочувствие", "Плохое", "Нормальное", "Хорошее"),
        ("Вероятность, %", *(100 * p for p in problem.health_probs)),
        (),
        ("Параметр", "Предмет 1", "Предмет 2", "Предмет 3"),
        ("Название", *(safe_name(s.name) for s in subjects)),
        ("День экзамена", *(s.exam_day for s in subjects)),
        ("Начальный балл", *(s.initial_score for s in subjects)),
        ("Темп, % в час", *(100 * s.rate for s in subjects)),
        ("Прогноз, балл", *result.scores),
        (),
        ("День", "Предмет 1, ч", "Предмет 2, ч", "Предмет 3, ч", "Всего, ч"),
    ]
    rows.extend((day, *hours, sum(hours)) for day, hours in enumerate(result.schedule, 1))

    # Сначала записываем весь отчёт рядом с выбранным файлом. Если запись
    # прервётся, прежняя версия останется на месте.
    temporary = None
    try:
        with NamedTemporaryFile(mode="w", dir=path.parent, encoding="utf-8-sig",
                                newline="", delete=False) as stream:
            temporary = Path(stream.name)
            writer = csv.writer(stream, delimiter=";")
            for row in rows:
                fields = [str(x).replace(".", ",") if isinstance(x, float) else x for x in row]
                writer.writerow(fields + [""] * (5 - len(fields)))
        temporary.replace(path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
