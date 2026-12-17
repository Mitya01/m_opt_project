"""Повторение эксперимента из docs/05_example.md на данных варианта 8."""

import argparse
import csv
from dataclasses import replace
from math import isclose
from pathlib import Path
from statistics import mean

from src import Problem, evaluate, solve, validate_schedule

DOCS = Path(__file__).resolve().parents[1] / "docs"
BASELINE = ((3, 2, 1),) * 4 + ((0, 4, 2),) * 3 + ((0, 0, 6),) * 3


def cases():
    """Каждый раз меняем только один параметр относительно исходных данных."""
    p = Problem()
    yield "Исходный", p, None
    for mode in ("F", "G"):
        yield mode, p, mode
        yield f"{mode} / шаг 0,125", replace(p, step=0.125), mode
    first, second, third = p.subjects
    for percent in (9, 11):
        subjects = (replace(first, rate=percent / 100), second, third)
        yield f"Темп {percent} %", replace(p, subjects=subjects), "F"
    for hours in (5, 7):
        yield f"Лимит {hours} ч", replace(p, hours=hours), "F"


def run():
    rows = {}
    for name, p, mode in cases():
        result = solve(p, mode) if mode else None
        schedule = result.schedule if result else BASELINE
        validate_schedule(p, schedule)
        scores = {m: evaluate(p, schedule, m) for m in ("F", "G")}
        totals = [sum(column) for column in zip(*schedule)]
        if not isclose(sum(totals), 10 * p.hours, abs_tol=1e-8):
            raise ArithmeticError(f"План {name} использует не весь запас времени.")
        row = {
            "plan": name, "mode": mode or "-", "hours": p.hours,
            "rate1": p.subjects[0].rate, "step": p.step if result else "",
            "epsilon": p.epsilon if result else "",
            "x": schedule[0][0], "y": schedule[0][1], "z": schedule[4][1],
            "hours1": totals[0], "hours2": totals[1], "hours3": totals[2],
            "F": mean(scores["F"]), "G": mean(scores["G"]),
            "pairs": result.pairs if result else 0,
            "splits": result.iterations if result else 0,
            "grid_upper": result.grid_upper_bound if result else "",
        }
        for m in ("F", "G"):
            for i, score in enumerate(scores[m], start=1):
                row[f"{m}{i}"] = score
        rows[name] = row
        print(f"{name:18} F = {row['F']:.6f}    G = {row['G']:.6f}")
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--full", action="store_true",
                        help="Сравнить с SLSQP и обновить графики в docs/figures.")
    args = parser.parse_args()
    if args.full:
        try:
            from experiment_extra import compare, draw
        except ImportError as exc:
            raise SystemExit("Для полной проверки установите пакеты по списку "
                             "app/requirements-experiment.txt.") from exc

    rows = run()
    DOCS.mkdir(exist_ok=True)
    with (DOCS / "results.csv").open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=rows["F"].keys(), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows.values())
    if args.full:
        compare(rows)
        draw(rows, DOCS / "figures")


if __name__ == "__main__":
    main()
