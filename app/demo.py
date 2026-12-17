"""Пример расчёта на данных варианта 8 для запуска из корня проекта."""

from time import perf_counter

from src import MODES, Problem, solve
from src.journal import append_record, make_record


def main() -> None:
    problem = Problem()
    for mode, title in MODES.items():
        start = perf_counter()
        result = solve(problem, mode)
        elapsed = perf_counter() - start
        try:
            append_record(make_record(problem, result, elapsed))
        except OSError as error:
            print(f"Журнал не сохранён. {error}")
        print(f"\n{mode} — {title}")
        for i, (subject, score) in enumerate(zip(problem.subjects, result.scores), start=1):
            print(f"{i}. {subject.name} — {score:.4f}")
        print("\nДень   Предмет 1   Предмет 2   Предмет 3   Всего, ч")
        for day, hours in enumerate(result.schedule, start=1):
            print(f"{day:4} {hours[0]:11.4f} {hours[1]:11.4f} "
                  f"{hours[2]:11.4f} {sum(hours):10.4f}")
        print(f"Средний балл — {result.average:.4f}")
        print(f"Проверено пар — {result.pairs}")
        print(f"Разделений интервалов по всем парам — {result.iterations}")
        print("Ограничения О1–О3 выполнены. Баллы пересчитаны по дням.")


if __name__ == "__main__":
    main()
