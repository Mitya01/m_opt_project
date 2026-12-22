"""Метод ломаных Пиявского для поиска максимума функции на отрезке."""

from collections.abc import Callable
from dataclasses import dataclass
from heapq import heappop, heappush
from math import isfinite


@dataclass(frozen=True)
class Maximum:
    point: float
    value: float
    upper_bound: float
    iterations: int  # Разделения интервалов или число узлов, в зависимости от метода.


def maximize(function: Callable[[float], float], left: float, right: float,
             lipschitz: float, epsilon: float) -> Maximum:
    """Вернуть лучшую проверенную точку и верхнюю оценку максимума."""
    if not all(isfinite(x) for x in (left, right, lipschitz, epsilon)):
        raise ValueError("Параметры поиска должны быть конечными числами.")
    if left > right or lipschitz < 0 or epsilon <= 0:
        raise ValueError("Проверьте границы отрезка, константу Липшица и точность.")

    def value(x: float) -> float:
        result = function(x)
        if not isfinite(result):
            raise ArithmeticError("Не удалось вычислить конечное значение функции.")
        return result

    first = value(left)
    if left == right or lipschitz == 0:
        return Maximum(left, first, first, 0)
    last = value(right)
    best_x, best = (left, first) if first >= last else (right, last)

    # heapq выбирает минимум. Минус перед U даёт наибольшую верхнюю
    # оценку, а следующая позиция в кортеже разрешает ничью в пользу левого края.
    intervals = []

    def add_interval(a: float, b: float, fa: float, fb: float) -> None:
        span = lipschitz * (b - a)
        if abs(fa - fb) > span + 1e-10:
            raise ArithmeticError("Константа Липшица занижена.")
        upper = (fa + fb + span) / 2
        heappush(intervals, (-upper, a, b, fa, fb))

    add_interval(left, right, first, last)
    iterations = 0
    while True:
        negative_upper, a, b, fa, fb = heappop(intervals)
        upper = max(best, -negative_upper)
        if upper - best <= epsilon:
            return Maximum(best_x, best, upper, iterations)

        if iterations >= 50_000:
            raise ArithmeticError("Достигнут предел 50 000 разделений для одной пары. "
                                  "Увеличьте допустимую погрешность.")
        # Пересечение двух прямых с наклонами +L и −L.
        w = (a + b + (fb - fa) / lipschitz) / 2
        if not a < w < b:
            raise ArithmeticError("Недостаточно точности для деления интервала.")
        fw = value(w)
        if fw > best:
            best_x, best = w, fw
        add_interval(a, w, fa, fw)
        add_interval(w, b, fw, fb)
        iterations += 1
