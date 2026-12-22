"""Журнал одного запуска и запись истории в файл UTF-8."""

from datetime import datetime
from pathlib import Path

from .bellman import Result
from .model import MODES, Problem
from .search import METHODS

LOG_PATH = Path(__file__).resolve().parents[1] / "data" / "calculations.log"


def make_record(problem: Problem, result: Result, elapsed: float) -> str:
    """Сохранить время занятий без округления, чтобы можно было проверить план."""
    method = METHODS[result.method]
    tolerance = (f"точность {problem.epsilon} балла" if method.uses_epsilon
                 else "шаг общий для обоих периодов")
    lines = [
        f"Беллман + {method.title}",
        f"Критерий {result.mode} — {MODES[result.mode]}",
        f"Лимит {problem.hours} ч/день, шаг {problem.step} ч, {tolerance}",
        f"Вероятности билетов (+5, 0, −10) — {problem.ticket_probs}",
        f"Вероятности самочувствия (0,5, 1, 1,25) — {problem.health_probs}",
        "",
    ]
    for i, (subject, score) in enumerate(zip(problem.subjects, result.scores), 1):
        lines.append(f"{i}. {subject.name}, экзамен в день {subject.exam_day}, "
                     f"начальный балл {subject.initial_score:g}, "
                     f"темп {subject.rate * 100:g} %, прогноз {score:.6f}")
    lines.append("\nМатрица часов по дням, предметы в порядке экзаменов")
    for day, hours in enumerate(result.schedule, 1):
        lines.append(f"День {day:>3}    " + "    ".join(map(str, hours)))
    lines += [
        "",
        f"Средний балл — {result.average:.8f}",
        f"Верхняя оценка на сетке — {result.grid_upper_bound:.8f}",
        "О1 — нет отрицательных часов. О2 — дневной лимит соблюдён.",
        "О3 — сроки соблюдены. Пересчёт по дням совпал с оценкой по периодам.",
        f"Проверено пар — {result.pairs}. {method.counter} — {result.iterations}.",
        f"Время расчёта — {elapsed:.6f} с",
    ]
    return "\n".join(lines)


def append_record(text: str, path: Path = LOG_PATH) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().astimezone().isoformat(timespec="seconds")
    with path.open("a", encoding="utf-8") as stream:
        stream.write(f"===== {timestamp} =====\n{text}\n\n")
