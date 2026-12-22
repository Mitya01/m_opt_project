"""Единый вызов методов поиска для второго периода подготовки."""

from collections.abc import Callable
from dataclasses import dataclass

from .broken_lines import Maximum, maximize
from .model import Problem

Objective = Callable[[float], float]


def broken_lines(function: Objective, problem: Problem, lipschitz: float) -> Maximum:
    return maximize(function, 0.0, problem.hours, lipschitz, problem.epsilon)


def uniform_grid(function: Objective, problem: Problem, lipschitz: float) -> Maximum:
    """Проверить оба края и все внутренние узлы с шагом первого периода."""
    steps = round(problem.hours / problem.step)
    point = 0.0
    best = function(point)
    if steps == 0:
        return Maximum(point, best, best, 1)

    for i in range(1, steps + 1):
        z = problem.hours * (i / steps)
        value = function(z)
        if value > best:
            point, best = z, value

    # От любой точки отрезка до ближайшего узла не более половины шага.
    upper = min(100.0, best + lipschitz * problem.hours / (2 * steps))
    return Maximum(point, best, upper, steps + 1)


@dataclass(frozen=True)
class Method:
    title: str
    counter: str
    search: Callable[[Objective, Problem, float], Maximum]
    uses_epsilon: bool


METHODS = {
    "broken_lines": Method("Метод ломаных", "Разделений интервалов", broken_lines, True),
    "grid": Method("Равномерный перебор", "Проверено узлов", uniform_grid, False),
}
DEFAULT_METHOD = "broken_lines"
WARN_PAIRS = 2_000
MAX_PAIRS = 20_000
MAX_GRID_POINTS = 2_000_000
MAX_SPLITS = 2_000_000


def check_workload(problem: Problem, method: str) -> int:
    """После проверки входных данных оцениваем объём без построения сетки."""
    if method not in METHODS:
        raise ValueError("Выберите метод поиска для второго периода.")
    if problem.subjects[-1].exam_day > 3651:
        raise ValueError("Сократите период подготовки до 3650 дней.")
    steps = round(problem.hours / problem.step)
    pairs = (steps + 1) * (steps + 2) // 2 if problem.periods[0] else 1
    if pairs > MAX_PAIRS:
        raise ValueError(f"Слишком мелкая сетка. Допустимо до {MAX_PAIRS} пар. "
                         "Увеличьте шаг сетки.")
    if method == "grid" and pairs * (steps + 1) > MAX_GRID_POINTS:
        raise ValueError(f"Перебор превышает {MAX_GRID_POINTS} узлов. Увеличьте шаг сетки.")
    return pairs
