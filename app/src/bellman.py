"""Три периода подготовки. Обозначения V1, V2 и V3 соответствуют этапу «в»."""

from collections.abc import Iterator
from dataclasses import dataclass
from math import log1p

from .broken_lines import Maximum
from .search import DEFAULT_METHOD, MAX_SPLITS, METHODS, check_workload
from .model import (TOLERANCE, Day, Problem, Schedule, evaluate, initial_gaps,
                    multiplier, validate)


@dataclass(frozen=True)
class Result:
    mode: str
    schedule: Schedule
    scores: tuple[float, ...]
    pairs: int
    iterations: int
    grid_upper_bound: float
    method: str = DEFAULT_METHOD

    @property
    def average(self) -> float:
        return sum(self.scores) / len(self.scores)


def first_period_options(problem: Problem) -> Iterator[Day]:
    """Перебор по целым индексам без накопления погрешности шага."""
    steps = round(problem.hours / problem.step)
    if steps == 0 or problem.periods[0] == 0:
        yield (0.0, 0.0, 0.0)
        return

    unit = problem.hours / steps
    for a in range(steps + 1):
        for b in range(steps - a + 1):
            yield a * unit, b * unit, (steps - a - b) * unit


def bellman_step(problem: Problem, mode: str, daily: Day) -> tuple[float, ...]:
    """Схема 1. Состояние к первому экзамену для выбранной пары часов."""
    days = problem.periods[0]
    gaps = initial_gaps(problem, mode)
    return tuple(gap * multiplier(problem, mode, i, daily[i]) ** days
                 for i, gap in enumerate(gaps))


def best_continuation(problem: Problem, mode: str,
                      gaps: tuple[float, ...], method: str = DEFAULT_METHOD) -> Maximum:
    """Схема 2. Значение V2 и часы на второй предмет во втором периоде."""
    _, middle_days, last_days = problem.periods
    hours = problem.hours
    first_gap, second_gap, third_gap = gaps

    # V3: в последнем периоде время получает только третий предмет.
    # Этот множитель одинаков для всех z, поэтому вычисляем его один раз.
    third_gap *= multiplier(problem, mode, 2, hours) ** last_days

    def final_score(z: float) -> float:
        second = second_gap * multiplier(problem, mode, 1, z) ** middle_days
        third = third_gap * multiplier(problem, mode, 2, hours - z) ** middle_days
        return 100 - (first_gap + second + third) / 3

    # Производная по z содержит число дней, а средний балл делится на 3.
    # При календаре 5, 8, 11 эти множители сокращаются.
    c2 = -1.25 * log1p(-problem.subjects[1].rate)
    c3 = -1.25 * log1p(-problem.subjects[2].rate)
    lipschitz = middle_days / 3 * max(second_gap * c2, third_gap * c3)
    return METHODS[method].search(final_score, problem, lipschitz)


def solve(problem: Problem, mode: str = "F", method: str = DEFAULT_METHOD) -> Result:
    """V1. Сравнить лучшие продолжения и восстановить расписание по дням."""
    validate(problem, mode)
    check_workload(problem, method)
    best_score = float("-inf")
    best_daily = None
    best_z = 0.0
    grid_upper_bound = float("-inf")
    iterations = 0

    for pairs, daily in enumerate(first_period_options(problem), start=1):
        gaps = bellman_step(problem, mode, daily)
        continuation = best_continuation(problem, mode, gaps, method)
        iterations += continuation.iterations
        if method == "broken_lines" and iterations > MAX_SPLITS:
            raise ArithmeticError("Превышен общий лимит разделений. Увеличьте шаг сетки "
                                  "или допустимую погрешность.")
        grid_upper_bound = max(grid_upper_bound, continuation.upper_bound)
        # При равенстве баллов оставляем первую пару в порядке обхода.
        if continuation.value > best_score:
            best_score = continuation.value
            best_daily = daily
            best_z = continuation.point

    if best_daily is None:
        raise ArithmeticError("Не удалось получить допустимый план.")
    first, middle, last = problem.periods
    schedule = (
        (best_daily,) * first
        + ((0.0, best_z, problem.hours - best_z),) * middle
        + ((0.0, 0.0, problem.hours),) * last
    )

    # Проверяем О1–О3 и независимо от группировки дней пересчитываем баллы.
    scores = evaluate(problem, schedule, mode)
    if abs(sum(scores) / 3 - best_score) > TOLERANCE:
        raise ArithmeticError("Оценка по дням не совпала с оценкой по периодам.")
    return Result(mode, schedule, scores, pairs, iterations, grid_upper_bound, method)
